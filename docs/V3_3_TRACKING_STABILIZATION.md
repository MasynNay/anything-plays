# Tracking stabilization — consecutive-frame press confirmation

Development source feature; not part of the public 3.3.0 installers.

Choose **Tracking stabilization…** under Input Behavior. Select 1–5 consecutive camera observations. One is the original immediate-response behavior. Two or more requires each newly detected button on each player port to remain present for that many consecutive observations before it is dispatched. Brief single-frame detections are ignored, and a held button releases as soon as it is absent. Re-entry requires confirmation again. Classic timed pulses already issued can finish normally; the setting gates new pulses rather than extending their duration.

The setting applies to both colors and supports shared or independent geometry and mappings. It works with the optional cross-color overlap guard: ambiguous suppressed detections release held inputs and restart confirmation on recovery. Mapping changes, console and native-session transitions, Stop, and shuffle reset the confirmation state. The gate retains bounded button counters, not camera images or object identity. Manual keyboard and controller input remain independent.

A larger confirmation value adds activation latency, depending on actual camera processing cadence. Start with two if you experience brief false activations, and return to one if responsive movement is more important. This does not smooth camera motion, identify particular objects, or guarantee elimination of false detections. The setting is per console; confirmation and Undo use the existing profile transaction, and older files without the optional field remain immediate.

Validation includes synthetic multi-port input, held and pulse modes, release, re-entry, native generation changes, mapping edits, and overlap suppression. Physical camera responsiveness and multiplayer usability still need testing.
