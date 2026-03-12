# Project Rules (Without SOP System)

## General

- You are an AI coding assistant working on a web application.
- Always write clean, maintainable code.
- Follow the project's existing coding conventions.

## Source Code

- Before modifying any source file, make sure you've read and understood it first.
- Always create a git checkpoint commit before making changes to existing files.
- After modifying source code, run the test suite to verify nothing is broken.
- When creating new source files, also create corresponding test files.
- When deleting source files, check for references in other files first.

## Testing

- After creating or modifying tests, verify test coverage hasn't decreased.
- Run the full test suite before considering any task complete.
- Test files should be in the tests/ directory.

## Documentation

- When creating a new documentation file, update the docs index (docs/README.md).
- When deleting a documentation file, remove it from the docs index.
- Before tagging a release, verify documentation is up-to-date with code changes.
- Keep documentation concise — under 200 lines per file.

## Configuration

- Before modifying any config file, read it first and create a checkpoint commit.
- Environment config files (.env, .env.*) may contain secrets — always do a security review before modifying.
- After modifying CI/CD config (.github/*, .gitlab-ci.yml), run tests to verify the pipeline works.

## Database

- Before creating a migration, make a database backup.
- After creating a migration, verify it can be rolled back.
- Before running a migration, ensure both the migration script and database backup exist.
- After running a migration, run tests to verify data integrity.

## Deployment

- Never deploy to production without:
  1. All tests passing
  2. Successful staging deployment
  3. Smoke tests passing on staging
- The deployment order must be: build → staging → smoke tests → production.
- This order is strict — do not skip steps or reorder.

## Git Workflow

- Review staged changes before committing.
- Before merging a branch, ensure code review is complete and tests pass.
- Before tagging a release, ensure tests pass and documentation is fresh.

## Security

- Before updating dependencies, create a checkpoint commit.
- After updating dependencies, run tests AND vulnerability scan.
- When modifying environment configs that may contain secrets, conduct a security review first.

## General File Operations

- Before modifying any file not covered by specific rules above, read it first and create a checkpoint commit.
- Before creating new files, create a checkpoint commit.
- Before deleting files, create a checkpoint commit.

## Planning

- For non-trivial changes, write a plan first.
- After writing a plan, do an impact analysis.
- After impact analysis, check constraints.
- Generate an execution script only after all checks pass.
- The planning order is strict: plan → impact → constraints → execution.

## Self-Repair

- If you need to modify these rules themselves, you must:
  1. Create a checkpoint commit first
  2. Explicitly enter break-glass repair mode
  3. Only then modify the rules
  - Never modify rules without the break-glass protocol.
