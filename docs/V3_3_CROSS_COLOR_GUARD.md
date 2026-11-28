# Cross-color overlap guard

Development source feature; not in the public 3.3.0 installers.

Under Secondary object, choose **Cross-color overlap guard…**. Enable the guard if similar colors sometimes activate both tracked targets unintentionally. Applying the setting uses the confirmed profile transaction, pauses camera controls and supports Undo import. The setting is per console, off by default, and preserved in portable presets when enabled.

When two detected components have strongly overlapping bounding boxes, nearby centers and mutual center containment, both detections are suppressed for that observation. Other independent detections retain their original order. Held input releases when its last valid detection disappears; classic mode does not enqueue new ambiguous pulses, but previously issued timed pulses can finish normally. Keyboard and gamepad input are unchanged.

This is a conservative geometric heuristic, not persistent identity recognition or a guarantee against all false positives. Real overlapping objects may be suppressed; other ambiguous shapes may not meet the threshold. Choose distinct target colors, tune detection settings and test in the camera preview before playing. The guard does not retain frame history or export camera data.

Validation covers synthetic contours, actual OpenCV color masks, legacy defaults, portable profile validation, held and pulse dispatch, and recovery when targets separate. Physical camera and lighting tests remain outstanding.
