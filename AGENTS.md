# Maintaining 10hith-skills

This repository is one **marketplace** of independently installed **plugins**. `CONTEXT.md` defines the terms. `docs/adr/` records why the layout is the way it is.

## Layout

| Path | Owns |
| --- | --- |
| `.claude-plugin/marketplace.json` | The marketplace listing, which Claude Code and Codex read. Each entry is `{name, source: "./plugins/<name>", description, category}`. It has no versions. |
| `plugins/<name>/plugin.json` | The plugin's only manifest, in Agent Plugins 1.0.0 format. Claude Code, Codex, Devin and Kiro all read it. The schema is closed, so use only `$schema`, `name`, `version`, `description`, `author`, `homepage`, `repository`, `license`, `keywords` and `extensions`. Skills load from `skills/` automatically. |
| `plugins/<name>/skills/<skill>/SKILL.md` | The plugin's skills. The frontmatter `name` matches the folder name. |
| `plugins/<name>/README.md` | Usage and setup for users. Install steps link to the root `README.md` rather than repeating them. |
| `plugins/<name>/AGENTS.md` | Maintainer notes for that plugin. |
| `plugins/<name>/tests/check-package.sh` | Optional. The plugin's own static checks. It must not read marketplace files. |
| `plugins/<name>/tests/run.sh` | Optional. The plugin's test suite. |
| `plugins/<name>/install.sh` | Optional. A standalone installer, only for plugins that ship a command-line tool. |
| `scripts/check.sh` | Marketplace-level checks. It runs each plugin's `check-package.sh`, and `--full` also runs each `run.sh`. |
| `README.md` | The front door: the plugin table and the single canonical install block per agent. |

## Rules

- **No symlinks inside `plugins/`.** Codex drops them when it copies a plugin into its cache. Symlinks at the repo root, like `CLAUDE.md`, are fine.
- **No host-specific plugin manifests.** Don't add `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json` or `.devin-plugin/plugin.json` inside a plugin. Each host would read that file in place of `plugin.json`, so the two would drift. See ADR 0002.
- **Version per plugin, bumped by hand.** Bump `version` in a plugin's `plugin.json` whenever its shipped behaviour changes, and anywhere else the plugin repeats it (its own `check-package.sh` should enforce that). Codex picks up a release by its version. Claude Code 2.1.352 also offers an update for a new commit with the same version, so don't rely on an unchanged version to hold a change back.
- **Install wording lives in the root `README.md` only.**
- **Never commit real personal data.** Fixtures are synthetic.

## Adding a plugin

1. Create `plugins/<name>/plugin.json` with `$schema`, `name` (matching the folder), `version`, `description`, `author`, `repository` and `license`. Copy an existing one.
2. Add `plugins/<name>/skills/<name>/SKILL.md` with `name` and `description` frontmatter.
3. Add a `README.md`, plus `tests/check-package.sh` if the plugin ships code.
4. Add an entry to `.claude-plugin/marketplace.json`.
5. Add a row to the plugin table in the root `README.md`.
6. Run `scripts/check.sh --full`.

## Checks

```sh
scripts/check.sh          # static checks, including claude plugin validate . --strict
scripts/check.sh --full   # also every plugin's test suite
```

There is no CI. Run `scripts/check.sh --full` before every push.

## Release checklist

Host installs use throwaway config, so they never touch your real setup. Run these after pushing a version bump:

```sh
CLAUDE_CONFIG_DIR=$(mktemp -d) sh -c 'claude plugin marketplace add 10hith/10hith-skills &&
  claude plugin install <plugin>@10hith-skills && claude plugin details <plugin>@10hith-skills'
CODEX_HOME=$(mktemp -d) sh -c 'codex plugin marketplace add 10hith/10hith-skills &&
  codex plugin add <plugin>@10hith-skills &&
  codex debug prompt-input "<a request the skill should match>" | grep -o "<plugin>:<skill>"'
```

Devin and Kiro need a signed-in account, so check them by hand:

- **Devin:** `devin plugins install 10hith/10hith-skills#plugins/<plugin>`, then `devin plugins info <plugin>` lists the skill.
- **Kiro:** import the plugin folder URL from the Powers panel and confirm the skill loads.
