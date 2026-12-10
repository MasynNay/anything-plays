# 3.3.1 installed set acceptance and next upgrade gate

The aggregate installed set preflight requires the four verified candidate packages and one exact installed acceptance receipt per native target. Each receipt must match the corresponding package SHA256 and source commit, all narrow synthetic acceptance booleans, and the 18 route count. Hardware, stable upgrade, redistribution and release flags stay false. Receipt structure and byte consistency do not authenticate receipt provenance.

## Next: stable identity upgrade and rollback rehearsal

Only after private installed acceptance passes, implement a separate stable-identity QA builder. Do not rename private artifacts or change the public release. Use an isolated runner HOME and disposable package installation root; pin the four original public 3.3.0 binaries by their existing digest. Seed synthetic historical preferences, per-console mappings, ROM shelf entries and SRAM; snapshot exact data and original installer bytes. Test real stable 3.3.0 startup, install the candidate via its actual OS installer or documented extraction/mount path, verify stable identity and migration, write a synthetic save, and restore the pinned previous stable app. Test downgrade behavior, preserve newest compatible saves, and reject unsafe or unsupported migration; never automatically overwrite newer user data. Collect exact-source and installer-bound evidence. Distinguish simulated rollback from actual native installer rollback. Real cameras, controllers, real games and rights/publication authorization remain separate.

Future: a local per-console compatibility matrix and explicit, non-destructive pre-upgrade backup/restore rehearsal. No automatic game launch, camera recording or personal path export.
