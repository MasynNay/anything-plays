# Real-device acceptance checklist (3.3.1 development source)

Open **Check my setup → Record real-device checks**. The window offers twelve explicit manual observations covering real native installers, webcam permissions and recovery, safe input release, two-object tracking, wired/Bluetooth gamepads, ROM switching and saves, GameCube video/audio and restart, OBS capture, endurance and third-party notices.

1. Select only the OS family you personally tested.
2. Perform each test with an actual device, game you legally own, or real OBS session as appropriate. Mark **Pass — I observed this**, **Fail — needs work**, **Not applicable on this host**, or leave **Not tested**.
3. Choose **Copy safe hardware report** if you want a structured JSON report. Review it before manually sharing in an issue. Nothing is uploaded automatically.

The report contains only a fixed OS label, check IDs and explicit outcomes with counters. It does not contain ROM titles, filesystem paths, camera pixels, device names, error logs, usernames or serial numbers. No state is saved; closing the window discards your selections, so copy the report first if needed.

**Important:** these are user-observed claims, not tests automatically performed by the app. Even twelve passes on one host do not certify all four supported native targets or establish correct rights to distribute third-party components. Real-host video, audible GameCube output, tracked release of inputs, actual OBS recordings, persistent saves, long-session stability, and independent notice/source review must be verified separately. The feature is not part of the published 3.3.0 installer and has not been physically tested by this development change.
