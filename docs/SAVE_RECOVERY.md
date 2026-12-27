# Restore a Game Boy or Game Boy Color save

The restore action currently supports Linux with the stable save location, an existing 8 or 32 KiB save, and a matching MBC1, MBC3 (without a clock) or MBC5 (without rumble) RAM and battery cartridge. Backup and comparison cover additional cartridge formats. Native flash, memory cards and save states have separate formats.

1. Unload the game. Close other emulators and pause tools that sync or change saves.
2. In the ROM favorites organizer, select the game and open Save Recovery Center. Choose **Browse backups…**, then **Choose folder…**. Select a trusted `.apsave` packet.
3. Choose **Compare selected…** to inspect the console, ROM and current save. **Restore readiness…** checks file compatibility, platform, cartridge header and permissions. Choose **Review and restore…** to review the specific files.
4. Check the game, backup, save to replace and new rollback location. The app uses the active save location. A save in the user folder takes precedence over a file beside the game. The backup must have the same origin as the active save. A matching ROM hash and checksum cannot establish the source or in-game validity of a backup.
5. Confirm both statements and choose **Replace save**. Canceling before this step leaves files untouched. Wait for verification before reopening the game.

## Check backups without installing the app

Open the [browser checker](https://anythingplays.masynnay.com/backups.html) and choose **Try sample files** or select up to 100 `.apsave` files. Each new selection replaces the list. A check reads at most 128 MiB of packets. Optionally select the original game (up to 64 MiB) to compare its exact bytes against the recorded fingerprint. No file is sent to a server. **Clear all** cancels pending results and releases the selection.

**Checksum OK** verifies the save bytes against the stored digest. **Game matches** also checks the game fingerprint. Identical sets require the same console, build scope, game fingerprint and save bytes. This does not establish a trusted origin, compatibility with your current save or which copy to keep. Use the desktop app for comparison with live progress and restore review.

## Check a folder before choosing a backup

In **Browse backups…**, choose a folder and select **Check listed backups**. This reads the selected ROM and the listed packets in the background. It does not read active saves, delete duplicates or restore anything. Closing the catalog cancels the remaining checks after the current read.

- **Match** means the packet passed verification and matches the selected console, build scope and ROM bytes. Packets with the same numbered set have identical save bytes. A set number is only a label for this check. It does not rank progress or indicate which file is newest.
- **Other console**, **Other build** and **Other ROM** identify mismatched packets. **Failed verification** covers unreadable packets, invalid metadata and checksum errors. For **Changed · rescan**, choose the folder again.
- The catalog lists up to 100 packets from 512 directory entries. Each check reads up to 128 MiB of packet data. For **Limit · unchecked**, use **Compare selected…** to inspect the packet on its own.

The results describe the last check. Compare a selected packet to the current save separately. Restore readiness and confirmation repeat verification and never use a batch label as permission to write.

## Undo or recover

After a verified restore, select **Review undo…** in the same catalog window. Check the rollback and destination, then confirm again. If either the restored progress or the rollback bytes have changed, the shortcut stops so you can compare files first.

If you closed the window, open the same folder again and select the named `rollback-….apsave` packet from the completion dialog. Review it as a new restore. Each replacement retains a separate rollback packet. A folder scan lists up to 100 packets within the first 512 entries. If the list is partial, copy the exact rollback packet to an empty folder and open it there.

If the app reports an uncertain result, keep the emulator stopped. Verify the rollback packet and compare it and the incoming backup with the current save. A failure before replacement can leave a verified rollback copy. An interrupted operation can also leave an incomplete packet or staging file. Never use an unverified file as a recovery source. Keep a separate backup on reliable storage.

The app also reserves the save directory during replacement. Another restore using the same locking protocol must wait and retry. This cannot block independent emulators or sync tools, prevent a forced quit, guarantee power-loss behavior on every filesystem or determine whether a legacy save originally belonged to the selected game. An unsupported storage configuration or a changed file can block restoration. Never remove file permissions or metadata just to bypass a check.
