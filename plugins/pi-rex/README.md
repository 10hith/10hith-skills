# Pi Rex Subagents

A conductor skill that discovers subscription models, selects model and reasoning effort for each assignment, and runs workers in Rex panes. Pi workers support Code Mode, JSON events, RPC, steering, follow-ups, compaction and session forking. The RPC pane adapter requires Python 3.

Requires Rex and a configured harness for the selected subscription on the worker host. GPT uses Pi, Claude uses native Claude Code, and Devin uses its native CLI for workspace edits or the optional Pi bridge for compatible read-only work. Install using the [marketplace instructions](../../README.md#install).

Reorder the `prefer` lists in [model-routing.yaml](skills/pi-rex/references/model-routing.yaml) to rank model families by assignment. You can also keep a copy and give its path to the conductor. The default is SWE 2.1 at medium for file exploration and clearly specified edits. Planning and less straightforward implementation prefer Sonnet, then GPT Sol. The conductor resolves tags against the live catalog and honors the provider and billing choice for the request.

Example request — “Use pi-rex with my Devin subscription to run file exploration and an independent review in Rex, then combine the verified findings.”

Uses the subscriptions already configured on the worker host. The skill keeps global defaults and authentication intact.
