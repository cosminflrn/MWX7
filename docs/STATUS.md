# MWX 7 — project status

Current: v1.23.3 (update channel and ISO).
17 Nov 2026: installed on Cosmin's real work PC next to Windows 11 (GTX 1070, 144 Hz monitor) — works; NVIDIA driver in use.

## Backlog (next, in priority order)
- Confirm on the real PC after v1.23 (boot video): splash visible right after the boot menu; no black gap between the
  logon screen and the desktop; no window leftovers. The first start after the update still re-syncs the monitor once
  (the logon screen measures 144 Hz); from the second start the kernel sets it (mwx7_video in mwx7.env).
- Real PC, 4 Dec: "Check for firmware updates" failed while online; the screen showed only "Updating lvfs". fwupd 2.0's
  client downloads the metadata itself and the real reason was hidden; v1.23.1 shows it. Next failure: read that line.
- Real PC clock (4 Dec): 2 h ahead in MWX 7. Windows keeps the hardware clock in local time; MWX 7 read it as UTC and had
  no network time (systemd-timesyncd is a separate package in Debian 13). v1.23.2: /etc/adjtime LOCAL next to Windows
  (setup and once by postinst, Windows untouched) and timesyncd. He wanted Windows-style "adjust for DST": automatic by
  the time zone, the page says when the next change is.
- Boot menu arrow keys lag on the real PC: Debian's signed GRUB (Secure Boot) redraws a key press into a full-screen
  copy through the card's firmware (efi_gop swap_buffers blits all 1920x1080), slow on the GTX 1070's GOP. Only a lower
  GRUB resolution would help, at the cost of a mode change (monitor re-sync) before the menu. Decision pending.
- Get Apps: "SSL peer certificate or SSH remote key was not OK" from Flathub on the real PC (17 Nov). Check the clock
  (dual boot: Windows keeps local time in the RTC, Linux UTC) and whether the office network inspects TLS with a company
  CA. Fix the dual-boot clock either way (local RTC when Windows is present, or sync on every boot).
- Settings → Updates: "Graphics driver" card: shows the current driver (NVIDIA 550.x / built-in nouveau), "Reinstall
  driver" (reinstall + rebuild the module for the running kernel, offline from the recovery copy when possible, then
  restart), "Switch to built-in / NVIDIA driver", and "The NVIDIA driver didn't start — Reinstall?" when
  mwx7-gpu-fallback had to load nouveau.
- Confirm on the real PC after v1.21.4: hardware cursor smooth, true 144 Hz with the NVIDIA driver, no cursor flicker.
- Setup speed: install as fast as possible; show an estimated time BEFORE it starts (measure the stick's read speed and
  the disk's write speed on the disk page) and a live "about N minutes left". Ideas: recovery copy in the background
  after the first start; copy the squashfs once; no step without visible progress.
- USB stick looks nice in Windows: give the ISO's FAT boot partition the label "MWX 7" + autorun.inf with our own .ico.
  (The ISO 9660 part always shows RAW in Windows — document "click Cancel if Windows offers to format it".)
- USB boot prints a harmless "file boot not found" GRUB message — silence it.
- Title bars stay translucent when blur is off (VMware/software rendering): blur_active() suspected wrong (#217 held; its patch: `docs/history/held-217-frosted-titlebar.patch`).

## Real PC
- Gigabyte B450M DS3H (F12 boot menu; BIOS Fast Boot off, the default), Ryzen 5 2600, 16 GB DDR4-3000, GTX 1070,
  Win11 on a 256 GB SSD + 1 TB HDD, Secure Boot ON (never ask to disable it; no MOK by default).
- Monitor: AOC G2590FX, 1920x1080 at 144 Hz, on DisplayPort (input fixed to DP, not Auto). Slow to show a picture
  after power-on or a mode change: avoid extra mode switches (GRUB keeps the firmware's mode, GRUB_GFXMODE=auto).
  When the picture comes back the monitor shows its own small dark "DP" input label for ~3 s (over the boot menu's
  title): that is the monitor, not MWX 7. Boot video (2 Dec 2026): power-on to menu ~14 s, Windows desktop ~28 s later.
- SSD layout (GPT): EFI 200 MB (Windows' and MWX 7's), C: 198 GB NTFS, MWX 7 24.41 GiB btrfs, Windows RE 921 MB.
  Windows must never be at risk.
- Boot menu (v1.22, his choice): Windows first in the list (06_mwx7_windows), MWX 7 second; switched on → Windows
  (menu 10 s to pick MWX 7); Windows' own restarts → Windows; a
  restart from MWX 7 → MWX 7 (menu hidden); Start → Restart to Windows. See `etc/grub.d/01_mwx7_safe`.

Vision and how to work: `CLAUDE.md`.

## Distro
Debian 13 + Wayfire with own plugins (mwx7-decor Aero frames + IPC, mwx7-animate genie), GTK4 shell (bar, dock, Start
menu), desktop layer, native GTK 4 apps, greeter, OOBE/setup (cage), Settings.
CI (distro.yml, KVM): boot tests (bios/uefi/secureboot), autoinstall, session tour with screenshots, and the "free" test:
the real interactive setup from a USB stick image next to a copy of the real PC's Windows layout, proving every old
partition byte-identical and the recovery copy equal to the ISO.
Display: hardware cursor everywhere except VMware; mwx7-refresh picks the highest refresh rate, capped at 60 Hz on
nouveau (no Pascal reclocking → flicker above 60).

## Ops
- New ISO: bump `version` in `package.json` on main; `distro.yml` builds, tests and publishes it and removes older
  releases. Every distro change on main ships through the Updates workflow.
- Writing the stick: Rufus DD mode; on "Write error", diskpart `clean` on the stick first.
