# Linux upgrade and rollback checks for 3.3.1

The Linux workflow builds a private package from the exact pull request commit. The package uses the stable application and settings names. Never install this QA package over a personal installation. Only the JSON reports go into the workflow artifact.

## What runs

The runner verifies the published 3.3.0 DEB checksum, builds a 3.3.1 shell, and copies all 11 original native core families and associated notices into the candidate. It first extracts and starts the old, new and old versions in turn. This keeps the original extraction check independent of the package manager.

The second pass uses real dpkg with a disposable installation root, package database and log. It runs without elevation and imports only the runner's installed dependency records. Dependency errors stop the check. Packages containing maintainer scripts or triggers are rejected.

1. Install 3.3.0 and launch the frozen app with disposable settings, two console mappings and synthetic save data.
2. Upgrade in place to 3.3.1~upgradeqa1. Check the configured version, desktop files, permissions and installed payload against the clean staging tree. Start the frozen app, resolve all 18 console profiles and verify an SRAM read, write and cold restore.
3. Write different synthetic progress after the app closes. Downgrade to 3.3.0 in the same database. Check progress before and after the old frozen app starts.
4. Purge the package. Verify that the program files and package registration are gone while the newer save, settings and mappings survive.

A separate process matches the report to the checkout and the three DEB digests. It rejects missing checks, wrong version order, duplicate keys, unexpected fields and claims beyond the scope of the test. It verifies consistency and does not authenticate who ran the test.

## Limits

The runner starts the frozen executable directly. It checks the desktop shortcut and wrapper without launching the host's /opt path. It does not test a system-wide installation, desktop cache triggers, an old emulator reading the newer save, physical devices, personal data migration or redistribution rights. Windows Inno and macOS bundle rollback need their own evidence.
