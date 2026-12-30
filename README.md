# 10hith-skills

Agent plugins by [10hith](https://github.com/10hith). Each plugin is installed on its own, so you only pick up the tools you want.

## Plugins

| Plugin | What it does | Platform |
| --- | --- | --- |
| [ai-film](plugins/ai-film/README.md) | Plan, generate, review and edit short films made with AI video models. | macOS |
| [herdr-cli](plugins/herdr-cli/README.md) | Inspect Herdr panes and coordinate parallel subagents in separate panes. | Herdr |
| [mac-contacts](plugins/mac-contacts/README.md) | Read-only lookup of people, phone numbers, emails and groups in macOS Contacts. | macOS |
| [pi-rex](plugins/pi-rex/README.md) | Choose subscription models and coordinate parallel workers in Rex panes. | Rex + Pi, Devin or Claude Code |

## Install

Replace `<plugin>` with a name from the table above.

### Claude Code

```sh
claude plugin marketplace add 10hith/10hith-skills
claude plugin install <plugin>@10hith-skills
```

Inside a session, use `/plugin marketplace add 10hith/10hith-skills` and `/plugin install <plugin>@10hith-skills`.

### Codex

```sh
codex plugin marketplace add 10hith/10hith-skills
codex plugin add <plugin>@10hith-skills
```

### Devin

```sh
devin plugins install 10hith/10hith-skills#plugins/<plugin>
```

### Kiro

In the Powers panel, choose **Add Custom Power**, then **Import power from a repository URL**, and enter the plugin's folder URL, `https://github.com/10hith/10hith-skills/tree/main/plugins/<plugin>`.

### Updates

Claude Code and Codex install a new release when the plugin's version changes. In Devin, run `devin plugins update <plugin>`.

| Agent | Tested |
| --- | --- |
| Claude Code 2.1.326 | Yes |
| Codex 0.172.0 | Yes |
| Devin | Not yet. Follows Devin's documented plugin layout. |
| Kiro | Not yet. Follows Kiro's documented power layout. |

Some plugins also have a standalone installer for use without an agent. See each plugin's README.

## License

[MIT](LICENSE)
