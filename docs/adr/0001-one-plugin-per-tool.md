# One plugin per tool, not one bundled plugin

Status: accepted, 2026-11-30

## Context

The reference layout ([mattpocock/skills](https://github.com/mattpocock/skills)) ships every skill as a single plugin (`source: "./"`) with one version. This repository's tools are different. Some, like mac-contacts, run only on one platform, ship their own executable, and ask for operating-system permissions.

## Decision

Each tool is its own plugin under `plugins/<name>/`. Each has its own version and is listed separately in `.claude-plugin/marketplace.json`. Users install it as `<name>@10hith-skills`.

## Consequences

- Users opt in per tool. Installing one skill never brings in another tool's executable or permission prompts.
- A release of one plugin doesn't make users reinstall the others.
- Install IDs (`<name>@10hith-skills`) become public once people install, so renaming a plugin or the marketplace breaks existing installs.
- Each new plugin is a folder plus one marketplace entry, and `scripts/check.sh` enforces that the two agree.
