# Control playground — development preview

Open **Input Behavior → Control playground**. The dialog takes an isolated snapshot of the selected console's visible primary mappings, saved secondary geometry/mappings and routing settings. It does not open a camera, call the emulator, inject keyboard events, edit settings, store images or write to disk.

- Select the primary or secondary object and click/drag on the board. Keyboard arrows move a selected object when the board has focus.
- Compare candidate P1/P2 buttons with confirmed buttons. Each click/movement advances one synthetic observation; **Step observation** repeats the current positions. **Clear target** removes it and immediately demonstrates held-button release. **Reset** clears only the simulation.
- The optional overlap guard uses the existing contour-overlap helper with two fixed-size synthetic shapes. It illustrates the heuristic, not real target identity or actual detector accuracy.
- Independent zones and mappings, shared P1 routing, unsupported P2 ports, disabled zones, and stabilization are reflected in the snapshot. The Shuffle region is indicated but never rearranges the live or simulated layout. Pulse timing, cooldown, multi-object detections within the same color, native core performance, and webcam detection are not modeled.
- Close and reopen to capture a newly edited control layout. Existing app themes, artwork, ROMs and settings are not replaced.

Acceptance: deterministic simulation over all eighteen console profiles, read-only app isolation and real Tk interactions. Physical camera and multiplayer compatibility remain separate tasks. This is not in the public 3.3.0 installer.
