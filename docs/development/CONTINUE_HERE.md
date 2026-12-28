# Resume Anything Plays development

**Checkpoint · December 27, 2026** · [Product roadmap](../ROADMAP.md) · [Stable downloads](https://github.com/MasynNay/anything-plays/releases/tag/v3.3.0)

Start from `main`. It contains the checklist fixes described below. The last merge before this checkpoint was [#362](https://github.com/MasynNay/anything-plays/pull/362) at `28fc3697d072566013996324e65a1ee295596ce1`. Leave the released 3.3.0 installers and update channel in place.

## First session back

1. Check [Releases](https://github.com/MasynNay/anything-plays/releases) and [open pull requests](https://github.com/MasynNay/anything-plays/pulls) for changes since the checkpoint. Preview 2 was the last public 3.3.1 release and shipped source only.
2. In a clean clone, use Python 3.12 or 3.13 with Tk and an activated virtual environment. Run the commands below. The Linux display test should actually run the window tests. A missing display can make them skip.
3. Review [#365](https://github.com/MasynNay/anything-plays/pull/365) against current main. Integrate the updated checklist code into a working copy before testing the preview. Keep [#364](https://github.com/MasynNay/anything-plays/pull/364) separate until the final download URLs work. [#363](https://github.com/MasynNay/anything-plays/pull/363) is superseded.

```bash
git status --short --branch
git log -1 --oneline
python -m pip install -r requirements.txt
python tools/check_repository_hygiene.py
python -m unittest discover -s tests -p 'test_v331_field*.py' -v
python -m unittest discover -s tests -p 'test_v331_hardware_acceptance.py' -v
python -m unittest discover -s tests -v
```

On Linux with Xvfb and xauth installed, run the Tk checks in a virtual display.

```bash
xvfb-run -a python -m unittest discover -s tests -p 'test_v331_field*.py' -v
xvfb-run -a python -m unittest discover -s tests -p 'test_v331_hardware_acceptance.py' -v
PYTHONPATH=. xvfb-run -a python tests/smoke_gui.py
```

**First milestone** — Open **Check my setup → Record real-device checks** in the integrated preview. Change one check, cancel closing, save on close and reopen. Verify that another build attempt starts untested. Confirm that the preview leaves stable profiles, core storage, adjacent saves and native system data untouched. Record the commit and build attempt. A healthy result here is enough for one session.

## Evidence to carry forward

| Work | Verified at the checkpoint | What still needs a fresh check |
| --- | --- | --- |
| [Upgrade and rollback](https://github.com/MasynNay/anything-plays/actions/runs/52055128287) · #361 | Four native hosts exercised installed mGBA with synthetic GB/GBC saves, including newer progress after rollback. | Repeat on the final revision. The [test design](../V3_3_1_INSTALLED_SET_AND_UPGRADE_GATE.md) separates frozen GUI startup from native save tests. |
| [Private field builds](https://github.com/MasynNay/anything-plays/actions/runs/52159761242) · #362 | Four isolated packages at `b3b4768` with installed checks and a build marker. | Older packages predate this checkpoint. Use new builds for the updated checklist. |
| [Preview 3 installer checks](https://github.com/MasynNay/anything-plays/actions/runs/52198490580) · #365 | Windows x64, Linux x64 and both Macs passed at `e3b877fc8948ff103fa56730c1463ce3d629cf93`. The [source run](https://github.com/MasynNay/anything-plays/actions/runs/52198494853) also passed. | Rebuild all four from the integrated revision. The workflow kept artifacts for seven days. The run log and source remain useful after expiry. |
| [Website layout](https://github.com/MasynNay/anything-plays/actions/runs/52199148851) · #364 | Seven viewport widths checked at `79736a2`. | Verify real download responses, hashes, the [test guide](../releases/PREVIEW_331.md) and the final README and roadmap before deploying. |

## Resolve these before publishing

- The two older installer workflows [3.1.0](https://github.com/MasynNay/anything-plays/actions/runs/52198494990) and [3.1.1](https://github.com/MasynNay/anything-plays/actions/runs/52198494725) failed while looking for camera-only OpenCV artifacts. Reproduce the pinned dependency or explicitly review the older workflows' applicability. The Preview 3 builder uses the pinned 3.1.0 installer runtime and compares all 11 core hashes with 3.3.0.
- The Apple Silicon jobs for [atomic saves](https://github.com/MasynNay/anything-plays/actions/runs/52198494925) and [storage isolation](https://github.com/MasynNay/anything-plays/actions/runs/52198494706) were cancelled. Get completed results on the combined code.
- On #365, `.github/workflows/preview331.yml` runs only on selected file changes on `publish/preview331`. A merge of checklist changes alone can leave the earlier run as the latest result. Ensure the workflow covers the updated source, then match the four `preview.json` receipts to the actual commit and installer bytes.
- The Linux builder outputs `anything-plays-331-preview_3.3.1~preview3_amd64.deb`. The proposed site expects `anything-plays-331-preview_3.3.1-preview.3_amd64.deb`. Reconcile the asset name, checksums and links before publishing. The local browser tests check layout and URL patterns only.
- Complete the [real-device checklist](../V3_3_FIELD_ACCEPTANCE.md) and record remaining issues under [#247](https://github.com/MasynNay/anything-plays/issues/247). Verify notices, source correspondence and redistribution terms for the actual bundle. A stable release also needs its own upgrade identity, rollback results and approval. Never relabel a side-by-side build as a stable upgrade.

The [3.0 and early 3.1 engineering journal](CONTINUE_HERE_3_0_3_1.md) preserves earlier decisions and test history. Its release instructions are historical.
