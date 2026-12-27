# 3.3.1 installed set acceptance and next upgrade gate

The aggregate installed set preflight requires the four verified candidate packages and one exact installed acceptance receipt per native target. Each receipt must match the corresponding package SHA256 and source commit, all narrow synthetic acceptance booleans, and the 18 route count. Hardware, stable upgrade, redistribution and release flags stay false. Receipt structure and byte consistency do not authenticate receipt provenance.

## Stable identity upgrade and rollback rehearsal

Only after private installed acceptance passes, implement a separate stable-identity QA builder. Do not rename private artifacts or change the public release. Use an isolated runner HOME and disposable package installation root; pin the four original public 3.3.0 binaries by their existing digest. Seed synthetic historical preferences, per-console mappings, ROM shelf entries and SRAM; snapshot exact data and original installer bytes. Test real stable 3.3.0 startup, install the candidate via its actual OS installer or documented extraction/mount path, verify stable identity and migration, write a synthetic save, and restore the pinned previous stable app. Test downgrade behavior, preserve newest compatible saves, and reject unsafe or unsupported migration; never automatically overwrite newer user data. Collect exact-source and installer-bound evidence. Distinguish simulated rollback from actual native installer rollback. Real cameras, controllers, real games and rights/publication authorization remain separate.

Future: a local per-console compatibility matrix and explicit, non-destructive pre-upgrade backup/restore rehearsal. No automatic game launch, camera recording or personal path export.

## Installed native save continuity

The installer continuity workflow runs the Linux dpkg, Windows Inno and two Mac disk image rehearsals against one source revision. It checks out the public 3.3.0 tag commit separately, after building the candidate. The only retained artifacts are JSON reports.

Each target runs an original, temporary Game Boy and Game Boy Color diagnostic in the mGBA library from the actual installed package. The tests cover 8 KiB beside the game and 32 KiB in the user folder with an older adjacent copy. Each diagnostic increments a byte in cartridge RAM. All bytes must match the expected bank contents on cold load, after execution and after persistence. Each step uses a fresh process.

1. Start with the pinned 3.3.0 install and its source save reader.
2. Upgrade, read the initial checkpoint with the candidate reader, advance it and verify a backup packet.
3. Restore 3.3.0, load the candidate checkpoint using the previous reader and advance it again.
4. Restart the previous core and verify the rollback session's write survived.

The jobs also compare the installed digests of all 11 native core libraries at every step. The aggregate job checks the OS reports, native linkage and save evidence against the same source, platform and candidate digest. For an independent consistency check, extract each job's reports into a directory named migration- followed by the target, then run `python -m tools.v331_migration_set migration FULL_SOURCE_SHA`. The combined report does not authenticate the origin of downloaded files.

The frozen GUI launches are separate. These sessions run version-matched Python save code with installed native libraries, without driving gameplay through the frozen UI. The existing frozen rollback gameplay flags therefore stay false. No real saves, commercial games, physical devices or media capture are involved. Public installer packaging, physical acceptance and third-party source and rights review remain separate steps.

## Source availability and notice comparison

The same workflow downloads the public [emulator sources](https://github.com/MasynNay/anything-plays/releases/tag/v3.0.0-sources) and [controller runtime source companion](https://github.com/MasynNay/anything-plays/releases/tag/v3.3.0). It checks both ZIP lengths and digests, the 11 pinned emulator source archives and the seven pygame, SDL and mpg123 source archives. Each installed target also checks the build environment inventory, hashes the referenced Python notices and inventories pygame and SDL native files. Compare the changes in the aggregate report with each target's notice-review.json. A changed binary may reflect packaging or signing differences and requires review.

These checks establish availability and file identity. They cannot establish complete source correspondence, license compliance or approval for a new binary release. The Python distribution inventory includes build tools and does not enumerate every native dependency.
