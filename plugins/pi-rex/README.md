# Pi Rex Subagents

A conductor skill for launching Pi coding agents in Rex panes, choosing configured models per worker, enabling codemode, monitoring jobs and gathering reports. Supports JSON events, persistent RPC workers, steering, follow-ups, compaction and session forking. The optional RPC pane adapter requires Python 3.

Requires Pi and Rex on the worker host, with working provider configuration. Install using the [marketplace instructions](../../README.md#install).

Devin subagents: if Pi has the local `devin-cli` provider extension and the Devin CLI is logged in, the skill can run Devin models at a chosen effort (`--model devin-cli/<family> --thinking <level>`). See [Devin recipes](skills/pi-rex/references/devin.md).

Example request: "Use pi-rex to run two independent repository reviews in Rex with different configured models, then combine their findings."

No credentials, background daemon, or global settings changes are required.
