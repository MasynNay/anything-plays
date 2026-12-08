# Control layout inspector

Open Input Behavior → Control playground → Layout inspector. The inspector uses the detached console/profile snapshot already used by the playground. Select Primary or Secondary (if enabled).

Every enabled rectangle edge partitions the normalized camera plane into non-overlapping cells. For each cell, the earliest enabled rectangle in the existing tracking order wins. The inspector calculates total covered, uncovered and overlapping area, each zone's nominal and effective first-hit area, earlier winning zones, fully/partially shadowed regions and reachable console actions for that object. Shared edges have zero continuous area; exact boundary-pixel behavior still uses the existing inclusive zone rule.

A disabled mapping does not shadow other zones. Shuffle can win only where the live routing rules allow it. Independent secondary geometry and mappings are respected; unavailable P2 ports report no reachable actions, even if the geometric regions are valid. Missing actions per object may be deliberate; this is not a grading system or a requirement to map every button.

No camera, image, game, network, live state mutation or persistent setting access. Reopen the playground after editing controls. The inspector does not simulate press timing, overlap suppression between colors, or verify pixel-scale reachability, accessibility or hardware. No automatic repair.

Regression tests exercise exact overlap and union area, stacked blockers, disabled routes, all 18 default layouts, independent secondary geometry, first-hit parity with the existing zone lookup, repeatability and actual Tk interactions.
