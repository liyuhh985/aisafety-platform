# Project Agent Entry

Read the personal workflow root from `PERSONAL_WORKFLOW_ROOT`.

If it is not set, stop and ask the user; do not guess a local path.

Before coding or learning, read `%PERSONAL_WORKFLOW_ROOT%\CORE.md` and choose exactly one mode.

- Learning tasks follow `%PERSONAL_WORKFLOW_ROOT%\modes\learning.md`; Java/AI interview study also reads `%PERSONAL_WORKFLOW_ROOT%\modes\interview-learning.md`.
- Coding tasks follow `%PERSONAL_WORKFLOW_ROOT%\modes\coding.md`, form a task contract first, and use one short branch from `origin/main`.
- Verification uses a read-only reviewer when available and records evidence paths.

Never commit API keys, local user paths, private interview records, or generated runtime artifacts.
