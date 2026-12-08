# Local ROM favorites

The shelf's Favorites only filter works with title search and 48-cartridge pagination. Use Manage favorites to find a discovered title and explicitly add/remove it. Starred titles retain the existing artwork and launch gestures. The organizer does not launch games.

Favorite keys are deterministic SHA-256 hashes of the lexical absolute ROM path and console. The bounded local file (rom_favorites.json beside application preferences) stores only console labels, hash keys and format metadata. Hashes are not encryption. No raw paths, filenames, game bytes, timestamps, camera data or uploads are stored. Moving a file changes its identity. Favorites outside the current scan are retained; Clear console removes them only after explicit confirmation and never touches ROMs.

The file is validated and atomically replaced on edits. Invalid or unreadable data does not suppress normal library browsing or get overwritten automatically. A stale organizer cannot edit a newer scan. Simultaneous separate app instances editing the same local file may overwrite each other's noncritical favorite changes; no multi-process sync is promised. No automatic recently-played history.

Tests cover storage validation, link rejection, write failure, per-console identities, filtering, stale contexts and actual Tk. Physical disk behavior is outside synthetic CI. Existing public installers are unchanged.
