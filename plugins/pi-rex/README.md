# Pi Rex Subagents

A conductor skill for launching Pi coding agents in Rex panes, choosing configured models per worker, enabling codemode, monitoring jobs and gathering reports. Supports JSON events, persistent RPC workers, steering, follow-ups, compaction and session forking. The optional RPC pane adapter requires Python 3.

Requires Pi and Rex on the worker host, with working provider configuration. Install using the [marketplace instructions](../../README.md#install).

Example request: "Use pi-rex to run two independent repository reviews in Rex with different configured models, then combine their findings."

No credentials, background daemon, or global settings changes are required.
