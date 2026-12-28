# Real-device acceptance checklist (3.3.1 development source)

Open **Check my setup → Record real-device checks**. The window offers twelve explicit manual observations covering real native installers, webcam permissions and recovery, safe input release, two-object tracking, wired/Bluetooth gamepads, ROM switching and saves, GameCube video/audio and restart, OBS capture, endurance and third-party notices.

1. Select only the OS family you personally tested.
2. Perform each test with an actual device, game you legally own, or real OBS session as appropriate. Mark **Pass — I observed this**, **Fail — needs work**, **Not applicable on this host**, or leave **Not tested**.
3. Choose **Copy safe hardware report** if you want a structured JSON report. Review it before manually sharing in an issue. Nothing is uploaded automatically.

## Save and resume

Choose **Save progress locally** to keep your selections beside your preferences. The report contains the platform, fixed check IDs, outcomes and counts. Field builds also include the version, target, source revision, workflow run and attempt. No footage, ROM titles, device IDs, paths or logs are collected.

- **Close** and the checklist window’s close control offer to save changed selections. **Yes** saves and closes, **No** discards edits, and **Cancel** keeps the window open. If saving fails, your edits stay on screen. Save explicitly before quitting the whole application.
- **Load saved progress** rereads the local file. **Reset all** changes only the form. **Delete saved progress** removes the file after confirmation and leaves the displayed selections alone. Copying or exporting a report does not save your working checklist.
- An ordinary source session can still read its original checklist. A field build accepts only progress with its own complete build marker. An older file without a marker or a renamed file from another build cannot populate a new field report. Loading an incompatible file leaves it untouched.

**Important:** these are user-observed claims, not tests automatically performed by the app. Even twelve passes on one host do not certify all four supported native targets or establish correct rights to distribute third-party components. Real-host video, audible GameCube output, tracked release of inputs, actual OBS recordings, persistent saves, long-session stability, and independent notice/source review must be verified separately. The feature is not part of the published 3.3.0 installer and has not been physically tested by this development change.

## Isolated 3.3.1 field installers

Select the package for your computer. Check its SHA-256 against the supplied receipt before installing. Keep the default **candidate** application location separate from your stable install. Never replace your primary app, point the candidate at your only copy of a library, or run both versions against the same files. Start with a disposable copy. Previous 3.3.1 QA installations may share the candidate settings folder.

Open **Check my setup → Record real-device checks**. The isolated full build shows its platform and short source revision. It keeps checklist progress separate for each target, source revision, workflow run and attempt. **Export report…** writes a new JSON file with those build identifiers and your selections. Existing reports are never replaced. The export contains no device identifiers or media. Review it before sharing. A missing marker on an internal shell build leaves the generic checklist available, with no build attribution.

For field delivery, only the same-repository field branch sends sealed package parts to Actions. The public recipient certificate is supplied on its own line in the PR description as Field-Certificate followed by a colon, a space and base64 DER. Keep the private key off GitHub. On the receiving host, reassemble parts in numeric order and decrypt. Check every installer against its candidate receipt and run the existing four-target installed-set verifier on the decrypted set before delivering files for testing. Public reports do not authorize distribution. The package checksum belongs to its receipt and is not embedded in the app.
