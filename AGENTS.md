# AGENTS.md

The instructions for working in this repository are in `CLAUDE.md`. Read that file. It is the only copy, and this file does not repeat it, so the two cannot drift apart.

Agent tooling that is shared between Claude Code and Codex:

- `.claude/agents/*.md` are the agent definitions. `.codex/agents/*.toml` render the same two agents in the format Codex reads, so change the Markdown file first and keep the TOML in step.
- Every skill has one canonical copy. The project skills live in `.claude/skills/` and `.agents/skills/` links to them for Codex. The skills installed from outside the repository (pinned in `skills-lock.json`) live in `.agents/skills/` and `.claude/skills/` links to them.
- `.codex/config.toml` is local, holds credentials, and is ignored. Never commit it.
