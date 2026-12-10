# 3.3.1 installed private acceptance

The exact-source full-native workflow now launches the actual repacked installer on each native runner, in a newly seeded disposable HOME. The new explicit frozen smoke flag verifies immutable private identity, disarmed input, discovery of all 18 native console routes, actual synthetic control playground startup, Stream Mode composition, and private SRAM write/cold restore using a non-runnable synthetic fixture. Stable and earlier-QA settings and ROM-adjacent SRAM must survive unchanged. The verifier binds the receipt to exact installer bytes and source SHA; no unverified physical, legal or stable-upgrade flag may become true. Linux extracts DEB, Windows uses existing Inno unpack/install helper, macOS mounts and copies to a disposable writable app directory. No physical hardware, retail ROM, native game execution, or stable migration is certified. Fresh CI evidence is required before merging; parent #336 must be verified first.

Future: privacy-safe diagnostics export and an owner-readable release acceptance timeline.

## Installed routing regression

The first four installed runs reached the native route assertion and failed. The original smoke used the generic find_core metadata lookup for every console, which is not the actual embedded Nintendo 64 route (ParaLLEl-N64). The revised test uses a detached Emulator and its real find_system_core method, checks every resolved path is a regular non-symlink file in the installed core directory, requires all 18 profiles and 11 distinct core files, and reports missing profile keys without local paths. It does not change gameplay routing or skip a console. New synthetic tests exercise special routing, missing/external routes and collapsed inventory. Full frozen rerun is required.
