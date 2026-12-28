# Trying Anything Plays 3.3.1 Preview 3

This guide describes the side-by-side test build in [pull request #365](https://github.com/MasynNay/anything-plays/pull/365). For everyday play, use [3.3.0 stable](https://github.com/MasynNay/anything-plays/releases/tag/v3.3.0). Preview 2 contains source code only.

## Before opening a test build

Use a reviewed package for your operating system. Compare its SHA-256 with the checksum supplied for that exact file. Stop if the checksum is missing or differs. Close stable, back up your saves and profiles, and make a disposable copy of a game you own. Keep your original library separate.

| Computer | How to recognize the separate installation |
| --- | --- |
| Windows x64 | The installer creates **Anything Plays 331 Preview** under your local Programs folder. Use the Preview 3 shortcut. |
| Debian or Ubuntu x64 | The package and launcher are named `anything-plays-331-preview`. Keep the stable `anything-plays-31` package installed. |
| Mac with Apple silicon or Intel | Choose the DMG for your processor and keep `AnythingPlays331Preview.app` alongside your existing app. Cancel if asked to replace stable. |

Check the window title for **3.3.1 · Preview 3**. A fresh profile and an empty save history are expected. The preview keeps its own settings, system files, downloaded cores and saves. Leave the preview directories separate from stable data.

## A short first test

1. Load the disposable game copy, make an in-game save and stop. Quit and reopen Preview 3. Confirm the new progress loads.
2. In the favorites organizer, open **Save Recovery Center**. Back up the test save and check the packet with **Check listed backups**. The preview cannot restore into your stable game. See [save format limits](../SAVE_RECOVERY.md).
3. Open **Check my setup → Record real-device checks**. Record only what you personally observed. Choose **Save progress locally** before leaving. Use **Export report…** to create a new local JSON file if you want to share results. Review it first.
4. Close the preview and reopen stable. Confirm your existing settings and original progress are still available. If anything changed unexpectedly, stop testing and keep both copies.

For longer tests, follow the [hardware checklist](../V3_3_FIELD_ACCEPTANCE.md). To leave the preview, close it and use stable again. If removing the preview, select only its separate package or application and preserve any test saves you want to keep.
