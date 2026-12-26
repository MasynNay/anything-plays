# macOS 3.3.1 upgrade rehearsal

The private workflow runs on native Intel and Apple Silicon hosts. It builds from the pull request revision with the stable settings namespace and uses the pinned 3.3.0 disk image for that architecture. All installation paths are inside a disposable runner directory. Only the JSON reports are retained.

1. Mount 3.3.0 read-only. Verify its code signature, executable architecture, bundle identity and version. Copy the app, preserve its framework links and start the frozen desktop with synthetic settings, mappings and cartridge memory.
2. Stage the original 11 native families and notices in the new app. Apply an ad hoc signature, build the candidate disk image and mount it read-only. Compare every file digest and link with staging. Verify native linkage before replacing the disposable installation.
3. Move the previous bundle aside and move the new one into its place. If the second rename fails, put the first bundle back. This two-step swap is not atomic across process termination.
4. Start the installed candidate. Check 18 console routes, settings, mappings and an SRAM read, write and cold restore. Write a third progress value after exit.
5. Check the retained bundle against the original image and swap it back. Verify the newer save before and after reopening the previous app. Check both disk image digests again.

These tests do not open personal games, use a physical camera or controller, test an older emulator reading new progress, reproduce Finder quarantine behavior, provide Developer ID signing or notarization, or grant redistribution approval.
