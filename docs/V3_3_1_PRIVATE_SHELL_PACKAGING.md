# 3.3.1 private shell packaging (stage 3)

The four native builders can now select AP_V331_CANDIDATE=1 with AP_V30_MINIMAL_CORE_BUILD=1. This creates a new independent DEB package and launcher, Inno AppId/install directory, and macOS bundle ID/name, all embedding the already-merged private runtime identity. The shell-specific installer filenames intentionally cannot pass the full-native candidate evidence contract. Shell QA is mGBA only, not the 18-console build.

The owner-branch-only exact-head workflow validates the flag selection, invokes genuine platform builders, verifies package identity and shell bytes, and retains workflow artifacts for seven days. There are no release or tag writes. No frozen GUI or physical hardware test is claimed by the shell receipt. Windows installation-directory checks and full package-installed testing remain outstanding.

Next: stage the exact reviewed full native core and notice set into independent shell apps, verify 11-core provenance and linkage, generate full-native receipts only after that, then test installed GUI, upgrade/rollback and physical hardware. Future proposal: a release assembly manifest with immutable artifact lineage from shell through full-native and accepted build.
