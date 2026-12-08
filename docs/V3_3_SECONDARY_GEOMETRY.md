# Independent secondary camera geometry

Development source feature; not yet included in the public 3.3.0 installers.

Under **Secondary object**, choose **Draw secondary zones…**. Enable independent secondary geometry, select a camera zone, and drag a rectangle on the normalized schematic. The dashed blue outlines represent the primary layout; magenta outlines represent Color 2. Copy primary starts with the current primary layout, and Reset grid restores the standard console geometry in the secondary editor only. Apply geometry uses the existing confirmed profile transaction, pauses object input, and supports Undo import.

Both colors may activate different actions at the same camera coordinates. Use **Independent secondary mappings…** to customize the action, including disabling individual zones. The existing player selector routes the secondary target to Player 1 or, for supported embedded multiplayer systems, Player 2. Separate geometry does not automatically enable a second object or second player. Independent secondary geometry has no Shuffle zone; primary Shuffle still works and does not move the independent layout.

The camera preview displays secondary regions with magenta outlines and color-2 action labels. Named preset previews include both geometries when secondary tracking is enabled. Older profiles without the optional zones2 field retain shared geometry. Portable files, named presets, collection exchange and all-console backups preserve validated secondary geometry; older applications may reject the new optional field. Applying built-in accessibility layouts restores shared geometry.

Each secondary map includes exactly the console's button zones, with finite normalized rectangles and no paths or camera frames. Overlapping regions follow the existing first-enabled-zone hit-test order. The editor uses a schematic rather than a live camera image. Physical camera and two-player game acceptance remain outstanding.
