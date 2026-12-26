# Windows 3.3.1 upgrade and rollback

This is a private installer test on an ephemeral, GitHub-hosted x64 Windows runner. It uses the existing 3.3 installer family and the stable settings directory. Keep the candidate off personal machines. The workflow retains two JSON reports and discards the installer.

The rehearsal uses its own staged build with the repository’s pinned Python packages, original icon, OpenCV backend check, notices and bundle verifier. The existing Windows batch builder keeps its original release restrictions. The dedicated test does not certify the historical camera-only OpenCV builds.

## What the test exercises

1. Build the frozen app from the pull request revision. Stop before packaging the one-core staging directory.
2. Check the published 3.3.0 setup digest before execution. Refuse a preexisting registration or installation folder. Install for the current account in a new temporary directory and start the app with synthetic settings, two console mappings and a disposable save.
3. Reuse the verified native cores and notices from that installation. Compile a private 3.3.1 setup with the same Inno AppId. Run it over the existing installation, check the registered version, path and uninstaller, and compare installed files to staging.
4. Probe the 11 native libraries and resolve all 18 console profiles in the frozen app. Read the original synthetic SRAM, save new bytes and load them into fresh memory.
5. Simulate later progress by writing a third distinct value. Remove the candidate using the verified uninstaller. Check the registry, files and newer save. Reinstall the pinned 3.3.0 setup, compare the application to the initial installation, start it again and check the newer progress. Remove the test installation and check progress once more.

The final check compares the report with both setup digests, the checkout revision and native link results. This protects against inconsistent reports. It cannot prove the origin of a report on its own.

## Limits

Rollback here means uninstalling and reinstalling. Installing an older setup directly over a newer one is untested. The previous app must preserve the synthetic save, but the test does not load it into an older emulator. Physical devices, real games, personal profiles and redistribution approval remain separate checks.
