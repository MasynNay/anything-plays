# Searchable ROM library (development source)

The shelf previously displayed only the first 300 discovered games, even though the bounded scanner could discover up to 2,000. The new **Find game** field and **Page** buttons provide access to all games in the completed scan. The regular Previous/Next buttons and drag gesture still scroll the original cartridge artwork within a page.

- Enter words from a title (case-insensitive; hyphens and underscores are treated as spaces). Every word must match. Clear restores all discovered titles.
- Each page holds at most 48 cartridges; image creation remains batched. Searches use the cached result list, not the filesystem. A newly selected console/folder clears the old search and invalidates pending scan/render callbacks.
- Filtering does not open or modify ROMs, fetch art remotely, or store search history. Existing scanning and cover-art safety limits remain. If the scan reaches its 2,000-game limit, select a more specific folder to find additional titles.
- The page and filter controls do not unload or launch games. The same cartridge selection gesture is used for playback.

Validation covers Unicode title matching, page bounds, the full discovery cap, stale callbacks and actual Tk search/page interactions. Physical removable and network media performance remains subject to the device and filesystem. Public 3.3.0 installers are unchanged.
