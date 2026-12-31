# 10hith-skills

Agent plugins by [10hith](https://github.com/10hith). Each plugin is installed on its own, so you only pick up the tools you want.

## Plugins

| Plugin | What it does | Platform |
| --- | --- | --- |
| [ai-film](plugins/ai-film/README.md) | Plan, voice, generate, review and edit short films made with AI video models. | macOS |
| [herdr-cli](plugins/herdr-cli/README.md) | Inspect Herdr panes and coordinate parallel subagents in separate panes. | Herdr |
| [mac-contacts](plugins/mac-contacts/README.md) | Read-only lookup of people, phone numbers, emails and groups in macOS Contacts. | macOS |
| [pi-rex](plugins/pi-rex/README.md) | Choose subscription models and coordinate parallel workers in Rex panes. | Rex + Pi, Devin or Claude Code |

## Install

Replace `<plugin>` with a name from the table above.

### If you are an agent

Run these in your shell when the user asks for one of these plugins, or when a project's instructions name one that you don't have. Ask the user first if they haven't asked for the install.

1. Pick the section for the app you are running in, and run its two commands in order. Both are safe to repeat: if the marketplace or plugin is already there, they say so and exit with 0.
2. In Claude Code, choose the scope. Without `--scope` the plugin is installed for the user, in every project. With `--scope project`, run from the project's root, it is enabled in that project's `.claude/settings.json`. Codex installs for the user only.
3. Check the result with the list command. The plugin should be shown as enabled.
4. Tell the user to start a new session. In a Claude Code session that is already open, they can run `/reload-plugins` instead.
5. Read the plugin's own README for other tools it needs. Don't install those without asking.

A committed `.claude/settings.json` that names a plugin turns it on but doesn't download it. On a new clone, run the Claude Code commands once with `--scope project`.

### Claude Code

```sh
claude plugin marketplace add 10hith/10hith-skills
claude plugin install <plugin>@10hith-skills                   # for you, in every project
claude plugin install <plugin>@10hith-skills --scope project   # or for the current project only
claude plugin list                                             # check
```

Inside a session, use `/plugin marketplace add 10hith/10hith-skills` and `/plugin install <plugin>@10hith-skills`.

### Codex

```sh
codex plugin marketplace add 10hith/10hith-skills
codex plugin add <plugin>@10hith-skills
codex plugin list                          # check
```

### Devin

```sh
devin plugins install 10hith/10hith-skills#plugins/<plugin>
```

### Kiro

In the Powers panel, choose **Add Custom Power**, then **Import power from a repository URL**, and enter the plugin's folder URL, `https://github.com/10hith/10hith-skills/tree/main/plugins/<plugin>`.

### Updates

Refresh the marketplace, then update the plugin. Start a new session afterwards.

```sh
# Claude Code. Add --scope project to the second command if it was installed that way
claude plugin marketplace update 10hith-skills
claude plugin update <plugin>@10hith-skills

# Codex
codex plugin marketplace upgrade 10hith-skills
codex plugin add <plugin>@10hith-skills

# Devin
devin plugins update <plugin>
```

### Remove

```sh
claude plugin uninstall <plugin>@10hith-skills    # add --scope project if it was installed that way
codex plugin remove <plugin>@10hith-skills
```

| Agent | Tested |
| --- | --- |
| Claude Code 2.1.352 | Yes |
| Codex 0.180.0 | Yes |
| Devin | Not yet. Follows Devin's documented plugin layout. |
| Kiro | Not yet. Follows Kiro's documented power layout. |

Some plugins also have a standalone installer for use without an agent. See each plugin's README.

## License

[MIT](LICENSE)
