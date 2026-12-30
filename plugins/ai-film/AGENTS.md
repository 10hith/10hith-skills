# Maintaining ai-film

- The four skills are one plugin because they hand work to each other and link to each other's files. Skills outside the plugin are named, never linked.
- No absolute home paths. Local tools are found through an environment variable with a `~` default (`PREVIZ_DASHBOARD`, `CINEMATIC_LIBRARY`).
- Installed copies are replaced on update, so scripts must not write into the plugin's folder. Learned material goes into the project's `cinematic-library`.
- `cinematic-director/adapters/muse.md` holds findings from real generations. Add only what was seen in a result, without private material: this repository is public.
- Nothing here may send a paid generation without the user's yes. The tests use a stub and never touch the Muse app.
- Before changing `cinematic-director`, read its `KNOWLEDGE-MANAGEMENT.md`.
- Run `tests/run.sh` after a change, bump the manifest version when behaviour changes, and see the root AGENTS.md for marketplace checks.
