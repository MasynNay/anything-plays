# Independent secondary detection

Development feature; requires the independent-geometry and tracking-stabilization development branch. Not in the public 3.3.0 installers.

Under **Secondary object**, choose **Tune secondary detection…**. By default Color 2 inherits the current primary color tolerance, minimum contour area, and one-or-sixteen target limit. Enable independent detection to customize:

- Color tolerance: 1–90, using the existing HSV detector's sensitivity scale.
- Minimum contour area: 5–50,000 square pixels; rejects smaller connected components.
- Maximum detected objects: 1–16. This overrides the shared multiple-object switch for Color 2 only.

Copy primary initializes the editor from current primary settings. Analyze sample compares primary detections, secondary detections using shared settings, and secondary detections using proposed settings on the same current camera or reference image. If cross-color overlap protection is enabled, the report also shows the proposed result after that guard. This is a single local sample, not a live accuracy score. It neither sends inputs nor writes files or changes the current profile. Counts cannot establish object identity. Very large or malformed sample images are rejected.

Apply tuning uses the existing confirmed profile transaction, stops object controls, and enables Undo import. Turn off independent detection and apply to restore dynamic inheritance. Existing primary tuning and secondary geometry/mapping are unaffected. Secondary detection does not activate Color 2 or change the selected player port.

Settings are stored per console in an optional strictly validated secondary_detection object. Portable profiles, named presets, preset collections and backups preserve the setting; legacy profiles inherit the primary configuration. Older builds may reject exported documents containing the new field. The primary and secondary detector reuse one HSV conversion during gameplay; optional sample comparison performs additional analysis only on request. Confirmation history is invalidated when effective detection settings or target colors change.

Validation covers actual OpenCV color masks, small-component rejection, independent target limits, unchanged input frame, disabled-secondary handling, per-console round trips, native dispatch, stabilization interaction and Tk editor apply/Undo. Physical lighting, target separation and game responsiveness require owner testing.
