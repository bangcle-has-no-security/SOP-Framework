#!/usr/bin/env python3
"""
validate_plan.py — SOP Plan Validator

Validates a plan's steps.json against the three-layer SOP architecture:
  1. Vocabulary: is the action key valid?
  2. Scope graph: which SOPs apply (direct match + scope traversal)?
  3. Requirements: are all before/after/ordered/self constraints satisfied?

Usage:
  python3 validate_plan.py plan.steps.json              # validate a plan
  python3 validate_plan.py --dry-run                     # check sops.json integrity only
  python3 validate_plan.py --verbose plan.steps.json     # show all checks (incl. passed)
  python3 validate_plan.py --json plan.steps.json        # JSON output
  python3 validate_plan.py --sops custom.json plan.json  # use custom sops.json

Exit codes:
  0 = PASS
  1 = REJECT
  2 = input error
"""

import json
import os
import sys
import fnmatch

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SOPS_FILE = os.path.join(SCRIPT_DIR, "sops.json")


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_sops(sops_path=SOPS_FILE):
    """Load sops.json, validate basic structure."""
    with open(sops_path) as f:
        data = json.load(f)

    for key in ("vocabulary", "scope_graph", "sops"):
        if key not in data:
            raise ValueError(f"sops.json missing required key '{key}'")

    return data


def load_plan(plan_path):
    """Load a plan's steps.json."""
    with open(plan_path) as f:
        data = json.load(f)

    if not data.get("steps"):
        raise ValueError(f"Plan has no steps: {plan_path}")

    return data


# ---------------------------------------------------------------------------
# Scope graph traversal
# ---------------------------------------------------------------------------

def key_in_scope(key, scope_name, scope_graph, visited=None):
    """
    Check if key is a member of scope (directly or via nested scope).
    Handles circular references via visited set.
    """
    if visited is None:
        visited = set()
    if scope_name in visited:
        return False
    visited.add(scope_name)

    scope_def = scope_graph.get(scope_name)
    if not scope_def:
        return False

    for member in scope_def.get("members", []):
        if member == key:
            return True
        # Nested scope: member is another scope name
        if member in scope_graph:
            if key_in_scope(key, member, scope_graph, visited):
                return True

    return False


def find_all_parent_scopes(key, scope_graph):
    """
    Find all scopes that contain key (directly or transitively).

    Example: modify-source
      -> direct member of source-code
      -> source-code is member of release-process
      -> returns {"source-code", "release-process"}
    """
    parents = set()
    for scope_name in scope_graph:
        if key_in_scope(key, scope_name, scope_graph):
            parents.add(scope_name)
    return parents


def matches_scope_filter(key, scope_filter):
    """
    Check if key matches any glob pattern in scope_filter.
    No filter = match all members in scope.
    """
    if not scope_filter:
        return True
    return any(fnmatch.fnmatch(key, pattern) for pattern in scope_filter)


def is_runtime_active_sop(sop_def):
    """
    Return True when a SOP should participate in runtime validation.
    Missing status => active (backward compatible).
    """
    return sop_def.get("status", "active") == "active"


# ---------------------------------------------------------------------------
# SOP matching
# ---------------------------------------------------------------------------

def find_matching_sops(action, sops, scope_graph):
    """
    Find all SOPs that apply to an action key.

    Two paths:
      1. Direct: SOP.scope == action (key-level SOP)
      2. Scope graph: action in scope, SOP.scope == scope_name (scope-level SOP)
         + scope_filter matching

    Returns list of (sop_id, sop_def).
    """
    matched = []
    parent_scopes = find_all_parent_scopes(action, scope_graph)

    for sop_id, sop_def in sops.items():
        # Skip documentation keys
        if sop_id.startswith("_"):
            continue
        if not isinstance(sop_def, dict):
            continue
        if not is_runtime_active_sop(sop_def):
            continue

        sop_scope = sop_def.get("scope", "")

        # Path 1: Direct match (key-level SOP)
        if sop_scope == action:
            matched.append((sop_id, sop_def))
            continue

        # Path 2: Scope graph match (scope-level SOP)
        if sop_scope in parent_scopes:
            if matches_scope_filter(action, sop_def.get("scope_filter")):
                matched.append((sop_id, sop_def))

    return matched


# ---------------------------------------------------------------------------
# Requirement checking
# ---------------------------------------------------------------------------

def check_exists_before(req_key, step_index, steps):
    """Check that req_key appears as action in some step before step_index."""
    for i in range(step_index):
        if steps[i].get("action") == req_key:
            return True, f"found at step {steps[i]['step']} (before current)"
    return False, f"missing '{req_key}' before current step"


def check_exists_before_ordered(req_keys, step_index, steps):
    """
    Check that req_keys appear before current step in declared order.
    Uses advancing search_start to enforce strict ordering.
    """
    found_positions = []
    search_start = 0

    for req_key in req_keys:
        found_index = None
        for i in range(search_start, step_index):
            if steps[i].get("action") == req_key:
                found_index = i
                break
        if found_index is None:
            return False, f"ordered requirement '{req_key}' not found before current step"
        found_positions.append((req_key, found_index))
        search_start = found_index + 1

    sequence = " -> ".join(req_keys)
    detail_positions = ", ".join(
        f"{rk}@step {steps[idx].get('step', idx + 1)}"
        for rk, idx in found_positions
    )
    return True, f"ordered sequence satisfied: {sequence} ({detail_positions})"


def check_exists_after(req_key, step_index, steps):
    """Check that req_key appears as action in some step after step_index."""
    for i in range(step_index + 1, len(steps)):
        if steps[i].get("action") == req_key:
            return True, f"found at step {steps[i]['step']} (after current)"
    return False, f"missing '{req_key}' after current step"


def check_self_constraint(constraint, step):
    """Check that step declares a self-constraint in its constraints array."""
    constraints = step.get("constraints", [])
    if constraint in constraints:
        return True, f"step {step['step']} declares '{constraint}'"
    return False, f"step {step['step']} missing constraint '{constraint}'"


# ---------------------------------------------------------------------------
# Target <-> Scope consistency check (anti-bypass)
# ---------------------------------------------------------------------------

GENERIC_WRITE_KEYS = {"modify-file", "create-file", "delete-file"}


def check_target_scope(action, target, target_scope_map, scope_graph, vocabulary):
    """
    If step's target matches a known scope via target_scope_map,
    reject generic write keys -- force agent to use specific vocabulary key.

    Prevents bypass: e.g., using modify-file on src/main.py
    instead of modify-source.
    """
    if not target or action not in GENERIC_WRITE_KEYS:
        return True, None

    for pattern, scope_name in target_scope_map.items():
        if fnmatch.fnmatch(target, pattern) or target == pattern:
            # Collect write-type members from scope as suggestions
            suggestions = []
            scope_def = scope_graph.get(scope_name, {})
            for member in scope_def.get("members", []):
                if member in vocabulary and member.startswith(
                    ("modify-", "create-", "delete-", "write-", "append-")
                ):
                    suggestions.append(member)

            hint = ", ".join(suggestions[:5]) if suggestions else scope_name
            return False, (
                f"target '{target}' belongs to scope '{scope_name}', "
                f"use specific key (e.g., {hint}) instead of generic '{action}'"
            )

    return True, None


# ---------------------------------------------------------------------------
# Core validation
# ---------------------------------------------------------------------------

def validate_plan(plan_data, sops_data):
    """
    Validate a plan's steps against SOP rules.

    For each step:
      1. Validate action in vocabulary
      2. Check target <-> scope consistency (anti-bypass)
      3. Find matching SOPs (direct + scope traversal)
      4. Check requires_before / requires_after / ordered / self_constraints

    Returns: (passed: bool, results: list[dict])
    """
    vocabulary = sops_data.get("vocabulary", {})
    scope_graph = sops_data.get("scope_graph", {})
    sops = sops_data.get("sops", {})
    target_scope_map = sops_data.get("target_scope_map", {})
    steps = plan_data.get("steps", [])

    results = []
    all_passed = True

    for idx, step in enumerate(steps):
        action = step.get("action", "")
        target = step.get("target", "")
        step_num = step.get("step", idx + 1)

        # 1. Validate action field exists
        if not action:
            results.append({
                "step": step_num,
                "sop_id": "-",
                "check": "vocabulary",
                "satisfied": False,
                "detail": "step missing 'action' field"
            })
            all_passed = False
            continue

        # 2. Validate action in vocabulary
        if action not in vocabulary:
            results.append({
                "step": step_num,
                "sop_id": "-",
                "check": "vocabulary",
                "satisfied": False,
                "detail": f"action '{action}' not in vocabulary"
            })
            all_passed = False
            continue

        # 3. Target <-> Scope consistency
        satisfied, detail = check_target_scope(
            action, target, target_scope_map, scope_graph, vocabulary
        )
        if not satisfied:
            results.append({
                "step": step_num,
                "sop_id": "-",
                "check": "target_scope",
                "satisfied": False,
                "detail": detail
            })
            all_passed = False

        # 4. Find matching SOPs
        matched_sops = find_matching_sops(action, sops, scope_graph)

        # 5. Check requirements from each matching SOP
        for sop_id, sop_def in matched_sops:
            # requires_before
            for req_key in sop_def.get("requires_before", []):
                satisfied, detail = check_exists_before(req_key, idx, steps)
                results.append({
                    "step": step_num,
                    "sop_id": sop_id,
                    "check": f"requires_before:{req_key}",
                    "satisfied": satisfied,
                    "detail": detail
                })
                if not satisfied:
                    all_passed = False

            # requires_after
            for req_key in sop_def.get("requires_after", []):
                satisfied, detail = check_exists_after(req_key, idx, steps)
                results.append({
                    "step": step_num,
                    "sop_id": sop_id,
                    "check": f"requires_after:{req_key}",
                    "satisfied": satisfied,
                    "detail": detail
                })
                if not satisfied:
                    all_passed = False

            # requires_before_ordered
            ordered_reqs = sop_def.get("requires_before_ordered", [])
            if ordered_reqs:
                satisfied, detail = check_exists_before_ordered(ordered_reqs, idx, steps)
                results.append({
                    "step": step_num,
                    "sop_id": sop_id,
                    "check": f"requires_before_ordered:{'->'.join(ordered_reqs)}",
                    "satisfied": satisfied,
                    "detail": detail
                })
                if not satisfied:
                    all_passed = False

            # self_constraints
            for constraint in sop_def.get("self_constraints", []):
                satisfied, detail = check_self_constraint(constraint, step)
                results.append({
                    "step": step_num,
                    "sop_id": sop_id,
                    "check": f"self_constraint:{constraint}",
                    "satisfied": satisfied,
                    "detail": detail
                })
                if not satisfied:
                    all_passed = False

    return all_passed, results


# ---------------------------------------------------------------------------
# Dry run: validate sops.json integrity
# ---------------------------------------------------------------------------

def validate_sops_integrity(sops_data):
    """Check sops.json internal consistency."""
    errors = []
    vocabulary = sops_data.get("vocabulary", {})
    scope_graph = sops_data.get("scope_graph", {})
    sops = sops_data.get("sops", {})

    # Check scope_graph members reference valid keys or scopes
    for scope_name, scope_def in scope_graph.items():
        for member in scope_def.get("members", []):
            if member not in vocabulary and member not in scope_graph:
                errors.append(
                    f"scope '{scope_name}': member '{member}' "
                    f"not in vocabulary or scope_graph"
                )

    # Check SOP definitions
    active_sops = []
    for sop_id, sop_def in sops.items():
        if sop_id.startswith("_"):
            continue
        if not isinstance(sop_def, dict):
            continue

        status = sop_def.get("status", "active")
        if status not in {"active", "deprecated", "disabled"}:
            errors.append(
                f"SOP '{sop_id}': invalid status '{status}' "
                f"(must be active/deprecated/disabled)"
            )

        scope = sop_def.get("scope", "")
        if scope not in vocabulary and scope not in scope_graph:
            errors.append(
                f"SOP '{sop_id}': scope '{scope}' "
                f"not in vocabulary or scope_graph"
            )

        # Check all referenced keys exist in vocabulary
        for field in ("requires_before", "requires_after",
                       "requires_before_ordered", "forbids_before"):
            for req_key in sop_def.get(field, []):
                if req_key not in vocabulary:
                    errors.append(
                        f"SOP '{sop_id}': {field} '{req_key}' not in vocabulary"
                    )

        if "requires_before_ordered" in sop_def:
            reqs = sop_def.get("requires_before_ordered", [])
            if not isinstance(reqs, list) or len(reqs) < 2:
                errors.append(
                    f"SOP '{sop_id}': requires_before_ordered must be "
                    f"an array with at least 2 items"
                )

        if is_runtime_active_sop(sop_def):
            active_sops.append((sop_id, sop_def))

    # Check target_scope_map references valid scopes or keys
    target_scope_map = sops_data.get("target_scope_map", {})
    for pattern, scope_ref in target_scope_map.items():
        if scope_ref not in scope_graph and scope_ref not in vocabulary:
            errors.append(
                f"target_scope_map: '{pattern}' -> '{scope_ref}' "
                f"not in scope_graph or vocabulary"
            )

    # Check for circular scope references
    def has_cycle(name, path):
        if name in path:
            return True
        if name not in scope_graph:
            return False
        new_path = path | {name}
        for member in scope_graph[name].get("members", []):
            if member in scope_graph and has_cycle(member, new_path):
                return True
        return False

    for scope_name in scope_graph:
        if has_cycle(scope_name, set()):
            errors.append(f"scope '{scope_name}': circular reference detected")

    # Check active rule conflicts on the same scope
    for i, (sop_a_id, sop_a) in enumerate(active_sops):
        scope_a = sop_a.get("scope")
        requires_a = set(sop_a.get("requires_before", []))
        forbids_a = set(sop_a.get("forbids_before", []))

        # Self-conflict
        for req in sorted(requires_a & forbids_a):
            errors.append(
                f"SOP '{sop_a_id}': simultaneously requires_before "
                f"and forbids_before '{req}'"
            )

        for sop_b_id, sop_b in active_sops[i + 1:]:
            if scope_a != sop_b.get("scope"):
                continue
            requires_b = set(sop_b.get("requires_before", []))
            forbids_b = set(sop_b.get("forbids_before", []))

            for req in sorted((requires_a & forbids_b) | (requires_b & forbids_a)):
                errors.append(
                    f"SOP conflict: '{sop_a_id}' and '{sop_b_id}' on scope "
                    f"'{scope_a}' have contradictory before-constraints on '{req}'"
                )

    return errors


# ---------------------------------------------------------------------------
# Output formatting
# ---------------------------------------------------------------------------

def format_results(results, verbose=False):
    """Format validation results for terminal output."""
    lines = []
    by_step = {}
    for r in results:
        step_num = r["step"]
        if step_num not in by_step:
            by_step[step_num] = []
        by_step[step_num].append(r)

    for step_num in sorted(by_step.keys()):
        step_results = by_step[step_num]
        failed = [r for r in step_results if not r["satisfied"]]
        passed = [r for r in step_results if r["satisfied"]]

        if failed:
            lines.append(f"\n  Step {step_num}:")
            for r in failed:
                lines.append(f"    \u2717 [{r['sop_id']}] {r['check']}: {r['detail']}")
            if verbose:
                for r in passed:
                    lines.append(f"    \u2713 [{r['sop_id']}] {r['check']}: {r['detail']}")
        elif verbose:
            lines.append(f"\n  Step {step_num}:")
            for r in passed:
                lines.append(f"    \u2713 [{r['sop_id']}] {r['check']}: {r['detail']}")

    return "\n".join(lines)


def format_missing_summary(results):
    """Generate concise summary of missing requirements for agent feedback."""
    missing = [r for r in results if not r["satisfied"]]
    if not missing:
        return ""

    seen = set()
    unique = []
    for r in missing:
        key = (r["sop_id"], r["check"])
        if key not in seen:
            seen.add(key)
            unique.append(r)

    lines = ["Missing requirements:"]
    for r in unique:
        lines.append(f"  - {r['check']} (SOP: {r['sop_id']}, step {r['step']})")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="SOP Plan Validator — verify steps.json against SOP constraints"
    )
    parser.add_argument("plan_file", nargs="?", help="steps.json file path")
    parser.add_argument("--sops", default=SOPS_FILE, help="sops.json path")
    parser.add_argument("--dry-run", action="store_true",
                        help="only check sops.json integrity, don't validate a plan")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="show all check details (including passed)")
    parser.add_argument("--json", action="store_true",
                        help="output results as JSON")
    args = parser.parse_args()

    # Load SOPs
    try:
        sops_data = load_sops(args.sops)
    except (FileNotFoundError, json.JSONDecodeError, ValueError) as e:
        print(f"Error: failed to load sops.json: {e}", file=sys.stderr)
        sys.exit(2)

    # Dry run: validate sops.json only
    if args.dry_run:
        errors = validate_sops_integrity(sops_data)
        if errors:
            print("sops.json has issues:")
            for e in errors:
                print(f"  \u2717 {e}")
            sys.exit(1)
        else:
            vocab = {k: v for k, v in sops_data.get("vocabulary", {}).items()
                     if not k.startswith("_")}
            scope_count = len(sops_data.get("scope_graph", {}))
            active = inactive = 0
            for k, v in sops_data.get("sops", {}).items():
                if k.startswith("_") or not isinstance(v, dict):
                    continue
                if is_runtime_active_sop(v):
                    active += 1
                else:
                    inactive += 1
            print(f"sops.json OK: {len(vocab)} vocabulary keys, "
                  f"{scope_count} scopes, {active} active SOPs, "
                  f"{inactive} inactive SOPs")
            sys.exit(0)

    # Need plan file
    if not args.plan_file:
        parser.print_help()
        sys.exit(2)

    # Load plan
    try:
        plan_data = load_plan(args.plan_file)
    except (FileNotFoundError, json.JSONDecodeError, ValueError) as e:
        print(f"Error: failed to load plan: {e}", file=sys.stderr)
        sys.exit(2)

    # Validate
    passed, results = validate_plan(plan_data, sops_data)

    if args.json:
        output = {
            "passed": passed,
            "plan": os.path.basename(args.plan_file),
            "total_checks": len(results),
            "passed_checks": sum(1 for r in results if r["satisfied"]),
            "failed_checks": sum(1 for r in results if not r["satisfied"]),
            "results": results,
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        step_count = len(plan_data.get("steps", []))
        total = len(results)
        failed = sum(1 for r in results if not r["satisfied"])

        if passed:
            print(f"PASS — {step_count} steps, {total} checks all passed")
        else:
            print(f"REJECT — {step_count} steps, {failed}/{total} checks failed")
            print(format_results(results, verbose=args.verbose))
            print()
            print(format_missing_summary(results))

    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
