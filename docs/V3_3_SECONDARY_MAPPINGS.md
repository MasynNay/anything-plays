# Independent secondary object mappings

Development feature; not included in the public 3.3.0 installers.

Enable **Secondary object**, then open **Independent secondary mappings…**. By default Color 2 uses the same mapping as Color 1. Enable independent mappings to select a different action (or None) for each zone. Copy primary initializes the editor from the current primary mappings. Both colors use the same camera-zone geometry; the existing player selector still routes Color 2 to Player 1 or Player 2.

Apply with confirmation. Object controls pause, and the main window's Undo import can restore the previous configuration. For cooperative play, route both colors to Player 1; for a supported embedded multiplayer game, choose Player 2. A secondary-only zone is visible when the secondary object is enabled. Zone labels distinguish the two color mappings when their actions differ. Disabled buttons do not activate for their respective color.

Mappings are per console. Named presets, portable profile files and collection exchanges preserve the optional mapping2 field; older files without this field retain shared mappings. Older application builds do not understand the new optional field in portable documents. Built-in starting layouts and Reset controls return to shared mappings. This is not independent zone geometry, automatic game multiplayer support, or a third/fourth controller port.

Acceptance requires synthetic held/pulse routing, independent target loss, unsupported port gating, portable profile validation, real desktop usability and actual camera/game testing. Physical multiplayer behavior is not certified by source checks.
