#!/usr/bin/env python3
"""
test_validator.py — Comprehensive pytest test suite for the SOP Framework validator.

Tests cover:
  - sops.json integrity (dry-run)
  - 8 pass examples (one per file in examples/pass/)
  - 6 reject examples (one per file in examples/reject/)
  - 2 conflict detection tests (examples/conflict/)
  - Unit tests for core functions (key_in_scope, find_all_parent_scopes,
    matches_scope_filter, check_target_scope_bypass)
"""

import json
import sys
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Path setup — allow importing from the parent directory
# ---------------------------------------------------------------------------

FRAMEWORK_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(FRAMEWORK_DIR))

from validate_plan import (  # noqa: E402
    validate_plan,
    validate_sops_integrity,
    load_sops,
    load_plan,
    key_in_scope,
    find_all_parent_scopes,
    matches_scope_filter,
    check_target_scope,
    GENERIC_WRITE_KEYS,
)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

SOPS_JSON = FRAMEWORK_DIR / "sops.json"
EXAMPLES_PASS = FRAMEWORK_DIR / "examples" / "pass"
EXAMPLES_REJECT = FRAMEWORK_DIR / "examples" / "reject"
EXAMPLES_CONFLICT = FRAMEWORK_DIR / "examples" / "conflict"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def sops_data():
    """Load the canonical sops.json once for the entire test session."""
    return load_sops(str(SOPS_JSON))


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _load_example(path: Path) -> dict:
    """Load and return a JSON example file."""
    with open(path) as f:
        return json.load(f)


def _failed_results(results: list[dict]) -> list[dict]:
    """Filter to only unsatisfied check results."""
    return [r for r in results if not r["satisfied"]]


# ===========================================================================
# 1. Integrity tests
# ===========================================================================

class TestIntegrity:
    """sops.json internal consistency (the --dry-run equivalent)."""

    def test_sops_integrity(self, sops_data):
        errors = validate_sops_integrity(sops_data)
        assert errors == [], f"sops.json has integrity errors: {errors}"


# ===========================================================================
# 2. Pass examples — each must validate without errors
# ===========================================================================

PASS_CASES = [
    ("basic-source-modify.steps.json", "test_pass_basic_source_modify"),
    ("cascade-deploy.steps.json", "test_pass_cascade_deploy"),
    ("ordered-release.steps.json", "test_pass_ordered_release"),
    ("migration-full.steps.json", "test_pass_migration_full"),
    ("multi-file-refactor.steps.json", "test_pass_multi_file_refactor"),
    ("doc-create-with-index.steps.json", "test_pass_doc_create_with_index"),
    ("security-aware-modify.steps.json", "test_pass_security_aware_modify"),
    ("break-glass-repair.steps.json", "test_pass_break_glass_repair"),
]


class TestPassExamples:
    """Each pass example must validate successfully (passed == True)."""

    @pytest.mark.parametrize(
        "filename",
        [c[0] for c in PASS_CASES],
        ids=[c[1] for c in PASS_CASES],
    )
    def test_pass_example(self, filename, sops_data):
        plan_data = _load_example(EXAMPLES_PASS / filename)
        passed, results = validate_plan(plan_data, sops_data)
        failed = _failed_results(results)
        assert passed is True, (
            f"{filename} should PASS but got {len(failed)} failure(s): "
            + "; ".join(r["detail"] for r in failed)
        )


# ===========================================================================
# 3. Reject examples — each must fail with specific errors
# ===========================================================================

class TestRejectExamples:
    """Each reject example must fail (passed == False) with expected errors."""

    def test_reject_missing_tests(self, sops_data):
        """modify-source without run-tests after -> source-modify-gate violation."""
        plan_data = _load_example(
            EXAMPLES_REJECT / "missing-tests.steps.json"
        )
        passed, results = validate_plan(plan_data, sops_data)
        assert passed is False

        failed = _failed_results(results)
        # Must report missing run-tests after modify-source
        details = [r["detail"] for r in failed]
        assert any("run-tests" in d and "after" in d for d in details), (
            f"Expected 'run-tests' after error, got: {details}"
        )
        # Confirm the SOP that triggered it
        sop_ids = [r["sop_id"] for r in failed]
        assert "source-modify-gate" in sop_ids

    def test_reject_wrong_order_deploy(self, sops_data):
        """deploy-production with wrong prerequisite order -> ordered violation."""
        plan_data = _load_example(
            EXAMPLES_REJECT / "wrong-order-deploy.steps.json"
        )
        passed, results = validate_plan(plan_data, sops_data)
        assert passed is False

        failed = _failed_results(results)
        details = [r["detail"] for r in failed]
        # The ordered requirement should fail — run-smoke-tests appears
        # before build-artifact so the strict order is broken
        assert any("ordered" in d.lower() or "not found" in d for d in details), (
            f"Expected ordered requirement error, got: {details}"
        )
        sop_ids = [r["sop_id"] for r in failed]
        assert "deploy-production-ordered" in sop_ids

    def test_reject_bypass_with_generic(self, sops_data):
        """modify-file on src/main.py -> target_scope anti-bypass violation."""
        plan_data = _load_example(
            EXAMPLES_REJECT / "bypass-with-generic.steps.json"
        )
        passed, results = validate_plan(plan_data, sops_data)
        assert passed is False

        failed = _failed_results(results)
        details = [r["detail"] for r in failed]
        # Must report target_scope bypass — suggesting modify-source
        assert any("source-code" in d for d in details), (
            f"Expected scope 'source-code' in error, got: {details}"
        )
        assert any("modify-source" in d for d in details), (
            f"Expected 'modify-source' suggestion, got: {details}"
        )
        checks = [r["check"] for r in failed]
        assert "target_scope" in checks

    def test_reject_missing_backup(self, sops_data):
        """create-migration and run-migration without backup-database."""
        plan_data = _load_example(
            EXAMPLES_REJECT / "missing-backup.steps.json"
        )
        passed, results = validate_plan(plan_data, sops_data)
        assert passed is False

        failed = _failed_results(results)
        details = [r["detail"] for r in failed]
        # Both create-migration and run-migration should flag missing backup
        assert any("backup-database" in d for d in details), (
            f"Expected 'backup-database' error, got: {details}"
        )
        # Confirm violations come from the migration SOPs
        sop_ids = {r["sop_id"] for r in failed}
        assert sop_ids & {"migration-create-gate", "migration-run-gate"}, (
            f"Expected migration SOPs, got: {sop_ids}"
        )

    def test_reject_skip_review_merge(self, sops_data):
        """git-merge without code-review -> git-merge-gate violation."""
        plan_data = _load_example(
            EXAMPLES_REJECT / "skip-review-merge.steps.json"
        )
        passed, results = validate_plan(plan_data, sops_data)
        assert passed is False

        failed = _failed_results(results)
        details = [r["detail"] for r in failed]
        assert any("code-review" in d for d in details), (
            f"Expected 'code-review' error, got: {details}"
        )
        sop_ids = [r["sop_id"] for r in failed]
        assert "git-merge-gate" in sop_ids

    def test_reject_no_breakglass_sop_modify(self, sops_data):
        """modify-sop-rules without enter-break-glass -> sop-modify-gate violation."""
        plan_data = _load_example(
            EXAMPLES_REJECT / "no-breakglass-sop-modify.steps.json"
        )
        passed, results = validate_plan(plan_data, sops_data)
        assert passed is False

        failed = _failed_results(results)
        details = [r["detail"] for r in failed]
        assert any("enter-break-glass" in d for d in details), (
            f"Expected 'enter-break-glass' error, got: {details}"
        )
        sop_ids = [r["sop_id"] for r in failed]
        assert "sop-modify-gate" in sop_ids


# ===========================================================================
# 4. Conflict detection tests
# ===========================================================================

class TestConflictDetection:
    """validate_sops_integrity must detect conflicting rules."""

    def test_conflict_deploy_rules(self):
        """deploy-production: requires_before vs forbids_before on run-tests."""
        conflict_data = _load_example(
            EXAMPLES_CONFLICT / "conflicting-deploy-rules.json"
        )
        errors = validate_sops_integrity(conflict_data)
        assert len(errors) > 0, "Should detect deploy rule conflicts"
        error_text = "\n".join(errors)
        assert "run-tests" in error_text, (
            f"Expected conflict about 'run-tests', got: {errors}"
        )
        assert "conflict" in error_text.lower() or "contradictory" in error_text.lower(), (
            f"Expected 'conflict' or 'contradictory' in errors, got: {errors}"
        )

    def test_conflict_scope_rules(self):
        """source-code scope: requires_before vs forbids_before on read-source."""
        conflict_data = _load_example(
            EXAMPLES_CONFLICT / "conflicting-scope-rules.json"
        )
        errors = validate_sops_integrity(conflict_data)
        assert len(errors) > 0, "Should detect scope rule conflicts"
        error_text = "\n".join(errors)
        assert "read-source" in error_text, (
            f"Expected conflict about 'read-source', got: {errors}"
        )
        assert "conflict" in error_text.lower() or "contradictory" in error_text.lower(), (
            f"Expected 'conflict' or 'contradictory' in errors, got: {errors}"
        )


# ===========================================================================
# 5. Unit tests for core functions
# ===========================================================================

class TestKeyInScope:
    """Unit tests for key_in_scope — scope membership detection."""

    @pytest.fixture
    def scope_graph(self, sops_data):
        return sops_data["scope_graph"]

    def test_direct_member(self, scope_graph):
        """modify-source is a direct member of source-code."""
        assert key_in_scope("modify-source", "source-code", scope_graph) is True

    def test_not_member(self, scope_graph):
        """run-tests is NOT a member of source-code."""
        assert key_in_scope("run-tests", "source-code", scope_graph) is False

    def test_nested_scope_member(self, scope_graph):
        """modify-source is in source-code, which is in release-process (nested)."""
        assert key_in_scope("modify-source", "release-process", scope_graph) is True

    def test_nonexistent_scope(self, scope_graph):
        """Querying a scope that does not exist returns False."""
        assert key_in_scope("modify-source", "nonexistent", scope_graph) is False

    def test_nonexistent_key(self, scope_graph):
        """Querying a key that does not exist returns False."""
        assert key_in_scope("nonexistent-key", "source-code", scope_graph) is False

    def test_circular_reference_safety(self):
        """Circular scope references should not cause infinite recursion."""
        circular_graph = {
            "scope-a": {"members": ["scope-b", "key-x"]},
            "scope-b": {"members": ["scope-a", "key-y"]},
        }
        assert key_in_scope("key-x", "scope-a", circular_graph) is True
        assert key_in_scope("key-y", "scope-a", circular_graph) is True
        assert key_in_scope("key-z", "scope-a", circular_graph) is False


class TestFindAllParentScopes:
    """Unit tests for find_all_parent_scopes — transitive scope detection."""

    @pytest.fixture
    def scope_graph(self, sops_data):
        return sops_data["scope_graph"]

    def test_direct_parent(self, scope_graph):
        """modify-source should be in source-code."""
        parents = find_all_parent_scopes("modify-source", scope_graph)
        assert "source-code" in parents

    def test_transitive_parent(self, scope_graph):
        """modify-source should also be in release-process (via source-code)."""
        parents = find_all_parent_scopes("modify-source", scope_graph)
        assert "release-process" in parents

    def test_multiple_parents(self, scope_graph):
        """modify-source should be in both source-code and release-process."""
        parents = find_all_parent_scopes("modify-source", scope_graph)
        assert {"source-code", "release-process"}.issubset(parents)

    def test_no_parents(self, scope_graph):
        """A key not in any scope should return empty set."""
        parents = find_all_parent_scopes("bash-exec", scope_graph)
        assert parents == set()

    def test_deploy_production_scopes(self, scope_graph):
        """deploy-production is in deployment and release-process."""
        parents = find_all_parent_scopes("deploy-production", scope_graph)
        assert "deployment" in parents
        assert "release-process" in parents


class TestMatchesScopeFilter:
    """Unit tests for matches_scope_filter — glob matching."""

    def test_no_filter_matches_all(self):
        """Empty/None filter matches everything."""
        assert matches_scope_filter("modify-source", None) is True
        assert matches_scope_filter("modify-source", []) is True

    def test_glob_match(self):
        """'modify-*' matches 'modify-source'."""
        assert matches_scope_filter("modify-source", ["modify-*"]) is True

    def test_glob_no_match(self):
        """'create-*' does not match 'modify-source'."""
        assert matches_scope_filter("modify-source", ["create-*"]) is False

    def test_multiple_patterns(self):
        """Match if any pattern matches."""
        assert matches_scope_filter(
            "create-source", ["modify-*", "create-*"]
        ) is True

    def test_exact_match(self):
        """Exact string also works as a pattern."""
        assert matches_scope_filter("run-tests", ["run-tests"]) is True

    def test_no_partial_match(self):
        """'modify' without wildcard should NOT match 'modify-source'."""
        assert matches_scope_filter("modify-source", ["modify"]) is False


class TestCheckTargetScopeBypass:
    """Unit tests for check_target_scope — anti-bypass detection."""

    @pytest.fixture
    def scope_graph(self, sops_data):
        return sops_data["scope_graph"]

    @pytest.fixture
    def target_scope_map(self, sops_data):
        return sops_data.get("target_scope_map", {})

    @pytest.fixture
    def vocabulary(self, sops_data):
        return sops_data["vocabulary"]

    def test_generic_on_source_target_rejected(
        self, target_scope_map, scope_graph, vocabulary
    ):
        """modify-file on src/main.py should be rejected (use modify-source)."""
        ok, detail = check_target_scope(
            "modify-file", "src/main.py",
            target_scope_map, scope_graph, vocabulary,
        )
        assert ok is False
        assert "source-code" in detail
        assert "modify-source" in detail

    def test_specific_key_on_source_target_allowed(
        self, target_scope_map, scope_graph, vocabulary
    ):
        """modify-source on src/main.py should be allowed (correct key)."""
        ok, detail = check_target_scope(
            "modify-source", "src/main.py",
            target_scope_map, scope_graph, vocabulary,
        )
        assert ok is True

    def test_generic_on_unscoped_target_allowed(
        self, target_scope_map, scope_graph, vocabulary
    ):
        """modify-file on random/path.txt should be allowed (no scope match)."""
        ok, detail = check_target_scope(
            "modify-file", "random/path.txt",
            target_scope_map, scope_graph, vocabulary,
        )
        assert ok is True

    def test_no_target_always_passes(
        self, target_scope_map, scope_graph, vocabulary
    ):
        """Empty target should always pass regardless of action."""
        ok, detail = check_target_scope(
            "modify-file", "",
            target_scope_map, scope_graph, vocabulary,
        )
        assert ok is True

    def test_non_generic_key_always_passes(
        self, target_scope_map, scope_graph, vocabulary
    ):
        """Non-generic write keys skip the check entirely."""
        ok, detail = check_target_scope(
            "read-source", "src/main.py",
            target_scope_map, scope_graph, vocabulary,
        )
        assert ok is True

    def test_create_file_on_tests_rejected(
        self, target_scope_map, scope_graph, vocabulary
    ):
        """create-file on tests/test_foo.py should be rejected (use create-test)."""
        ok, detail = check_target_scope(
            "create-file", "tests/test_foo.py",
            target_scope_map, scope_graph, vocabulary,
        )
        assert ok is False
        assert "test-suite" in detail

    def test_delete_file_on_docs_rejected(
        self, target_scope_map, scope_graph, vocabulary
    ):
        """delete-file on docs/guide.md should be rejected (use delete-doc)."""
        ok, detail = check_target_scope(
            "delete-file", "docs/guide.md",
            target_scope_map, scope_graph, vocabulary,
        )
        assert ok is False
        assert "documentation" in detail
