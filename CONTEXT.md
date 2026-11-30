# 10hith-skills

A personal collection of agent tools, published as one marketplace. Users install only the tools they want.

## Language

**Marketplace**:
This repository as a catalog of installable plugins. There is exactly one.
_Avoid_: registry, collection, store

**Plugin**:
One installable tool that users opt into independently and that is versioned on its own. It is installed by `<plugin>@<marketplace>`.
_Avoid_: package, extension, bundle

**Skill**:
The agent-facing instructions inside a plugin that tell an agent when and how to use the tool.
_Avoid_: prompt, command

**Host**:
An agent application that installs plugins from the marketplace and loads their skills.
_Avoid_: harness, client, agent
