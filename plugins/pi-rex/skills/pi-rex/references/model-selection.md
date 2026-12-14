# Model discovery and selection

Run discovery on the worker host, in the worker's cwd, login environment and trust state.

## Discover

- **Pi.** `pi --version`, `pi --list-models` (compare exact provider and model columns; search is loose). If metadata is missing, use a prompt-free [RPC](rpc.md) `get_available_models`. Read `reasoning`, `thinkingLevelMap` (`null` excludes a level), `contextWindow`, `maxTokens`, `input`. Pi may clamp effort, so verify the result. A model without reasoning gets no effort flag.
- **GPT in Pi.** `pi auth check --provider "$provider" --no-refresh --json` where supported. Require a ready subscription OAuth credential and no endpoint or credential overrides. Presence in the model list proves nothing about billing. Never print credentials.
- **Devin, Claude.** See [devin.md](devin.md) and [claude.md](claude.md).

## Choose

1. Match the task to a route in [model-routing.yaml](model-routing.yaml): planning analysis reasons about options; routine implementation gets a settled approach; non-routine implementation works out the approach; frontier routes only when complexity or risk warrants.
2. Filter by authorization, verified subscription billing, tools, permissions, context budget and allowance. Availability or billing under one provider says nothing about another.
3. Walk the route's `prefer` tags in order. `family_pattern` is a regex tested against each catalog name, family, alias or ID separately, after lowercasing and collapsing non-alphanumeric runs to a space. `capability` tags need conductor judgment. Skip tags that are unavailable. A tag never supplies the launch ID.
4. Start at `default_effort`; use the lowest supported level that fits (medium for richer tests, high for demanding validation). Record the level the provider will actually apply.
5. On `prefer_independent_family` routes, use a different family only when risk justifies the extra cost.
6. The conductor may depart from the order or default for a documented reason. If nothing is eligible, report why. Rediscover after a model rejection or catalog change.

## Record

Per attempt, keep requested and observed model/effort, route and tag, cwd, block and session IDs, timestamps, status, report path, usage and errors. Mark missing signals unavailable.
