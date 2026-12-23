# Restore a Game Boy or Game Boy Color save

The restore action currently supports Linux with the stable save location, an existing 8 or 32 KiB save, and a matching MBC1, MBC3 (without a clock) or MBC5 (without rumble) RAM and battery cartridge. Backup and comparison cover additional cartridge formats. Native flash, memory cards and save states have separate formats.

1. Unload the game. Close other emulators and pause tools that sync or change saves.
2. In the ROM favorites organizer, select the game and open Save Recovery Center. Choose **Browse backups…**, then **Choose folder…**. Select a trusted `.apsave` packet.
3. Choose **Compare selected…** to inspect the console, ROM and current save. **Restore readiness…** checks file compatibility, platform, cartridge header and permissions. Choose **Review and restore…** to review the specific files.
4. Check the game, backup, save to replace and new rollback location. The app uses the active save location. A save in the user folder takes precedence over a file beside the game. The backup must have the same origin as the active save. A matching ROM hash and checksum cannot establish the source or in-game validity of a backup.
5. Confirm both statements and choose **Replace save**. Canceling before this step leaves files untouched. Wait for verification before reopening the game.

## Undo or recover

After a verified restore, select **Review undo…** in the same catalog window. Check the rollback and destination, then confirm again. If either the restored progress or the rollback bytes have changed, the shortcut stops so you can compare files first.

If you closed the window, open the same folder again and select the named `rollback-….apsave` packet from the completion dialog. Review it as a new restore. Each replacement retains a separate rollback packet. A folder scan lists up to 100 packets within the first 512 entries. If the list is partial, copy the exact rollback packet to an empty folder and open it there.

If the app reports an uncertain result, keep the emulator stopped. Verify the rollback packet and compare it and the incoming backup with the current save. A failure before replacement can leave a verified rollback copy. An interrupted operation can also leave an incomplete packet or staging file. Never use an unverified file as a recovery source. Keep a separate backup on reliable storage.

The app also reserves the save directory during replacement. Another restore using the same locking protocol must wait and retry. This cannot block independent emulators or sync tools, prevent a forced quit, guarantee power-loss behavior on every filesystem or determine whether a legacy save originally belonged to the selected game. An unsupported storage configuration or a changed file can block restoration. Never remove file permissions or metadata just to bypass a check.
