# Status

Version: see `package.json`. Installed on Cosmin's PC since 17 Nov 2026, next to Windows 11.

## His PC
- Gigabyte B450M DS3H (F12 boot menu), Ryzen 5 2600, 16 GB, GTX 1070 (NVIDIA 550), Secure Boot on.
- Win11 SSD (GPT): EFI 200 MB (shared), C: 198 GB, MWX 7 24.4 GiB btrfs, WinRE. HDD 1 TB.
- AOC G2590FX 1080p 144 Hz on DP: seconds of black after every mode change; its "DP" label is its own.
- Boot menu: Windows first, 10 s; restart from MWX 7 → MWX 7; Start → Restart to Windows.
- Clock: hardware clock in local time (Windows), network time on, time zone automatic.

## Backlog
- Confirm on his PC: splash right after the menu, no black gap at sign-in, no window leftovers.
- Firmware check failed once (4 Dec); next time read fwupd's message under the button.
- Boot menu arrow keys lag (signed GRUB blits the whole screen through the GTX 1070's firmware). Fix only with a lower
  GRUB resolution, which costs a monitor re-sync. Undecided.
- Get Apps: Flathub SSL error (17 Nov); likely the wrong clock, now fixed. Recheck.
- Settings → Updates: graphics driver card (current driver, reinstall, switch).
- Setup: estimated time before it starts, live time left.
- USB stick: label "MWX 7" and icon in Windows; silence "file boot not found".
- Title bars stay translucent with blur off (VMware).

## Ops
- New ISO: bump `version` in `package.json`. Stick: Rufus DD; on "Write error", diskpart `clean` first.
