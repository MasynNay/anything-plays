# Live tracking inspector

Open Input Behavior → Live tracking inspector. The inspector begins collecting only while this local window is open. It does not open a camera, arm controls, or apply configuration.

The latest processed observation shows detections before cross-color overlap protection, suppressed detections, detections outside enabled zones, and candidate versus confirmation-eligible actions for each player. Preview-only operation reports candidates but no eligible actions. Unsupported second ports, Shuffle detection and classic pulse mode are identified. Eligibility is a routing-stage decision, not actual native delivery, pulse cooldown, measured game latency or measured detection accuracy.

The collector retains a single scalar/allowlisted-button observation and five bounded counters. No images, coordinates, device/ROM paths, timestamps, history, persistence or upload. The window refreshes at four times per second; no extra detector pass or image conversion is introduced. The optional probe is absent when the window is closed. Stop/reset invalidates prior observations and counters; the next processed preview may begin a new observation. Native generation, source-frame, capture, emulator, console and arming checks prevent old frames from describing a new session.

Tests exercise validation, capped counters, actual existing held input routing, confirmation, overlap, preview-only, reentrant disarm, diagnostic failure isolation and actual Tk. Hardware, OBS, end-to-end latency and installed release gates remain separate.
