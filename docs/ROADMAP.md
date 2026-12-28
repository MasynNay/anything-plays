# Anything Plays roadmap

**Development paused · December 27, 2026**

[Download stable 3.3.0](https://github.com/MasynNay/anything-plays/releases/tag/v3.3.0) · [Resume development](development/CONTINUE_HERE.md) · [Hardware testing](V3_3_FIELD_ACCEPTANCE.md)

The next milestone is a tested 3.3.1 build that can run alongside stable without changing anyone’s settings or saves. There is no release deadline.

## Where things stand

| Version | Availability | What to use it for |
| --- | --- | --- |
| **3.3.0** | [Stable installers](https://github.com/MasynNay/anything-plays/releases/tag/v3.3.0) for Windows, Linux, Apple silicon and Intel Mac | Everyday play across 18 console profiles and 11 native cores. [3.2.0](https://github.com/MasynNay/anything-plays/releases/tag/v3.2.0) remains available for rollback. |
| **3.3.1 Preview 2** | [Public source only](https://github.com/MasynNay/anything-plays/releases/tag/v3.3.1-preview.2) | [Check and compare save backups](SAVE_RECOVERY.md). Restore and undo are limited to supported GB/GBC saves on Linux. |
| **3.3.1 development** | `main` | Tracking Studio, independent second-object controls, library tools, save recovery and a local hardware checklist. Closing the checklist offers to save edits. Stored field results must match the installed build. |
| **Preview 3** | [Installer work #365](https://github.com/MasynNay/anything-plays/pull/365) and [website work #364](https://github.com/MasynNay/anything-plays/pull/364) remain open | Four [automated builds](https://github.com/MasynNay/anything-plays/actions/runs/52198490580) passed before the checklist fixes. Preview 3 has no public release at this checkpoint. |

## Start here when development resumes

**First session** — Follow the [restart guide](development/CONTINUE_HERE.md) to test #365 together with current `main`. Save and reopen one checklist and confirm that a different build starts untested. Preserve the stable downloads, original artwork and local-only operation.

| Order | Work | Done when |
| --- | --- | --- |
| 1 | Finish the isolated preview | Resolve the older installer checks and rerun cancelled Apple Silicon tests. Rebuild all four packages from one revision. Verify the build records, backup round trip, stable data isolation and all 18 console routes. |
| 2 | Test real equipment | Record camera loss and recovery, independent P1/P2 release, USB and Bluetooth reconnects, game switching and saves. Verify GameCube video, audible sound and restart, 10 minutes of OBS capture and a 30-minute session with camera and controller. Record gaps in [#247](https://github.com/MasynNay/anything-plays/issues/247). |
| 3 | Review and release the preview | Review bundled components, notices and matching sources. After approval, verify every public installer and checksum, including the Linux filename. Only then update the site and README with the verified links. |
| 4 | Evaluate a stable upgrade | Repeat [upgrade and rollback tests](V3_3_1_INSTALLED_SET_AND_UPGRADE_GATE.md) with the final stable packages. Confirm newer saves survive rollback. Resolve hardware regressions and review the final package hashes before changing the stable channel. |

## After 3.3.1

- **Save recovery** — Validate more cartridge formats against actual core memory. Extend restore to another OS only after testing safe replacement, interruption and undo.
- **Tracking and accessibility** — Compare two layouts against the same movement recipe, show why inputs were suppressed and test keyboard-only setup with larger targets.
- **Streaming and performance** — Use [GameCube timing](V3_3_GAMECUBE_PERFORMANCE.md) and [Stream Mode measurements](V3_3_STREAM_CADENCE.md) to reproduce issues from real sessions. Keep OBS encoder statistics separate from app refresh timing.

<details>
<summary>Earlier milestones, release history and research ideas</summary>

These notes preserve the planning history. Use the checkpoint above for current priorities and release status.

## Release history

| Version | Status | What shipped |
| --- | --- | --- |
| **1.5** | Released | Original camera-to-game desktop studio |
| **2.0** | Released | Four consoles, flexible control zones, themes, local ROM libraries |
| **3.0** | Released, November 9, 2026 | 18 console profiles, 11 native emulator core families, Windows/Linux/Apple Silicon/Intel Mac installers |
| **3.1.0** | **Public stable, November 11, 2026 (Mountain Time)** | OBS-friendly two-screen Stream Mode, 16 themes, configurable bezels, optional SDL gamepad mapping/tester, safer reconnect/focus handling, isolated preferences, all 18 consoles |
| **3.1.1** | **Public stable, November 12, 2026 (Mountain Time)** | Camera recovery, controller/SDL resilience, atomic game-save reliability, ROM/art shelf fault isolation, expanded four-platform tests; same 18 consoles |
| **3.2.0** | **Public stable, November 15, 2026** | Guided onboarding, camera calibration, controller/keyboard setup, portable control backups and Undo, privacy-safe diagnostics; 11 original native cores / 18 console profiles, four native installers and verified 3.1.x upgrade path |
| **3.2 maintenance** | Source merged November 15, 2026 | Camera/controller recovery, ROM handoff and GameCube GPU/A/V diagnostics in [PR #245](https://github.com/MasynNay/anything-plays/pull/245); **not yet included in the published v3.2.0 binaries** |
| **3.3.0** | **Public stable, November 21, 2026** | Stream Mode frame-lock isolation, bounded Tk cadence and input-latency diagnostics, camera/controller failure recovery, GameCube GPU preview/PCM observability; verified four-platform full-native installers / 11 core families / 18 console profiles |
| **3.3.1** | [Preview 2](https://github.com/MasynNay/anything-plays/releases/tag/v3.3.1-preview.2) · source only | Check listed backups and group identical saves. Reviewed Linux GB/GBC restore and undo. Automated upgrade and rollback tests passed on all four targets with synthetic saves. Hardware testing and redistribution review remain open. |

The current [3.3.0 public stable release](https://github.com/MasynNay/anything-plays/releases/tag/v3.3.0) ships four verified full-native desktop installers plus a source companion, SHA-256 manifest, QA report and source-access notes. Exact reviewed application source: `32c66632e30570f142aa992791ed44bdb1fad3aa`. The [full-native four-platform QA passed](https://github.com/MasynNay/anything-plays/actions/runs/44933612513) and [exact eight-asset publication succeeded](https://github.com/MasynNay/anything-plays/actions/runs/44934077937). [3.2.0 remains available](https://github.com/MasynNay/anything-plays/releases/tag/v3.2.0) as the previous stable rollback.

**Quality distinction:** the 3.2 installer upgrade, application startup and saved-memory checks passed native automated QA; this is **not** a universal certification of real webcams, USB/Bluetooth controller pairs, physical audio, commercial-game saves or GameCube GPU performance. The original MIT source and bundled native dependencies remain subject to their respective licensing and source-access notices.

## December 7, 2026 — 3.3.1 integrated camera and multiplayer development

The source-only milestones [#315](https://github.com/MasynNay/anything-plays/pull/315), [#317](https://github.com/MasynNay/anything-plays/pull/317), and [#318](https://github.com/MasynNay/anything-plays/pull/318) are merged to main. They provide optional independent secondary zones, 1–5-frame press confirmation, secondary Color 2 tolerance/area/count tuning with preview and Undo, and a privacy-safe annotated calibration sample laboratory. The existing layouts and original design remain intact. These are **not yet in 3.3.0 binaries**; independently verify their integrated main-branch CI and real devices before packaging.

The next quality-of-release increment is an optional **real-device acceptance checklist** in Check my setup. It records explicit pass/fail/not-tested/not-applicable results for actual installers, camera controls, physical controllers, saves, GameCube A/V, OBS and endurance, without copying device names, paths or imagery. See [field acceptance guide](V3_3_FIELD_ACCEPTANCE.md). Its entries are human observations, **not automated certification**; one passing host cannot sign off four targets or legal redistribution.

## Continuing: 3.3.0 — Field compatibility and maintenance

**Goal:** Support the now-released 3.3.0 with practical hardware reports and targeted fixes, without presenting synthetic tests as physical-device certification. The remaining physical-camera, controller, GameCube/OBS endurance and licensing acceptance items are tracked in [issue #247](https://github.com/MasynNay/anything-plays/issues/247).

| Workstream | Definition of done |
| --- | --- |
| Real controller acceptance | Exercise Xbox/PlayStation-style USB/Bluetooth connect, mapping, game input, unplug/reconnect, focus loss and safe release on actual machines. Mark untested hardware explicitly instead of counting simulated events as devices. |
| Camera and control reliability | Confirm first-use camera permissions, target loss/reacquisition, primary and secondary object behavior, STOP safety and no stuck buttons. Keep footage local and exclude private camera recordings from reports. |
| ROM switching, saves and startup | Reproduce load → unload → load, failed ROM recovery, save persistence, shutdown and relaunch across GB/GBC/GBA/SNES/N64 and targeted GameCube sessions. No game/BIOS files in CI artifacts. |
| Windows/Linux/Mac packaging | Verify one clean installation per practical native OS, updates without overwriting 3.1.0 settings, clear unsigned/notarization warnings and installer integrity. |
| Crash and memory hygiene | Test repeated launches/switches, camera/controller disconnects and at least a 30-minute representative session; quantify resource growth and regressions. |

**3.2.0 shipped after genuine multi-OS native upgrade tests and targeted regression evidence**, not merely a version-number change. Real-device, licensed-game and host-specific diagnostics remain ongoing; collect issue reports in [Windows #26](https://github.com/MasynNay/anything-plays/issues/26) and [Linux #25](https://github.com/MasynNay/anything-plays/issues/25). A later 3.1.2 hotfix should only ship for a demonstrated issue with its own platform-specific tests. Do not confuse earlier owner 3.0/3.1 RC tests with acceptance of every new device.

## Shipped in 3.2 — Setup and control experience

**Released publicly as 3.2.0:** versioned control-profile export/import and Undo ([guide](V3_2_SETUP_CONTROLS.md)), guided camera calibration ([guide](V3_2_CAMERA_CALIBRATION.md)), controller/keyboard onboarding ([guide](V3_2_CONTROLLER_ONBOARDING.md)) and privacy-safe setup diagnostics ([guide](V3_2_SETUP_DIAGNOSTICS.md)). The Get started launchpad and the full 18-profile same-install upgrade were verified in four-platform native QA. The separate `run_v32_preview.py` launcher remains a historical isolated development channel, not the stable installer. Physical device behavior still depends on hardware and drivers.

**Goal:** A first-time user should be able to go from installation to a working camera or keyboard-controlled game without reading technical documentation.

1. **Local camera calibration wizard.** Guide camera selection, color sampling, lighting, live zone feedback and target stability in a small flow, with an expert path still available. Show measurable jitter, lost tracking and zone-trigger events; avoid false accuracy promises. [Feature issue #29](https://github.com/MasynNay/anything-plays/issues/29).
2. **Simple gamepad and keyboard setup.** A controller connection checklist, clearly grouped buttons and sticks, per-console live testing, plain-language remapping and a safe reset.
3. **Portable layout export/import.** Versioned, privacy-conscious settings files containing input mappings, color controls and theme preferences, **not** game ROMs, personal paths, camera frames, credentials or saves. Validate malformed files, show a preview and allow rollback before applying. [Feature issue #30](https://github.com/MasynNay/anything-plays/issues/30).
4. **Easier diagnostics and help.** Visible explanations for camera access, unsupported game frames, missing cores, controller disconnects and update availability; one-click copy of redacted diagnostics where appropriate.

**Success:** Successful setup with fewer steps, measured reduction in spurious tracking triggers, deterministic validation tests and clean migration between supported operating systems.

## Shipped in 3.3.0 — Performance and creator tools

**Goal and release result:** Improve Stream Mode responsiveness and recovery without changing the original visual design or emulator features. The [published 3.3.0 release](https://github.com/MasynNay/anything-plays/releases/tag/v3.3.0) passed automated source, Stream Mode endurance, and four-platform installer QA. Physical GPU, speaker, OBS, controller and camera testing remain explicitly **unverified**. This section records shipped work and its acceptance criteria, not a new feature announcement.

### Delivery order and acceptance gates

| Priority | Increment | Proof required before merging or calling it complete |
| --- | --- | --- |
| 1 | Stream Mode native-frame lock isolation | Only copy native pixels under the emulator lock; convert to PIL outside the lock. Verify the lock boundary, unchanged-frame caching, correct output and source checks on Python 3.12/3.13. |
| 2 | Stream refresh cadence | Source measures requested 15/24/30 FPS against completed Tk callback cadence, changed-image publications and bounded composition-cost P95/over-budget counts separately. A two-slot resized-source cache avoids needless scaling when one image remains unchanged; stale camera pictures are replaced with a waiting state without expiring intentional reference images. A real Tk + synthetic 180-second Stream Mode soak checks the cache, memory and refresh behavior; a separate 1,800-second source-only endurance workflow is manually triggered. See [Stream Mode cadence measurement](V3_3_STREAM_CADENCE.md). Verify actual OBS encoded frame rate and sustained real-host behavior before claiming a stream-performance gain. |
| 3 | Camera-to-game input latency | Opt-in, constant-memory software-stage P50/P95 buckets now cover start of tracking → native input handoff for held controls ([field guide](V3_3_INPUT_LATENCY.md)); still require independent camera-to-screen hardware baselines and pulse/external-mode evaluation. |
| 4 | GameCube A/V performance and stability | Local **Check my setup** now exposes bounded live and final native timing, GL readback cost, preview publication cadence versus the GameCube 20/30/60 FPS target, deadline misses and audio delivery counters; see the [real-device GameCube profile guide](V3_3_GAMECUBE_PERFORMANCE.md). Collect controlled 30-minute gameplay/real-speaker baselines and repeated switches on actual GPUs before merging. |
| 5 | Native packaging and patch candidate | Review notices and provenance, perform upgrade/revert and hardware acceptance, produce exact four-platform assets and SHA-256 manifest only after approval. Never rewrite old 3.2.0 installers. |

**Current implementation:** the [3.3 development branch](https://github.com/MasynNay/anything-plays/tree/feature/v3.3-stream-render-latency) moves Stream Mode's PIL conversion outside the native framebuffer lock and compensates capture refresh waits for render duration, with an 8 ms idle gap under overload. For dual-color camera tracking, both targets reuse a single HSV frame conversion, and the tracked control snapshots are handed to the emulator before OpenCV draws cosmetic preview contours. Tests cover independent player-one/player-two input, safe release, original camera pixels, stream lock boundaries, refresh compensation and retry backoff. A separate opt-in local timing probe now records bounded software-stage percentile buckets at the native input buffer, viewable and copyable through **Check my setup**, with no camera frame or personal paths retained ([instructions](V3_3_INPUT_LATENCY.md)). It is disabled by default and currently measures the embedded **Held while visible** input path only. The [GameCube A/V diagnostics](V3_3_GAMECUBE_PERFORMANCE.md) additionally show native run times, separate GL readback share, deadline misses, and PortAudio/PCM delivery counters in **Check my setup**, retaining only safe numeric aggregates when Dolphin closes. Stream Mode likewise shows [completed Tk refresh cadence versus successful changed-image publications](V3_3_STREAM_CADENCE.md), with its own 15/24/30 FPS target, session-scoped counters, and explicit no-samples state; that is not actual OBS recording FPS. Synthetic source CI verifies report/privacy semantics, not physical FPS, real speaker output, sensor-to-display latency, or sustained GPU throughput. The public v3.2.0 installer assets remain unchanged and available for rollback; the described 3.3.0 changes are in the separate verified public 3.3.0 installer binaries.

- **GameCube performance.** Measure native emulation work, frame-time variance, audio underruns and published preview cadence separately. Compare GameCube preview targets **20/30/60 FPS** and independent Stream Mode capture targets **15/24/30 FPS**, without claiming higher gameplay or physical display FPS. Investigate OpenGL readback stalls only when real hardware benchmarks demonstrate a benefit. [Performance issue #27](https://github.com/MasynNay/anything-plays/issues/27).
- **Lower camera-to-game latency.** Profile detection, UI frame pacing and game input propagation under one and multiple tracked objects; prevent slow preview rendering from blocking gameplay.
- **Stream Mode polish.** Improve resize/crop behavior, bezel alignment, capture consistency and per-theme readability across 16 themes. Preserve separate uncaptured stream settings and explain how external emulator windows are handled by OBS.
- **Long-session stability.** Measure memory, native worker shutdown and audio/video timing over at least 30 minutes and repeated game transitions on each feasible real host.

**Success:** Reproducible before/after measurements, no degraded input correctness, no hidden frame skipping or false FPS claims, and passing source/native CI.

## Next product milestone — Reusable control presets

The existing 3.2 portable profile import/export and all-console backup remain supported. The next feature increment adds a local named preset library accessible from Safety & Profiles:

- Save up to 12 named camera-control layouts per console, without replacing active controls.
- Apply a selected layout through the existing confirmed import transaction, with object input paused and Undo import available.
- Compare normalized current and selected button zones side by side before applying, including remapped labels and hidden disabled zones.
- Import a portable control file into the library without applying it, and export a saved preset as the existing version-1 portable profile format. Local preset names are not exported.
- Preserve ROM libraries, saves, artwork, local device settings and other consoles. Store the library beside the current preferences, with bounded versioned JSON, validation and atomic writes.
- Acceptance: four-platform storage and portable-profile regression tests, real Tk interaction tests, and subsequent clean-install/manual usability checks. The implementation is under development; it is not in the published 3.3.0 binaries.

The next source increment implements five built-in starting layouts across all 18 console profiles: large movement zones, two large action zones, simplified adventure controls, high-contrast full controls and a mirrored full grid. The browser previews active, disabled, remapped and moved camera buttons, supports saving a starter to the local library, and uses the existing confirmed apply/Undo path. Tracking colors, detection calibration, local device settings and global theme are preserved. The simplified layouts intentionally disable camera buttons not included in their description; these are uncalibrated starting points, not verified accessibility prescriptions. Physical user testing and installer verification are still required.

The preset collection exchange is implemented in development source: explicitly select up to 48 saved layouts across consoles, assign share labels, export a bounded versioned JSON collection, and review/select incoming layouts before an atomic import. Existing names are not automatically exported; generic labels are the default. Identical existing layouts are skipped, while conflicting names or capacity limits reject the entire selected batch. Imports never change active controls. No online catalog or account is involved. Source and actual Tk tests gate this increment; installed application usability remains a manual acceptance task.

## Creator workspace — reusable Stream Mode scenes

Development source adds a separate Creator scenes window in Stream Settings. Five built-in capture starters (portrait recording, landscape stream, camera spotlight, clean gameplay and low overhead) provide ordinary existing Stream Mode layouts and refresh settings. Save up to 16 named local configurations, preview synthetic panel geometry, apply all options as one update, undo the latest applied scene while the browser is open, and import/export versioned settings-only JSON. A saved scene includes layout, theme, refresh, screen share, labels, screen order and border settings; it never stores camera/game pixels, OBS credentials, devices, paths or ROMs. No changes to emulator FPS or native input, and no extra camera or OBS connection. The output window remains independently resizable.

Acceptance: strict scene validation, atomic persistence, existing compositor regressions, real Tk scene workflow and four-platform source checks. Physical OBS capture and installer testing remain outstanding.

The next creator increment adds **Game only** and **Camera only** arrangements alongside the existing dual-screen layouts, plus two matching built-in scenes. Single-source compositions occupy one full framed display. Changing source visibility immediately clears the prior OBS-facing image and hidden-source cache, and fences any in-flight conversion/composition from publishing the previous layout. Hidden camera snapshots or native game-frame copies are skipped; primary tracking, the ordinary game window and emulation continue independently. Swap and game-share settings apply only to the dual-screen layouts. This feature does not control OBS itself or guarantee that a third-party recorder has discarded already captured frames.

Acceptance: single-source geometry and pixel-isolation checks, source visibility transitions during capture, existing dual-screen pixel/cache regressions, real Tk scene preview and undo, four-platform source QA and Stream Mode endurance. Physical OBS capture remains a separate acceptance requirement.

The picture-in-picture increment adds four anchored inset arrangements (top left, top right, bottom left and bottom right). The primary source fills the main framed display, with the secondary source composited above it; swap selects the primary source. The existing main-share slider controls the inset inversely, with bounded minimum dimensions on smaller windows. Moving between inset corners preserves manually resized capture dimensions. Two new creator starters provide gameplay with camera inset and camera with gameplay inset. The existing settings-only scene format is retained; older saved scenes remain valid in the new app. The inset can cover primary content, so select a corner appropriate for the game. The overlapping panels use ordered painting rather than the disjoint-panel static chassis optimization; no measured performance gain is claimed.

Acceptance: bounded geometry across supported render sizes, both source orders, opaque missing-source placeholders, pixel equivalence with and without resize caches, hidden-source transitions, actual Tk scene preview/apply/Undo and the existing four-platform source/cadence regressions. Physical OBS capture and device usability remain outstanding.

## Multiplayer and tracking reliability

Independent secondary mappings and the opt-in cross-color overlap guard are merged into development source. Separate secondary geometry and consecutive-frame press confirmation have merged into development source. The latter offers 1–5 consecutive observations per new port/button press, releases absent held buttons immediately, and resets pending presses on routing or session changes. Default immediate behavior is preserved. These are optional local controls, not persistent object recognition. See [secondary mappings](V3_3_SECONDARY_MAPPINGS.md), [secondary geometry](V3_3_SECONDARY_GEOMETRY.md), [cross-color protection](V3_3_CROSS_COLOR_GUARD.md) and [tracking stabilization](V3_3_TRACKING_STABILIZATION.md).

Independent secondary detection extends this work with optional per-color tolerance, minimum contour area and target count, plus an explicit sample-only comparison window. Primary detection and older shared defaults are unchanged. See [secondary detection](V3_3_SECONDARY_DETECTION.md). The sample reports component counts, not verified identity or measured accuracy.

Acceptance: four-platform profile and native-input tests, real Tk editor and settings confirmation, camera/session handoff, overlap suppression, and bounded input endurance. Physical camera responsiveness, controller and actual multiplayer-game testing remain outstanding.

Follow-on roadmap: richer per-setting change summaries, measured accessibility usability improvements, further creator capture customization and multiplayer mapping. No account, server or automatic upload is required. This increment does not yet include a community catalog or sync service.

## Next release gate — 3.3.1

The [Save Recovery Center](SAVE_RECOVERY.md) can check a folder of backups against a game and group identical progress. The operation is local and read-only. Each restore still requires a separate review.

The development source now includes independent secondary zones and detector tuning, calibration sample analysis, pixel-equivalent lower-allocation tracking, and a durable, opt-in local hardware acceptance checklist. These are not in the published 3.3.0 downloads. Complete the four-target native installer, upgrade/rollback, device, GameCube A/V, OBS and rights/source gates in [#247](https://github.com/MasynNay/anything-plays/issues/247) before any new public installer. Synthetic and hosted CI evidence is not physical-device certification.

**Large library browsing:** search every discovered title by case-insensitive words and navigate bounded pages without opening ROMs or performing another directory scan. Keep the existing artwork and shelf, directory/file limits, and local-only behavior. See [library navigation](V3_3_ROM_LIBRARY_NAVIGATION.md). Acceptance: search beyond the former 300-game display cap, no stale render after rapid filter/page/system changes, real Tk smoke, full source regression and four-host tests.

**Synthetic input lab:** the control playground is merged. The scenario lab compares identical generated movement sequences across confirmation thresholds and optional overlap protection without mutating live settings. See [scenario lab](V3_3_SCENARIO_LAB.md). The observations explain routing and stabilization, not actual detection accuracy or game latency.

**Layout inspector:** a read-only geometric audit partitions the normalized frame at every enabled zone boundary, calculates actual first-hit area, explains complete/partial shadowing and per-object reachable actions, and illustrates overlaps and uncovered space. See [layout inspection](V3_3_LAYOUT_INSPECTOR.md). It intentionally does not change custom layouts or diagnose physical accessibility.

**Live tracking inspector:** open an opt-in local read-only panel for the latest processed observation and bounded aggregate counts. It distinguishes detections before the guard, outside-zone detections, candidate actions and confirmation-eligible actions by port. It does not claim actual native delivery or physical latency, and Stop/reset clears old observations. See [live inspector](V3_3_LIVE_TRACKING_INSPECTOR.md).

## ROM collection organization — sort and deterministic discovery

Development adds explicit title A-Z, title Z-A and favorites-first ordering across all discovered matches, before pagination. Search and Favorites only compose with each ordering; changing order resets to the first page and fences obsolete rendering. Discovery uses deterministic name ordering before the existing directory/game caps, without additional file reads. Sorting is session-local and never launches a game or changes favorites, saves or ROM files. Automated regression and Tk interaction checks gate integration; installed usability remains outstanding.

## Tracking Studio workspace (development)

A single Tracking Studio entry point in Primary Object opens guided calibration, live inspection, control playground, layout inspection and the scenario lab. Refresh reads current console, secondary mode, confirmation threshold and armed state without changing settings. Existing standalone entry points remain. Opening the workspace does not start hardware or arm controls.

The new profile comparison tool runs two current or named saved layouts for the same console/backend against identical fixed normalized positions: grid sweep, intermittent visibility and two-target overlap. A bounded per-observation table shows confirmed actions separately for each player and each profile, with differences-only filtering, per-port difference totals and suppression counts. Neither profile is applied, and synthetic results do not certify camera accuracy or latency. The current editor snapshot is captured on opening; saved presets are read on explicit Run.

Next research: an opt-in synthetic recipe editor with validation and replay, coverage-aware sampling for small zones, and privacy-safe export of aggregate comparison results without camera footage, ROM paths or preset names by default. Add a deliberate real-hardware acceptance checklist before recommending any layout change.

### Custom synthetic movement recipes (development)

- The Tracking Studio comparison can edit and replay a session-local custom recipe. Each line specifies normalized primary and secondary coordinates (or absent targets) plus repeat count. Reject malformed coordinates, non-finite values, oversized text and sequences exceeding 64 observations. Both profiles receive the identical immutable sequence; the comparison resets when a profile or recipe selection changes. Nothing is written to disk or sent to the native input pipeline.
- Added dedicated virtual-display CI checks for the Tracking Studio and comparison widgets; a missing display must now fail those explicit GUI checks instead of reporting a skip. Physical timing and camera accuracy still require device verification.
- Implemented: a click-to-place board in the recipe editor supports both synthetic targets, independent removal, arrow-key nudging, repeat counts and appending bounded observations to the editable text draft. The board is a normalized position guide, not a live camera or a profile-specific zone preview.
- Implemented: a local named movement recipe library (up to 24 recipes) uses versioned, bounded JSON and atomic replacement. Explicit save/load/remove actions, confirmation before replacing a saved recipe or a nonempty draft, and validation before persistence. Only generated normalized positions, repeat counts and user-provided names are stored; no camera images or ROM paths are collected. Concurrent independent application writers are not supported.
- Implemented: completed synthetic comparisons can open a detached trajectory replay with play/pause, restart, single-observation stepping, scrubbing and selectable viewing intervals. Target trails break at loss of visibility, and confirmed actions are shown independently for each layout and player. Aggregate candidate and confirmed action counts describe only the selected recipe, not physical latency or proof of zone reachability. Changing comparison selections or rerunning retires stale replay; closing cancels playback timers.
- Implemented: portable single-recipe exchange using a versioned .aprecipe.json document containing only canonical generated positions and repeat counts, with a 16 KiB read limit and strict schema validation. Imported recipes preview observation and visibility counts before replacing the draft; importing never writes to the saved library or applies controls. Export explicitly creates a new file and rejects existing destinations. Saved names, profile settings, ROM paths, device data and camera footage are excluded. Export is not a backup or an atomic replacement of a prior file; failed writes are cleaned up where possible.
- Implemented: automatic layout probes for each object color use the union of both profiles' verified interior sample positions. The existing analytic audit identifies first-hit cells; only integer synthetic-camera positions verified against the real hit rule become witnesses. Ten positions per page, five observations per position, with idle releases (at most 61 observations per page). Disabled and Shuffle zones are not intentionally targeted. Unsupported secondary ports and zones lacking an interior witness are reported separately; absence of a witness does not establish unreachable input. Both profiles receive identical positions; selection/page changes retire stale replay.
- Implemented: a read-only tracking diagnostics window for the completed comparison or all pages of a selected color probe plan. One shared plan is generated and each page runs with fresh detached confirmation gates. Reports distinguish actual sampled positions from planned positions, count candidate/confirmed actions by layout and player, and retain aggregate missing-witness and unavailable-layout counts. Explicit versioned .apreport.json export creates a new file only; it omits coordinates, profile mappings, saved names, file paths, device identifiers and camera footage. Export includes console type and observed action names/counts. Caught write failures remove a partial new file where possible; process-crash atomic publication is not guaranteed.
- Implemented: boundary stress recipes for either object color sample adjacent synthetic pixels at configured zone edge midpoints, verify first-hit changes, combine/deduplicate both layouts' candidate crossings, and hold five observations on each side before release. At most 40 crossings (eight pages, up to 56 observations per page); deterministic downsampling and skipped edge counts are disclosed. Reports distinguish settled confirmed output changes from crossing counts. This is midpoint sampling, not exhaustive edge coverage, physical jitter measurement or latency. No live inputs or layout changes.
- Implemented: Tracking Studio configuration review provides read-only evidence of shadowed and materially overlapped zones, interior witness limitations, unsupported secondary routing and optional action coverage across enabled colors per player. It compares thresholds 1–5 on identical brief and sustained generated primary movements, including candidate/confirmed counts and release violations. No universal best setting is inferred; intentional overlaps and unmapped actions can be kept. Links to the read-only layout inspector and scenario lab use the opening snapshot. No automatic or manual apply action is provided in this panel.
- Implemented (Recovery Center phase 1): selected-game cartridge SRAM inventory from the completed ROM scan, using the existing ROM-adjacent and hashed user-save locations. Private builds inspect only their isolated user-save candidate. Metadata inspection does not read save contents or create directories. Explicit offline backup creates a new bounded .apsave packet, carrying console, source-location category, build scope, selected ROM SHA-256, payload length and payload SHA-256. Reopen and verify each packet before reporting success; existing destinations are never overwritten. Refuse linked/nonregular/empty/oversized files and observed source mutations. File presence and the selected ROM digest do not prove that a legacy .sav belongs to that ROM or that its game progress is valid. Verification detects payload corruption but is not cryptographic authentication. Stop external writers before backup; independent processes are not locked. Native flash, GameCube cards, N64 and serialized states are intentionally excluded. No restore, automatic backup or deletion; failed exports clean up where possible, but process-crash publication is not atomic. Explicit file I/O is synchronous and can be slow on unavailable network/removable storage.
- Implemented (Recovery Center phase 2): explicit, nonrecursive folder catalog with metadata-only discovery of at most 512 directory entries and 100 regular, unlinked .apsave packets; partial results are labeled. Selected packet comparison verifies payload checksum, console, stable/private scope and selected ROM digest before reading any current save candidate. Identical and differing byte content, missing/unavailable/invalid sources and observed read changes are shown separately, never used to choose a restore target. One asynchronous read operation per catalog window keeps Tk responsive and discards results when a library/session change is observed at completion; closing the window abandons its result, not necessarily an in-flight filesystem read. Folder scan and comparisons are snapshots, not authenticated records, game-progress validation or locks against other processes. Stop all external writers; no restore or save mutation.
- Implemented (Recovery Center phase 3): read-only Restore readiness review in the selected-game catalog. Strict matching console, ROM digest, broad stable/private packet category, existing active-save location (user fallback takes precedence), packet origin, equal length and different bytes are required; missing, linked, invalid, mismatched and identical targets do not qualify. Immutable plan captures exact ROM, packet, destination, parent identities, candidate metadata and current private build identity. Internal transaction primitive (not exposed in the GUI) requires explicit reviewed plan and caller-supplied held offline guard, exclusively creates and verifies a rollback packet against reviewed original bytes, stages and flushes incoming bytes in the same directory, checks staged content and revalidates reviewed identities immediately before atomic replacement; no retry or fallback. Failed pre-publication operations retain existing progress and any completed rollback, and an unverified post-publication read reports uncertainty rather than overwriting again. These are observed checks, not cross-process compare-and-swap or authenticated data; private packet format does not differentiate private candidate versions. File flush/atomic rename do not guarantee power-loss directory durability, and native save size, ACL/attribute preservation and real-platform behavior remain unvalidated. External writers must be stopped. UI shows eligibility for review only; no production restore action.
- Implemented (Recovery Center phase 4) — Linux users of the stable save location can review, confirm and undo a restore for 8 and 32 KiB GB/GBC SRAM on MBC1, MBC3 without clock and MBC5 without rumble (battery plus RAM). Other formats retain read-only assessment. An application gate reserves lifecycle callbacks through nested Tk events, rejects stale reviews and prevents launches, unloads, console/backend changes, library replacement, core installs and normal app exit during the worker. Detached external processes must report exit. Review lists the ROM, packet, active save, both save digests and the new rollback path. Cancel is the default. Confirm trust and that independent writers have stopped. Rollback directory sync precedes staged publication, followed by target directory sync and readback. A sync/readback failure after replacement reports uncertainty and keeps rollback. Review undo checks both the current progress and the rollback bytes against the last verified operation. Tests cover guarded callbacks, forced process exits at three publication boundaries, real Tk, and live mGBA reload after restore and undo across 12 system, cartridge and size combinations.
- Next: validate other cartridge controllers and sizes with actual core memory checks. Test filesystem durability, ACLs and replacement behavior on macOS and Windows before extending the restore action. Continue independent camera and controller acceptance.

## Future product roadmap — proposals, not release commitments

The product should be recognizable for turning anything that moves into a game controller. Retain the original visual identity, existing supported systems and offline operation. New ideas should have a demonstrable user benefit, bounded implementation, reproducible tests and an opt-in default where appropriate.

| Priority | Proposal | Definition of success |
| --- | --- | --- |
| 3.3.1 first | Verified release candidate | Exact-source four native installers, clear upgrade/rollback, no data loss, tested real hardware and accurate notices. |
| 3.4 candidate | Live tracking inspector and replayable synthetic test lab | Explain detected components, zone hits, confirmation and suppression; compare settings on generated scenarios without storing camera footage or arming the emulator. |
| 3.4 candidate | ROM collection organization | Local favorites, recently played, title search and explicit sort/filter; retain paths only in local preferences, distinguish missing media, never auto-launch. |
| 3.4 candidate | Input playground and accessibility presets | Simulate P1/P2 motion and mappings without a camera/game, visualize active buttons, add optional larger targets and keyboard-only setup with independent usability tests. |
| 3.5 exploration | Creator performance dashboard | Optional session-scoped software frame timing, dropped-image and audio counters; export allowlisted aggregate evidence, not video or device identifiers. |
| 3.5 exploration | Safer save management | Explicit offline backup/restore with preview, integrity checks, no writes during live native sessions, and independent SRAM/GameCube memory-card tests; no automatic destructive restore. |
| 3.4 research | Guided layout repair | Build on the geometric inspector with side-by-side, explicitly accepted repair proposals and undo. Never automatically change intentional overlapping or disabled controls. |
| 3.5 research | Repeatable motion challenge packs | Curated generated position sequences for onboarding, access needs and regression comparisons; never include recorded camera footage by default. |
| 3.5 exploration | Multi-object identity experiments | Local opt-in target association and occlusion experiments; measure identity switches and false inputs on synthetic and consenting real samples, default to safe release when uncertain. |
| Later research | Shareable creator packs and richer stream compositions | Versioned settings-only bundles combining control layouts and creator scenes; no ROMs, device paths, images or credentials; validate import and undo. |
| 3.5 research | Input recipes and adaptive practice | Combine controller presets, calibration guidance and generated exercises for a particular play style; evaluate actual setup time and deliberate user acceptance. |
| 3.4 research | Tracking Studio workspace | Unify live inspection, calibration, layout auditing and synthetic scenarios behind an opt-in entry point; preserve existing controls, keep the latest state distinct from saved settings. |
| 3.5 research | Session health hints | Use bounded aggregate counts and measured software timing to suggest specific calibration or layout checks without silently altering settings or claiming detection accuracy. |
| 3.4 research | Collection health and duplicate-title view | Show missing or similarly named titles using existing discovery metadata; distinguish name similarity from byte-identical files, never delete or move games automatically. |
| 3.5 research | Local game-session journal | Opt-in successful-launch history and session duration, bounded per console with explicit clear controls; no ROM contents, telemetry or automatic launch. |
| Later research | Multi-camera workspace | Investigate independently calibrated cameras and explicit player assignment, timestamp skew and safe loss handling; require measured CPU budgets and real-device QA before promising support. |
| Later research | Additional console families or browser companion | Only after demand, compatibility, performance, legal packaging and a clear advantage over the desktop app are demonstrated. |

Do not treat this list as a promise of a specific version or release date. Prioritize the physical acceptance gate and avoid changing the original graphics just to make a release look larger.

## Release and security policy

- Keep builds, camera tracking, save handling and game ROM files **local by design**. Do not include ROMs or commercial firmware with the app.
- Preserve exact platform-native builds, SHA256 checksums, dependency notices and recipient source/rebuild rights; do not conflate LGPL obligations with physical hardware testing. See [the scoped 3.1 release decision](V3_1_SCOPED_DISTRIBUTION_DECISION.md) and [LGPL rebuild instructions](V3_1_LGPL_REBUILD_REPLACEMENT.md).
- The complete emulator installers remain free and **noncommercial** because bundled core licenses can be more restrictive than the MIT-licensed original application source.
- Keep earlier [stable 3.1.0](https://github.com/MasynNay/anything-plays/releases/tag/v3.1.0), [stable 3.0](https://github.com/MasynNay/anything-plays/releases/tag/v3.0.0) and [3.1 RC2](https://github.com/MasynNay/anything-plays/releases/tag/v3.1.0-rc2) available for rollback.
- Version 3.2.0 shipped November 15, 2026. PR #245 merged later as source-only maintenance; its fixes are not retroactively present in already published 3.2.0 installers. 3.3.0 shipped November 21; future 3.3.1 maintenance has no committed release date. Triage 3.1.1 issues through [GitHub Issues](https://github.com/MasynNay/anything-plays/issues), test changes and only publish incremental fixes when verified.

## Historical engineering log

The prior roadmap contained a detailed chronological record of 3.1 Preview, RC1, RC2, source-wheel and native-library testing, most of which preceded the successful public stable release. That complete snapshot is preserved in [the pre-3.1-stable roadmap archive](development/ROADMAP_PRE_3_1_STABLE_ARCHIVE.md). Earlier release evidence is in [3.1 acceptance](V3_1_RELEASE_ACCEPTANCE.md) and the [engineering journal](development/CONTINUE_HERE_3_0_3_1.md). Those records remain available without burying the current product roadmap.


### 3.3.1 release assembly milestones (development)

- Guided layout preview, private runtime identity, and full-native receipt preflight are merged; reviewed layout application still needs combined-source verification.
- Version-specific private shell builders now have a dedicated branch and exact-source four-target workflow. Shell QA artifacts are deliberately named differently from the full-native candidate and do not certify installed GUI or hardware. Do not publish them as 3.3.1.
- Future: immutable release assembly lineage manifest linking source SHA, shell installer, native core and notice inventory, staged full-native bytes and installed smoke receipts. Present an owner-readable acceptance dashboard with missing gates and safe upgrade/rollback results. Keep hardware observations and legal approval separate from automated checks.

- The four private 3.3.1 mGBA shell builds passed all 45 exact-head checks and were merged. Full-native assembly now has a dedicated source-pinned branch using the four published 3.3.0 baseline digests. Require successful repacking, original native notice comparison, ABI linkage and four-target byte preflight before claiming full-native package completion. Keep installed GUI, real hardware and release authorization independent.
- Proposed after release: an acceptance evidence timeline with separate build, native link, installed GUI, hardware and rights stages; local-only setup recommendations from observed input suppression, without camera recording.

- Installed private full-native acceptance: real frozen Tk startup, native core discovery for all 18 profiles, Stream Mode and control playground, independent synthetic SRAM write/cold restore, and historical settings/save canaries. This does not prove stable upgrade or physical hardware; those remain separate.
- Future Tracking Studio improvement: reproducible privacy-safe local session diagnostics, using aggregate counts and explicit export rather than camera frames or ROM paths.

- Installed QA must use the real embedded game-launch resolver, not generic core metadata; fail with console-specific, path-free diagnostics and verify all 11 core families remain inside the installed bundle.
- Future idea: add a local compatibility matrix to Check my setup, distinguishing bundled core discovery, verified native linkage, synthetic gameplay, and owner-tested real gameplay per console. No automatic game launches or personal library scan.

- Private full-native installed acceptance completed on all four targets (#337). Linux stable upgrade/extraction rollback now has a separate guarded exact-head rehearsal branch: preserve settings, console mappings and newest synthetic SRAM across old/new/old frozen startup. The [Linux package rehearsal](V3_3_1_LINUX_UPGRADE_REHEARSAL.md) also checks dpkg upgrade, downgrade and purge in an isolated root. The [Windows rehearsal](V3_3_1_WINDOWS_UPGRADE_REHEARSAL.md) covers an in-place Inno upgrade and rollback by clean reinstall. The [Mac rehearsal](V3_3_1_MAC_UPGRADE.md) checks both Mac architectures with read-only disk images and retained bundles. Physical hardware and redistribution review remain open.
- Future: a local Upgrade Safety Center with explicit before-upgrade snapshot, compatibility preview and restore choice; never silently restore an older save over newer progress. Include a path-free report of which data categories were verified.

### Collection health and reconciliation (development)

- Collection Health: a read-only window in the favorites organizer reports the current console's completed scan, normalized similar-title groups, extension totals and favorites outside the snapshot. It never compares ROM contents, rescans storage or modifies files. A game-limit warning distinguishes capped discovery from an exhaustive collection.
- Future collection reconciliation: compare two explicitly chosen scan snapshots and explain added, removed-from-view and renamed candidates without inferring deletion. Any optional byte-identical comparison must be separately requested, bounded and tested against inaccessible storage; never delete games or saves automatically.
- Future local play journal: opt-in, bounded confirmed-session history, with clear controls and no telemetry, automatic launches or raw paths in exported reports. Record actual successful sessions rather than launch attempts.

### Recently played and private session history (development)

- Implemented in the development branch: an optional session-only history, disabled on startup, tracks up to 128 distinct console/game identifiers globally. A game is recorded only after current embedded video is successfully published while its native session is running; failed starts, external developer backends, stale frames and stopped sessions do not count. The identifiers reuse local path-derived favorite hashes, not encrypted data. No filenames, timestamps or history are persisted or exported.
- Use Manage favorites to enable history or clear all recent entries. Disabling history clears it. Select Recently played in the shelf to prioritize matching recent games; all other discovered games remain alphabetically reachable. Search and Favorites only continue to apply. A fresh launch starts with no history, by design.
- Acceptance: native-session generation and stop fencing, bounded recency, stale scan isolation, full-library paging and a real Tk opt-in/clear workflow. Do not claim real device compatibility or installed release availability from source CI.

### Additional product research

- **Game resume dashboard:** explicitly choose a recent game from the current scan, distinguish battery-backed saves from save states, and surface core or save compatibility before launch. No automatic launching or save replacement.
- **Tracking replay recipes:** compare generated multi-object motion sequences against two named control layouts with a compact per-player action timeline. Keep camera footage out of exported recipes by default.
- **Privacy-first optional persistent journal:** separate opt-in after session-only validation, versioned bounded storage, explicit history deletion and export controls. Count only observed successful sessions; do not estimate active playtime from window visibility alone.

</details>
