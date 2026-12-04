# Changelog

Derived from the git history. Newest first.

## v1.23.4
- The time zone is set automatically by default, as on Windows (Settings -> Date & time to switch it off, for example
  behind a VPN that shows another country)

## v1.23.3
- Settings -> Date & time: "Set the time zone automatically", from where the PC connects to the internet, checked at
  sign-in and every 3 hours (off by default: the internet address goes to a lookup service)

## v1.23.2
- The clock is right next to Windows: MWX 7 reads the PC's clock in local time, as Windows keeps it (it showed the time
  2 hours ahead in Bucharest), and sets the time from the internet by itself
- Settings -> Date & time: "Set the time automatically", Sync now, whether the time is synchronized, and when summer or
  winter time next changes (it changes by itself with the time zone)

## v1.23.1
- Settings -> Updates -> Device firmware says why a check failed (fwupd's own message) and asks "Is the PC online?" only
  when the network really was the problem: every failure read that way before

## v1.23.0
- With an NVIDIA card the boot splash shows from the first second (its driver starts with the system): before, the
  screen stayed black from the boot menu to the logon screen
- One screen mode from the splash to the desktop: the logon screen and the desktop start directly at the monitor's
  best refresh rate (remembered from the last start), so a monitor that is slow to show a picture after a mode change
  no longer goes black for seconds after logon
- With an NVIDIA card, moving and then resizing or maximizing a window no longer leaves copies of it on the desktop

## v1.22.4
- Time zone, keyboard, font and app lists find what you type anywhere in a name: "buch" finds Europe/Bucharest
  (Settings and setup; before, only the start of the name matched)

## v1.22.3
- Starting MWX 7 from the boot menu no longer shows "Loading Linux …" and "Loading initial ramdisk …": the screen
  stays black until MWX 7's start screen ("Advanced options" still show them)

## v1.22.2
- Starting Windows (or MWX 7) from the boot menu turns the screen black, as a normal Windows start looks: a black
  panel stayed over the menu, under Windows' spinner, until Windows had loaded

## v1.22.1
- Next to Windows, Windows is also first in the boot menu (it is the one that starts by itself), MWX 7 right under it

## v1.22.0
- **Next to Windows, the PC starts Windows**: switched on, and at every restart Windows makes itself (its updates
  restart several times), the boot menu starts Windows; it shows for 10 seconds to choose MWX 7, and the countdown stops
  at the first key
- A restart from MWX 7 comes back to MWX 7, straight, without the menu (also after Update and restart, the setup,
  Repair and Reset); Shut Down leaves the choice to the menu again
- **Start → Restart to Windows** (and in the Start button's right-click menu) goes straight to Windows
- Windows' entry in the boot menu is called just "Windows" on UEFI PCs too (it was "Windows (on /dev/…)")
- The boot menu keeps the screen mode the PC's firmware already shows instead of switching to 1920x1080, so a monitor
  that is slow to show a picture after a mode change no longer loses the menu's first seconds; it fits any resolution
- Safe boot after an update still works next to Windows: a start that hangs is retried in MWX 7 and then goes back to
  the previous version; a start that defaults to Windows never counts

## v1.21.4
- The mouse pointer is drawn by the graphics card again (it was drawn into every frame, which lagged behind the mouse and
  made 144 Hz feel like 60 Hz); only VMware keeps the drawn pointer
- NVIDIA cards on the built-in driver (nouveau) stay at 60 Hz: above that the screen flickered (GTX 1070 at 144 Hz);
  with the NVIDIA driver the highest refresh rate is used as before

## v1.21.3
- Setup from a USB stick: the recovery copy is now just the 1.2 GB ISO, not the whole stick (a 64 GB stick took many
  minutes at "Keeping a recovery copy · 90%"), and that step shows how many MB are copied
- CI: the install-next-to-Windows test now boots from a USB stick image, like a real PC, and checks the recovery copy

## v1.21.2
- Setup next to Windows: tested end to end on a copy of a real Windows PC's layout (EFI, Windows, recovery, data disk).
  Every existing partition stays byte-identical, the boot menu lists Windows, and MWX 7 starts afterwards
- Setup: a step that hangs now stops with its reason instead of waiting forever

## v1.21.1
- Setup: the "Last check before anything changes" confirmation now appears inside the setup window; on a real PC the
  separate dialog never showed, so Next seemed to do nothing after "Checking the disk…"

## v1.21.0
- **NVIDIA graphics**: the image now carries NVIDIA's firmware, so the built-in driver is accelerated on GTX 10xx and
  newer; with Secure Boot off, setup installs NVIDIA's own driver by itself; with Secure Boot on it's one click in
  Settings → Display (one key screen at the next restart, ever), and if that's skipped the desktop still starts
- Settings opens fully between the bar and the dock; searching a Settings page in Start opens that page
- Dock no longer shows a second icon for each open app; the bar's icons stay put when the calendar opens
- Widgets are smaller; title bars stay legible without blur
- Every build is now tested by opening each main app in a real signed-in session (screenshots, crash check)

## v1.20.0
- **Smoother in VMware and on PCs without a 3D driver**: dragging a window no longer redraws its title bar on every
  mouse move, hovering the window buttons swaps ready-made images, and blur is now really off without acceleration
- **Reader**: a PDF viewer (thumbnails, find, zoom, print), the default for PDF files
- **Calendar**: month, week and day views, repeating events, reminders, .ics import and export; dots on the bar's calendar
- **Explorer**: compressed (zip) folders — Send to → Compressed folder, Extract All…, open a .zip like a folder;
  Restore previous versions of files (hourly snapshots of your files, Settings → Backup)
- **Snipping Tool records the screen** (Shift+Super+R), with sound if you want
- **Windows programs**: double-click an .exe and MWX 7 offers to run it with Bottles or find a Linux version
- **Device firmware updates** (BIOS, SSD, docks) in Settings → Updates
- **Terminal** in the MWX 7 look; first-start setup polished (Enter goes Next, clearer password messages)
- Every release is now built and tested on GitHub: boot (BIOS, UEFI, Secure Boot), a full install, then a real sign-in
  with screenshots of the desktop, Start menu and an app

## v1.19.0
- **Start menu**: Recent items flyout (opens on hover), pin programs to the top of the list (right-click), and search
  now finds text inside your documents ("In file contents")
- **Repair**: a clearer Repair screen at boot whose tools work on their own, and safe-boot fixes
- Installer: a fully automated install test (install, then the logon screen) checks every image

## v1.18.0
- **USB drives**: plug in a stick and it opens like Windows' AutoPlay; "Safely remove hardware" in the bar
- **Network**: My Computer browses Windows shares (Map network drive…); Settings → Network with known Wi-Fi networks,
  hidden networks, connection details, static IP/DNS, metered, airplane mode and VPN (WireGuard, OpenVPN)
- **Apps show they're starting**: the dock icon bounces until the window opens, and you're told if an app can't start
- **Settings opens faster** (only the page you look at is built)
- Live wallpapers: no black flash when switching, paused while locked or the screen is off
- The install image builds again (it stopped since live wallpapers) and passes the BIOS, UEFI and Secure Boot boot tests

## v1.17.0
- **Snipping Tool**: Print snips a region at once (Shift+Print the screen, Alt+Print the window), copied
  automatically; pen, highlighter, crop
- **Task Manager**: live graphs, End process tree, Startup apps
- **Games**: FreeCell, Spider Solitaire and Hearts
- **Every app in the MWX 7 look**: GTK, Flatpak and Qt apps (GIMP, LibreOffice, VLC…) follow the Aero theme
- **Two or more screens**: bar, dock and desktop on the main display, wallpaper on the others, arrange screens in
  Settings → Display
- **Settings**: Ease of Access (text size, high contrast, cursor size, reduce motion, magnifier) and Language & region
  (language, formats, keyboard layouts incl. Romanian)

## v1.16.0
- **Keyboard**: press Super to open Start; Alt+Tab switcher, Super+Tab overview, Super+D desktop, Super+E My Computer,
  Print for the Snipping Tool; every flyout works with the keyboard, with an Aero focus ring
- **Settings**: Power (screen off, sleep, power button, lid), Storage (what uses space, Free up space), Security
  (firewall, automatic updates, Secure Boot, encryption), Default apps, accounts (change password, add or remove
  accounts)
- **Print** from Notepad, Photos and Paint
- Fixes: lock screen picture centred, the update icon in the bar is flat like the others

## v1.15.0
- **New lock screen**: big clock and date, password field on any key, Sleep / Restart / Shut down
- **Smarter updates**: downloaded quietly in the background (not on metered connections), "What's new" before
  installing, progress with stages, a badge in the bar when ready, and an interrupted update is finished at the next
  start
- **Welcome Center**: an illustrated tour of MWX 7 with buttons that open each feature
- **Boot**: the orb grows in with a soft glow, styled disk password prompt, no flash before the logon screen

## v1.14.0
- **Smoother**: one full-screen layer less to draw (the desktop paints the wallpaper), Animations setting (Full /
  Reduced / Off; Reduced by itself in VMware)
- **Start menu**: search finds apps, Settings pages, files and does quick sums; the clock opens a calendar
- **Notification center**: bell in the bar with history, Clear all and Do Not Disturb
- **Get Apps**: real icons, categories, every Flathub app, details and Updates
- **My Computer**: thumbnails, copy progress with Cancel, Undo, search, preview pane
- **Media Player**: music and video library with album art, now playing, media keys
- **Paint**: shapes, text, selection, fill, zoom, undo; **Notepad**: tabs; **Calculator**: Scientific and Programmer;
  **Photos**: zoom, rotate, crop, slideshow
- **Settings**: sound devices and per-app volume, screen resolution/refresh/scale with "Keep these settings?",
  night light schedule
- **Installer**: install alongside Windows (refuses BitLocker or Fast Startup with clear steps)
- Fix: an empty sticky note no longer opens at every sign-in

## v1.13.0
- **Much less lag**: the desktop no longer redraws the whole screen all the time (idle CPU of the window manager
  from ~69% to ~3% in tests): widgets update calmly, the bar's clock has no seconds by default, the bar ignores window
  moves, and in VMware the Aero blur rests, the mouse pointer is drawn smoothly and X11 apps (VLC) don't crash
- Widgets: square, the size of 2×2 icons, lined up on a grid (right-click the desktop → Widgets…)
- Super+V opens the clipboard history; Super+S opens search
- Settings: every page tidied (titles, spacing, shorter notes); apps polished (Paint, Photos, Calculator, About…)
- Ready for a real PC: microcode and more Wi-Fi firmware, safer disk choice in the installer, NVIDIA driver with
  Secure Boot, a step-by-step guide (docs/real-pc-install.md)
- Fixes: Reset to factory, Get Apps shows why an app didn't start

## v1.12.0
- **Get Apps**: VLC, GIMP, LibreOffice, OBS, Steam, Discord, Spotify and more in one click (Flathub), no terminal
- **Native games**: Mines, Solitaire and Space Pinball are real apps now; no web pages left
- **Status bar**: clipboard history; battery and brightness on laptops
- **Settings**: Bluetooth, Printers, Backup to an external drive (scheduled too), the NVIDIA driver in one click
- **Safer updates**: if MWX 7 doesn't start twice after an update, it goes back to the version before
- Live wallpapers (Meadow, Sierra) and a widget gallery (right-click the desktop → Widgets…); widgets snap to a grid
- Open and Save As dialogs in the MWX 7 look
- Less lag in VMs without 3D acceleration: the Aero blur rests while the processor draws everything

## v1.11.0
- **Smoother**: the status bar no longer keeps a processor core busy (the lag)
- **Real apps**: My Computer, Notepad, Paint, Photos, Media Player, Calculator, Task Manager, Sticky Notes and the
  Snipping Tool are native apps in Aero glass frames; their menus sit in the top bar, as on the web
- Window buttons as on the web: green minimizes, yellow is Full Screen, red closes; Full Screen merges the title
  bar into the top bar
- A window menu on the title bar, jump lists in the dock, a Windows 7-style Recycle Bin
- Start menu lists every program; drag icons and widgets onto the desktop grid
- Startup and log-off sounds, network and volume flyouts, Night light, Dock and clock settings
- After an update of MWX 7 itself, Restart is offered (its frames, bar and dock only change after one)
- Settings → Repair or reset: just two buttons, Repair (keeps everything) and Reset to factory; the recovery copy is
  fetched automatically when needed

## v1.10.0
- **Aero glass, as on the web**: window frames are clear tinted glass over the blurred desktop, with the top sheen, the
  diagonal light streaks and the bright and dark rings. Settings → Personalize has the web's 16 window colours and a
  colour-intensity slider; the status bar, the dock and the Start menu use the same glass
- **The Windows 7 Start menu**: your account on the glass, programs and search on the left, your folders, Computer,
  Settings and Search on the dark glass on the right, Log off and Shut down underneath
- **The dock as on the web**: flush with the bottom edge, My Computer, Internet, Media Player, Notepad, Calculator and
  Settings, Trash at the end; icons grow when you point at them
- **Desktop icons and widgets**: My Computer, Internet, Notepad, Calculator, Space Pinball and About on the desktop; the
  clock, calendar, CPU and memory meters and the weather on the right (right-click the desktop to hide them)
- **The web's apps on your PC**: Notepad, Calculator, Paint, Photo Viewer, Media Player, Mines, Solitaire, Space
  Pinball and Sticky Notes, each in its own window
- The status bar's orb menu, the clock's calendar, the app's name in the bar, a logon screen like the web's (click your
  picture to sign in), a welcome on your first sign-in, and the web's icons in Files

- **Reset MWX 7** (Settings → Updates): MWX 7 installed again from GitHub at the version you have. "Keep everything"
  repairs a broken system and keeps accounts, files, apps and settings; "Delete everything" is a clean new PC whose
  setup offers the newest version
- **Updates when you want them**: an icon in the status bar says when updates are ready; Shut Down and Restart offer
  "Update and shut down". Only security fixes install by themselves
- Boot menu only when there is another system (Windows) to choose; the bar and dock follow the window colour
- **Window colour works**: frames change colour right away, Settings' own title bar too
- Smoother in VMware: title bars and traffic lights redraw only when they change, the first minimize no longer
  stutters, lighter glass blur; the screen runs at its highest refresh rate
- Fixed: "sparse file not allowed" at start, the SMBus message over the splash, the splash drifting to a corner
- New cute piglet account picture; Settings → About shows whether 3D acceleration is on
- **"Updates available" notification**: a few minutes after you sign in (and every few hours), MWX 7 says when an
  update is waiting; click it to open Settings → Updates
- **What's new in Settings → Updates**: after an update, the Updates page lists what changed (the first update
  delivered through the new update channel)
- **Set up instead of install**: the ISO starts straight into the MWX 7 setup — language, keyboard and time zone, where
  MWX 7 goes, Wi-Fi, your name, picture and password. MWX 7 copies itself to the disk in the background while you fill
  that in (zstd compression unpacks on every core), then restarts into the logon screen
- **The disk page says what is on each disk** ("Windows, files", "Empty"). Nothing is erased unless you tick exactly
  what will be deleted; "Use the free space" keeps everything. "Advanced" opens the full installer (next to Windows,
  encryption)
- **No password, if you like**: tick it in the setup; the logon screen then has a Sign in button and Enter unlocks the
  lock screen. Settings → Account adds, changes or removes the password, changes the picture, and can skip the logon
  screen when the PC starts (off by default)
- **Updates without a new ISO**: Settings → Updates installs the newest MWX 7 (from the project's signed update
  channel) together with Debian's and Chrome's updates. Settings → Updates also previews the first-start setup
- Lighter: the old website (MWX 7 Classic) and its local web server are gone from the OS, and the live-only "Keep
  settings" is replaced by the setup

## v1.8.3
- **MWX 7 boot menu** on an installed system: the splash's deep blue with the orb, a frosted-glass list and a glossy
  selection, in Selawik. Entries read "MWX 7" and "Windows" instead of "MWX 7 GNU/Linux" and "Windows Boot Manager
  (on /dev/sda1)". It shows only when Windows is there to choose or Esc is held
- **Lock screen like the logon screen**: your wallpaper, account picture and name, "Locked", and the password ring
  where the logon screen has its field
- Safety: the boot menu names are patched into GRUB's scripts only if the result is still valid (otherwise the scripts
  stay as they were), and the build stops if any boot menu script is broken — a mistake there would fail installation

## v1.8.2
- **Files feels like Explorer**: Desktop, Documents, Downloads, Music, Pictures and Videos exist from the first login,
  are listed in the sidebar and open in icon view; the window is titled by the folder ("Documents", not "mwx - Thunar")
- **Sharper text**: Selawik everywhere an app asks for the system font (Chrome's pages too), with light hinting and
  greyscale smoothing for crisp letters on ordinary monitors
- Settings → Display: highest refresh rate first for each resolution (144 Hz monitors), and a hint to enlarge text
  on screens with small pixels

## v1.8.1 "No lag"
- **Status bar no longer freezes** while the PC is busy: the volume and network checks ran on the bar's own thread, so
  when one of them was slow (Chrome starting, for example) the clock, the window title and every click on the bar and
  dock stopped for seconds. They run in the background now; a check that doesn't answer keeps the last state instead
  of flashing "muted" or "not connected"
- **Smaller download** (about 240 MB less): MWX 7 Classic opens as a Google Chrome app window, so the separate Chromium
  is gone, and a heavy password-prompt helper (with map and image libraries) is replaced by a 47 kB one
- **Faster start**: the boot menu stays hidden (hold Esc or Shift to see it) and a library-cache rebuild that ran on
  every live boot is skipped

## v1.8.0 "Keep settings"
- **MWX 7 remembers everything without installing**: Settings → **Keep settings** turns an empty disk (in VMware the
  VM's own virtual disk) into MWX 7's memory: wallpaper, settings, Chrome sign-in, files and Wi-Fi networks survive
  restarts. A newer MWX 7 ISO started with the same disk keeps all of it, because only your home folder and Wi-Fi are
  kept and the system itself always comes fresh from the ISO. Only completely blank disks are offered or accepted.
  A notification points to it when such a disk is there.
- New MWX 7 defaults now reach a kept or installed system: an older copy of the window manager settings is rebuilt
  from the new release, keeping what you chose in Settings (window colour, keyboard, mouse, display)
- Dock: dialogs no longer get an icon of their own; the dock shrinks back when an app closes
- Notifications: click to do what they offer, right-click to dismiss
- CI: one job per workflow and no flaky Snipping Tool test (no more failure emails caused by GitHub hiccups)

## v1.7.1
- Try the logon and lock screens without installing: the live session's password is now **mwx7** (the logon screen
  says so), and **Lock** and **Log Off** are in the menus there too. The installer removes this user.

## v1.7.0 "Installer"
- **Install MWX 7** to a disk: the drive icon in the dock (live session only) starts an MWX 7-branded installer
  (Calamares). Erase a disk or partition by hand, optional **full-disk encryption**, your own account. Works offline.
- **MWX 7 logon screen** on an installed system: your picture, name and password on the wallpaper, Restart and Shut
  Down in the corner; "log in automatically" is a choice in the installer. **Log Off** appears in the menus.
- **Lock screen** (installed system): Super+L or **Lock** in the menus, and automatically after 10 idle minutes and
  before sleep; your wallpaper with a ring that fills as you type the password
- An installed MWX 7 is set up to be safe by default: root locked (sudo with your password), a firewall that lets
  nothing unasked in, daily automatic security updates (Debian and Chrome), btrfs with compression and separate
  system / home subvolumes, swap in compressed RAM.
- The system calls itself **MWX 7** (boot menu, About, `/etc/os-release`); English and Romanian locales are built in
- Tested in QEMU: install → boot → logon → desktop on UEFI (plain and encrypted) and on BIOS

## v1.6.0 "Genie"
- **Genie minimize** on MWX 7 OS: a window pours into its dock icon and pours back out when you click the icon, like
  MWX 7 on the web (our own Wayfire plugin `distro/desktop/mwx7-animate`; a click mid-way turns it around)
- **Running apps appear in the dock**: any open app that is not pinned (Settings, for example) gets its icon with the
  running dot while it has a window, so a minimized window can always be brought back
- The status bar shows "MWX 7" instead of a minimized window's title

## v1.5.0
- **MWX 7 boot splash**: the glossy orb and "MWX 7" on deep blue with a pulsing progress glow while the system starts,
  instead of console text (Plymouth theme, shown even though the serial console stays on for the CI tests)
- **MWX 7 Settings** app (Start menu, or the top-left orb): wallpaper picker with the MWX 7 photos, window frame colour,
  display resolution and scale, keyboard layouts and repeat, mouse speed / natural scrolling / left-handed, date & time
  zone, and About. Changes apply live and are kept in your own config
- Wallpaper now comes from your settings instead of being fixed

## v1.4.1
- Google Chrome uses the MWX 7 window frame and traffic lights like every other app (no welcome or default-browser
  prompts; Google's own terms dialog still appears on the first start)
- Dock: **right-click** an icon for New window / Close window
- Network icon opens network settings (Wi-Fi passwords, VPN)
- The status bar title follows focus reliably when windows close

## v1.4.0 "Aero frames"
- **MWX 7 window frames** for every app: our own Wayfire plugin (`distro/desktop/mwx7-decor`, a fork of Wayfire's MIT
  decoration plugin) draws light-blue Aero glass with a soft gloss and a bright top edge, the title on the left with a
  white caption glow, and glossy **traffic lights** on the right (green maximize, yellow minimize, red close) that turn
  grey on unfocused windows and show their symbol under the pointer
- Built from source inside the ISO build against Debian's Wayfire; the compiler is removed again afterwards

## v1.3.0
- **Start menu** on the dock orb, like MWX 7 on the web: account picture and name, every installed app with MWX 7
  icons where we have them, type-to-search (Enter opens the first match), Restart and Shut Down
- Top-left orb is now a small system menu (About, Restart, Shut Down)
- Status bar: **network** (wired / Wi-Fi with the connection name) and **volume** (click for a slider and Mute, or scroll)
- **Notifications** as MWX 7 glass cards at the top right
- **MWX 7 look for apps**: Selawik is the system font, and GTK 3 apps (Files, file dialogs) get an MWX 7 theme with
  Aero command bars, Windows 7 selection blue, glossy buttons and menus

## v1.2.3
- Clock shows Bucharest time (was UTC)
- VM integration: VMware tools, SPICE agent and QEMU guest agent (each only runs on its own hypervisor)
- Chrome: no "restore tabs" bar or default-browser prompt on every start of the live system

## v1.2.2
- One download: `mwx7-<version>.iso` is the real MWX 7 desktop. The separate web-kiosk ISO is gone (MWX 7 Classic is
  still there as an app in the dock)
- CI boot-tests the desktop on legacy BIOS, UEFI and UEFI with Secure Boot

## v1.2.1
- Desktop preview: the status bar and dock now appear in VMware and VirtualBox with 3D acceleration (GTK 4's GPU
  renderer misdraws there; the shell now draws on the CPU and other GTK apps use the older GL renderer in VMs)
- The shell restarts itself if it ever crashes and logs to /run/user/1000/mwx7-shell.log; Wayfire logs to
  /run/user/1000/wayfire.log instead of flashing its first log line on screen

## v1.2.0 "Desktop preview"
- New second ISO, **MWX 7 Desktop (preview)**: a real Linux desktop instead of the web version full screen. Wayfire
  compositor with glass blur, the native MWX 7 status bar (orb, active app, Show desktop, clock with seconds) and dock
  (running indicators, click to open / focus / minimize), Google Chrome from Google's own repository, Files (Thunar),
  Terminal, and MWX 7 Classic as an app window
- CI builds and boot-tests both ISOs; the desktop one passes once the native shell has started

## v1.1.1
- Live ISO: shows "Starting MWX 7 ..." while booting and a readable message on screen if the display cannot start,
  instead of a blank console with a stray live-boot warning (what a VirtualBox tester saw)
- Restarts Chromium automatically if it comes up with a blank page on a cold first start
- Graphics firmware for Intel, AMD and NVIDIA (plus Intel/Realtek network firmware), so real PCs get a picture
- Moved to Debian 13: kernel 6.12, current Mesa and Chromium
- CI boot tests pass only once MWX 7 has actually loaded, on BIOS, UEFI and UEFI with Secure Boot

## v1.1.0 "Live"
- MWX 7 live ISO: boots straight into MWX 7 from a VM or USB stick without installing anything; UEFI with Secure Boot,
  UEFI and legacy BIOS. Built and boot-tested by CI on every version tag and attached to the GitHub release
- Windows 11 how-to for VirtualBox, Hyper-V and Rufus (distro/RELEASE_NOTES.md)

## v1.0.1
- Snipping Tool redesigned: Windows 7 command bar, New menu with Rectangular, Window and Full-screen snips, glossy icon
- Media Player playlist shows distinct titles (Variatio 1, 2, …) and a different cover colour per track
- Space Pinball opens without a hitch: the hall reverb is built once, when the browser is idle
- Code released under the MIT License
- Linux distro: build works without udev or a vfat kernel module, standalone GRUB boot loader that finds the disk by label

## v1.0.0
- Apps load on demand: faster first boot, each app's code fetched the first time it opens
- My Computer: drag ghost for files, Properties dialog; Internet: favorites, history, clear blocked-site panel
- Media Player: more CC0 tracks, album art, mini player controls in the dock menu
- Snipping Tool, recent files in dock menus, Themes in Settings
- Traffic lights no longer miss a click right after leaving full screen
- Linux distro groundwork (distro/: Debian live-image scripts, not yet tested on hardware)

## v0.9 (0.9.0 to 0.9.29)
- Genie minimize rebuilt off-page: interruptible, frozen glass baked once, one shadow, funnel shape, no flicker
- Performance: no idle animation loops, compositor-driven window dragging, wallpaper always playing, 1080p Meadow default (1440p on large screens)
- Welcome tour with piano music, power-on photo scene with CRT zoom into the BIOS
- New apps and games: Photo Viewer, Task Manager, Sticky Notes, Mines, Solitaire; game tutorials
- Notepad uses the OS Save / Don't Save dialog; calendar follows the 24-hour setting
- End-to-end test suite (boot, every app, genie, drag, Notepad save, clean reload) gates CI and deploys

## v0.8
- Shell v8: correctly sized genie clone, peek fades for minimized windows, lights only when focused, toasts top-right
- BIOS VGA font, new Settings (clock, dock, desktop), Windows 7 style scrollbars and icons

## v0.7 "Crystal" (0.7.1, 0.7.2)
- Glossy Crystal Clear icons, unified tintable glass, flush dock, show desktop
- Internet browser and Media Player; VGA/CRT look for Commander and BIOS
- Exact-state genie with shadow and scroll; Computer details view

## v0.6 "Luna"
- XP glass, full-screen morph, smooth dock, genie, Tango icons, mouse-only input
- Keyboard shortcuts and Terminal removed; Search and Overview naming

## v0.5 "Paint"
- Paint with a Windows 7 style ribbon; Mission Control overview

## v0.4 "Explorer"
- Explorer file manager, Aero switcher, calendar flyout

## v0.3 "Aero"
- Real media: wallpaper videos, avatars, icons, Selawik font; wallpaper engine
- Shell v3: real genie, first-run setup, session-only storage, sampled sounds; MWX Commander

## v0.2 "Fidelity"
- Premium look, boot sequence, sounds, genie
- Virtual file system v2 (IndexedDB), Terminal, Space Pinball

## v0.1 "Genesis"
- Foundation: scaffold, deploy pipeline, window manager, menu bar, dock, Start menu, Spotlight, notifications
- Notepad, Calculator, Settings, About
