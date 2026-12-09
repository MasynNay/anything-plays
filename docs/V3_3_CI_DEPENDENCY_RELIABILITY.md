# 3.3.1 CI dependency download reliability

On December 8, 2026, both source checks for the detached layout repair preview timed out in the 20-minute Linux dependency step before running Python tests. Logs showed slow EC2 Ubuntu archive mirrors with repeated ignored packages. Separate canceled macOS jobs were also observed; these are not application assertion failures and are not successful acceptance results.

The source-check workflow now uses the existing official signed Noble source manifest in a temporary private apt list directory for both update and installation. It is restricted to root on a disposable GitHub Actions Linux host and accepts only the fixed source/native dependency sets. No repository trust bypass, package substitutions, weakened tests, arbitrary arguments, or changes to host apt configuration. A clean apt update is mandatory. The same 20-minute step deadline remains.

Verification requires the actual source and native jobs to pass; a test of manifest syntax alone is not proof of network availability. macOS runner availability and physical-device acceptance remain separate.
