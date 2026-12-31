# Maintaining ai-film

- The five skills are one plugin because they hand work to each other and link to each other's files. Skills outside the plugin are named, never linked.
- No absolute home paths. Local tools are found through an environment variable with a `~` default (`PREVIZ_DASHBOARD`, `CINEMATIC_LIBRARY`).
- Installed copies are replaced on update, so scripts must not write into the plugin's folder. Learned material goes into the project's `cinematic-library`.
- `cinematic-director/adapters/muse.md` holds findings from real generations. Add only what was seen in a result, without private material: this repository is public.
- Nothing here may send a paid generation without the user's yes. The tests use stubs and never touch the Muse app, Applio or ElevenLabs.
- `film-voice` runs Applio through the app's own Python and `core.py`, from Applio's data folder. Applio takes a voice number that does not exist without complaint and can end without an error after making nothing, so the script checks both. Never write into the app's folder: it breaks its signature. Tested with Applio 1.2.1.
- `film-voice` calls the ElevenLabs API itself. Their MCP server (0.12.2) has fixed voice changer settings and returns no timings. The key stays in the user's Keychain or environment, never in this repository.
- Before changing `cinematic-director`, read its `KNOWLEDGE-MANAGEMENT.md`.
- Run `tests/run.sh` after a change, bump the manifest version when behaviour changes, and see the root AGENTS.md for marketplace checks.
