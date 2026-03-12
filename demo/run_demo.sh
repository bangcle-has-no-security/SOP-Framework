#!/usr/bin/env bash
# SOP Framework Demo — Interactive demonstration of all key features
# Usage: bash demo/run_demo.sh

set -euo pipefail
cd "$(dirname "$0")/.."

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m' # No Color

section() {
    echo ""
    echo -e "${BLUE}${BOLD}════════════════════════════════════════════════════════════${NC}"
    echo -e "${BLUE}${BOLD}  $1${NC}"
    echo -e "${BLUE}${BOLD}════════════════════════════════════════════════════════════${NC}"
    echo ""
}

subsection() {
    echo -e "${YELLOW}--- $1 ---${NC}"
}

pause() {
    echo ""
    echo -e "${BOLD}Press Enter to continue...${NC}"
    read -r
}

# ═══════════════════════════════════════════════════════════
section "SOP Framework Demo"
echo "This demo shows how the SOP Framework enforces AI agent"
echo "behavior through deterministic verification — replacing"
echo "probabilistic compliance with machine-checked constraints."
echo ""
echo -e "Architecture: ${BOLD}Vocabulary (47 keys)${NC} → ${BOLD}Scope Graph (9)${NC} → ${BOLD}SOP Rules (26)${NC}"
pause

# ═══════════════════════════════════════════════════════════
section "1. System Integrity Check"
echo "First, verify sops.json is internally consistent:"
echo -e "  ${BOLD}python3 validate_plan.py --dry-run${NC}"
echo ""
python3 validate_plan.py --dry-run
pause

# ═══════════════════════════════════════════════════════════
section "2. Basic Compliance — Source Code Modification"
echo "Scenario: An AI agent wants to modify source code."
echo "The SOP requires: read first → checkpoint commit → modify → run tests."
echo ""
subsection "Compliant plan (all prerequisites satisfied)"
python3 validate_plan.py examples/pass/basic-source-modify.steps.json -v
echo ""
subsection "Non-compliant plan (missing tests after modification)"
python3 validate_plan.py examples/reject/missing-tests.steps.json 2>&1 || true
pause

# ═══════════════════════════════════════════════════════════
section "3. Anti-Bypass Mechanism"
echo "Scenario: Agent tries to use generic 'modify-file' on src/main.py"
echo "instead of the specific 'modify-source' key."
echo ""
echo "The target_scope_map detects that src/** belongs to 'source-code'"
echo "scope and rejects the generic key:"
echo ""
python3 validate_plan.py examples/reject/bypass-with-generic.steps.json 2>&1 || true
pause

# ═══════════════════════════════════════════════════════════
section "4. Ordered Dependencies — Deployment Pipeline"
echo "Scenario: Deploy to production requires strict ordering:"
echo "  build-artifact → deploy-staging → run-smoke-tests → deploy-production"
echo ""
subsection "Correct order"
python3 validate_plan.py examples/pass/cascade-deploy.steps.json -v
echo ""
subsection "Wrong order (smoke tests before staging)"
python3 validate_plan.py examples/reject/wrong-order-deploy.steps.json 2>&1 || true
pause

# ═══════════════════════════════════════════════════════════
section "5. Database Safety — Migration Flow"
echo "Scenario: Database migration requires backup + reversibility check."
echo ""
subsection "Complete migration flow"
python3 validate_plan.py examples/pass/migration-full.steps.json -v
echo ""
subsection "Migration without backup"
python3 validate_plan.py examples/reject/missing-backup.steps.json 2>&1 || true
pause

# ═══════════════════════════════════════════════════════════
section "6. Planning Chain — Ordered Dependencies"
echo "Scenario: Plan generation must follow strict order:"
echo "  write-plan → write-impact-analysis → write-constraint-check → write-execution-script"
echo ""
python3 validate_plan.py examples/pass/ordered-release.steps.json -v
pause

# ═══════════════════════════════════════════════════════════
section "7. Break-Glass Self-Repair"
echo "Scenario: When SOP rules themselves have bugs, the system must"
echo "allow controlled repair without permanently locking itself out."
echo ""
subsection "Correct break-glass flow"
python3 validate_plan.py examples/pass/break-glass-repair.steps.json -v
echo ""
subsection "Attempting to modify SOPs without break-glass"
python3 validate_plan.py examples/reject/no-breakglass-sop-modify.steps.json 2>&1 || true
pause

# ═══════════════════════════════════════════════════════════
section "8. Conflict Detection"
echo "Scenario: Two SOP rules contradict each other."
echo "One requires 'run-tests' before deploy, another forbids it."
echo ""
echo "The --dry-run check catches this automatically:"
echo ""
python3 validate_plan.py --dry-run --sops examples/conflict/conflicting-deploy-rules.json 2>&1 || true
pause

# ═══════════════════════════════════════════════════════════
section "9. Context Compression — The Key Insight"
echo ""
WITHOUT=$(wc -l < comparison/without_sop/CLAUDE.md)
WITH=$(wc -l < comparison/with_sop/CLAUDE.md)
REDUCTION=$(( (WITHOUT - WITH) * 100 / WITHOUT ))
echo -e "  CLAUDE.md WITHOUT SOP: ${RED}${WITHOUT} lines${NC} (all rules inline as prose)"
echo -e "  CLAUDE.md WITH SOP:    ${GREEN}${WITH} lines${NC} (only non-SOP-izable content)"
echo -e "  Reduction:             ${GREEN}${REDUCTION}%${NC}"
echo ""
echo "Rules didn't disappear — they moved to sops.json where they're"
echo "machine-enforced instead of attention-dependent."
echo ""
echo "The AI's context window is freed for actual work:"
echo "  design decisions, creative problem-solving, user communication."
pause

# ═══════════════════════════════════════════════════════════
section "Summary"
echo "The SOP Framework demonstrates:"
echo ""
echo "  1. DETERMINISTIC enforcement — not probabilistic compliance"
echo "  2. CONTEXT COMPRESSION — rules outside the AI's context"
echo "  3. SCALABILITY — add rules by editing JSON, not prompts"
echo "  4. CONFLICT DETECTION — system catches contradictions"
echo "  5. ANTI-BYPASS — can't use generic keys on scoped targets"
echo "  6. SELF-REPAIR — break-glass protocol prevents lockout"
echo "  7. MULTI-AGENT — all agents share the same verified ruleset"
echo ""
echo -e "${GREEN}${BOLD}From probabilistic compliance to deterministic enforcement.${NC}"
echo -e "${GREEN}${BOLD}This is AI Pro.${NC}"
echo ""
