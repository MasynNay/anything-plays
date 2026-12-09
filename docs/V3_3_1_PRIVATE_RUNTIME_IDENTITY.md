# 3.3.1 private runtime identity (stage 2)

The private runtime now recognizes the reserved version 3.3.1-qa, channel v331_candidate, and settings namespace anything-plays-331-candidate. The identity writer accepts AP_V331_CANDIDATE=1 exclusively in its existing isolated mGBA source-build stage, never as a release authorization. Old identities are unchanged.

Preferences and profiles start clean; private SRAM, native GameCube/NeoPop saves, resume state, managed core overlays and ordinary native system directories use distinct storage scopes. Automatic emulator update checks are paused; manual updates retain existing behavior. Linux Dolphin Sys uses the private save root's sibling cache. On Windows/macOS Dolphin still uses its packaged Sys, so a separately installed private bundle and validation of native writes remain mandatory. Existing symlink checks are best-effort, not an adversarial filesystem sandbox. No commercial ROMs or user files are included in tests.

This is source/runtime isolation groundwork only. Packaging scripts, private installer identities, full native core provenance, installed smoke, and upgrades/rollback still need work. No public stable-upgrade identity was added, deliberately: testing stable migration requires disposable homes and a dedicated gate, not a live user's configuration.

Future idea: an isolated test workspace with synthetic save fixtures and a local side-by-side migration report, so creators can review changes before installing a stable update.
