# The Agent Plugins plugin.json is each plugin's only manifest

Status: accepted, 2026-11-30

## Context

The supported hosts are Claude Code, Codex, Devin and Kiro. Each has its own manifest location (`.claude-plugin/`, `.codex-plugin/`, `.devin-plugin/`, `POWER.md`), and the [Agent Plugins](https://agent-plugins.org/specification) standard defines a root `plugin.json`. mac-contacts originally carried both a root `plugin.json` and `.claude-plugin/plugin.json`, plus two marketplace files (`.claude-plugin/marketplace.json` and Codex's `.agents/plugins/marketplace.json`). So its version had to match in three places.

## Decision

- Each plugin has exactly one manifest: `plugins/<name>/plugin.json` in Agent Plugins 1.0.0 format, with no host-specific manifest beside it.
- The repository has exactly one marketplace file, `.claude-plugin/marketplace.json`.

## Evidence (2026-11-30)

- **Claude Code 2.1.326**, tested with only the root `plugin.json`: `plugin validate`, `marketplace add` and `install` worked, and the skill loaded.
- **Codex 0.172.0**, tested with only the root `plugin.json` and no `.agents/plugins/marketplace.json`: `marketplace add`, `plugin add` and `debug prompt-input` worked. The skill loaded as `mac-contacts:mac-contacts`, and the cached `bin/` ran.
- **Devin**, from its documentation, not tested (it needs a login): it reads `.devin-plugin/plugin.json`, then `.claude-plugin/plugin.json`, then the root `plugin.json`. It installs from `owner/repo#path` and uses no marketplace file.
- **Kiro**, from its documentation, not tested (not installed): each power needs `plugin.json` or `POWER.md` at its root, and one repository can hold several powers. It uses no marketplace file.

## Consequences

- A host-specific manifest added later would take precedence over `plugin.json` on that host and drift from it. `scripts/check.sh` rejects `.claude-plugin/plugin.json` inside a plugin.
- The Agent Plugins schema is closed, so Claude-only manifest fields such as `skills`, `commands` and `mcpServers` aren't available. Skills load from `skills/` by default.
- Codex reads `.claude-plugin/marketplace.json` as a fallback for its own `.agents/plugins/marketplace.json`. If Codex drops that fallback, add `.agents/plugins/marketplace.json` back and have `scripts/check.sh` keep the two in sync.
