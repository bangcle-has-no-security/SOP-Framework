#!/usr/bin/env python3
"""
gate.py — SOP Runtime Hook (PreToolUse)

This script is invoked by the AI coding tool (e.g., Claude Code) before each
tool use. It enforces SOP compliance at runtime by checking that the agent
has declared a valid plan and step before making changes.

Integration:
  In .claude/settings.json or equivalent:
  {
    "hooks": {
      "PreToolUse": [
        {
          "matcher": "Edit|Write|Bash",
          "command": "python3 /path/to/gate.py"
        }
      ]
    }
  }

Protocol:
  - The agent declares its current plan and step before each action:
    echo "SOP:<agent>/<plan-id> STEP:<n>" > .sop-state/current
  - Or via Bash prefix:
    echo "SOP:<agent>/<plan-id> STEP:<n>" && <actual command>

  - gate.py reads the declaration and validates:
    1. Plan file exists (<agent>/<plan-id>.steps.json)
    2. Step exists in plan

  - ALLOW: exit 0 (no output)
  - DENY: exit with JSON containing permissionDecision: "deny"

Design:
  - Fail-open: if gate.py crashes, it allows the action (logs warning)
  - Read-only tools (Read, Glob, Grep) are always allowed
  - Meta operations (modifying sop-framework/ itself) are always allowed
"""

import json
import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR) if os.path.basename(SCRIPT_DIR) == "sop-framework" else SCRIPT_DIR
STATE_DIR = os.path.join(SCRIPT_DIR, ".sop-state")

# Tools that are always safe (read-only)
SAFE_TOOLS = {"Read", "Glob", "Grep", "LSP", "WebSearch", "WebFetch", "AskUserQuestion"}

# Regex for SOP declaration: SOP:<agent>/<plan-id> STEP:<n>
SOP_PATTERN = re.compile(r"SOP:(\w[\w-]*)/(plan-\d{3,})\s+STEP:(\d+)")
BASH_SOP_PATTERN = re.compile(r'^echo\s+"SOP:(\w[\w-]*)/(plan-\d{3,})\s+STEP:(\d+)"\s*&&')


def allow():
    """Allow the tool use — exit silently."""
    sys.exit(0)


def deny(reason):
    """Deny the tool use — output structured JSON."""
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason
        }
    }
    print(json.dumps(output))
    sys.exit(0)


def read_stdin():
    """Read hook input from stdin (JSON with tool_name, tool_input, etc.)."""
    try:
        return json.load(sys.stdin)
    except (json.JSONDecodeError, EOFError):
        return {}


def parse_current_file():
    """Read SOP declaration from .sop-state/current file."""
    current_file = os.path.join(STATE_DIR, "current")
    if not os.path.exists(current_file):
        return None

    try:
        with open(current_file) as f:
            content = f.read().strip()
        match = SOP_PATTERN.search(content)
        if match:
            return match.group(1), match.group(2), int(match.group(3))
    except (IOError, OSError):
        pass

    return None


def parse_bash_prefix(command):
    """Parse SOP declaration from Bash command prefix."""
    if not command:
        return None
    match = BASH_SOP_PATTERN.match(command.strip())
    if match:
        return match.group(1), match.group(2), int(match.group(3))
    return None


def validate_step(agent, plan_id, step_num):
    """
    Validate that the declared plan/step exists.

    Returns (ok, reason).
    """
    # Find plan file
    plan_file = os.path.join(SCRIPT_DIR, agent, f"{plan_id}.steps.json")
    if not os.path.exists(plan_file):
        return False, f"Plan file not found: {agent}/{plan_id}.steps.json"

    try:
        with open(plan_file) as f:
            plan = json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        return False, f"Failed to read plan: {e}"

    steps = plan.get("steps", [])
    step = next((s for s in steps if s.get("step") == step_num), None)
    if not step:
        return False, f"Step {step_num} not found in {plan_id}"

    return True, None


def is_meta_operation(tool_input):
    """Check if the operation targets sop-framework itself (meta-operation, always allowed)."""
    target = tool_input.get("file_path", "") or tool_input.get("path", "")
    if not target:
        return False
    return "sop-framework" in target or ".sop-state" in target


def main():
    try:
        hook_input = read_stdin()
        tool_name = hook_input.get("tool_name", "")
        tool_input = hook_input.get("tool_input", {})

        # Layer 1: Safe tools always pass
        if tool_name in SAFE_TOOLS:
            allow()

        # Layer 1: Meta operations always pass
        if is_meta_operation(tool_input):
            allow()

        # Layer 1: Read operations in Bash (no side effects)
        if tool_name == "Bash":
            command = tool_input.get("command", "")
            # Pure echo with no redirect
            if command.strip().startswith("echo") and ">" not in command and "|" not in command:
                allow()

        # Layer 2: Check for SOP declaration
        declaration = None

        # Try .sop-state/current file
        declaration = parse_current_file()

        # Try Bash prefix
        if not declaration and tool_name == "Bash":
            command = tool_input.get("command", "")
            declaration = parse_bash_prefix(command)

        if not declaration:
            deny(
                "No SOP declaration found. Before making changes, declare your "
                "plan and step:\n"
                "  echo \"SOP:<agent>/<plan-id> STEP:<n>\" > .sop-state/current\n"
                "Or use Bash prefix:\n"
                "  echo \"SOP:<agent>/<plan-id> STEP:<n>\" && <your command>"
            )

        agent, plan_id, step_num = declaration

        # Layer 2: Validate plan/step
        ok, reason = validate_step(agent, plan_id, step_num)
        if not ok:
            deny(f"SOP validation failed: {reason}")

        # All checks passed
        allow()

    except Exception as e:
        # Layer 3: Fail-open — if gate crashes, allow the action
        # Log warning to stderr but don't block
        print(f"gate.py warning: {e}", file=sys.stderr)
        allow()


if __name__ == "__main__":
    main()
