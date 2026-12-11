# MWX 7

Cosmin's desktop OS: Debian 13 + Wayfire, native GTK 4 shell and apps; the best of macOS, Windows XP and Windows 7.
He runs it on his work PC next to Windows 11. Shipped only as an ISO plus the update channel.

## Vision
- Premium Frutiger Aero (Windows 7 glass + macOS Aqua), real photos, never copies of Apple/Microsoft assets.
- No lag or flicker; 144 Hz on his monitor. Normal shortcuts; NVIDIA works with no setup.
- Feels preinstalled: one signed ISO, setup asks only what it must, never touches user data.
- Updates optional and discreet; security fixes install themselves. Repair/Reset work offline.
- Windows and his files are never at risk. Secure Boot stays on, no MOK steps.

## Rules
- One branch (`main`), one commit, one release, one tag (`updates`). Change = amend + force-push.
  Boot-critical changes (boot menu, GRUB, setup, Repair): local tests, then the full ISO CI on a temporary branch,
  force-push main when green, delete the branch.
- Author: `Cosmin Florian <105228071+cosminflrn@users.noreply.github.com>`. No email of his anywhere.
- No mention of AI tools anywhere: no co-author or session lines, files, comments or text.
- Short text everywhere: docs, UI, commit messages, replies.
- Do it end to end: build, test, ship. Don't ask him for logs. Add a test for each bug. No CI runs that fail for nothing.
- Read `docs/STATUS.md` first (his PC, backlog); write down there what he tells you.

## Layout
- `distro/`: package, ISO, tests. `src/`: the web apps (Notepad, Paint…) shipped in the package.
- Version: `package.json` + commit time (`distro/version.sh`). Bump it to build and publish a new ISO.
