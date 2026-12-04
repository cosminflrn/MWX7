#!/usr/bin/python3
"""Puts MWX 7 on a disk for the first-start setup (runs as root, through sudo, on the ISO only).

  install.py survey                 the disks, as JSON: what is on them and how MWX 7 could use each one
  install.py plan MODE DISK [GIB]   what a copy would change, as JSON {"ok", "lines", "error"} (the setup's confirmation page)
  install.py alongside DISK         can Windows on DISK be shrunk, and how much may MWX 7 take? JSON (slow: checks the disk)
  install.py copy erase|free DISK   partitions, copies the system and installs the boot loader, printing
                                    "STEP <text>" and "PROGRESS <0-100>" lines for the setup's progress bar
  install.py copy alongside DISK GIB   the same, after shrinking Windows on DISK to make GIB gigabytes for MWX 7
                                    (MWX7_INSTALL_DRYRUN=1: prints the commands that would change the disk, runs none)
  install.py finish ANSWERS.json    the person's choices: account, language, keyboard, time zone; then unmounts
  install.py finish ANSWERS --here  the same on the running system (first start after Settings -> Reset MWX 7)
  install.py recovery sync|prepare  the recovery copy: keep its packages at the installed versions (apt hook) /
                                    make it complete (downloads the ISO once on PCs set up before it existed)
  install.py reinstall keep|clean   Settings -> Reset MWX 7 (through mwx7-admin): MWX 7 again from the newest ISO on
                                    GitHub at the version this PC has; keep: accounts, files, apps and settings come
                                    along; clean: nothing does, the first-start setup runs. Then a restart.
  install.py keep-previous          Settings -> Updates "Keep the previous version" (only while running from @previous, after
                                    the boot menu fell back to it): @previous becomes @, the one that failed is deleted
  install.py update check|install   after a reset, before the setup's pages: what is new, then (if wanted) install
  install.py autoinstall            test hook (ISO only, mwx7-autoinstall.service): kernel option mwx7.autoinstall=DISK installs
                                    onto DISK like "erase", but only if it is completely empty, as user test/test, then powers off
  install.py ready                  tells the serial console the setup is on screen (for the automated boot tests)

Reset: the system is unpacked again from the newest MWX 7 ISO published on GitHub into a new subvolume, brought to the
version this PC runs, and swapped in for @ on the next start. No snapshots are kept.

Nothing is ever erased unless the setup passes "erase", which it only does after the person confirmed it. "free" only
adds partitions in space no partition uses. Layout: GPT, a 512 MB EFI partition (UEFI) or a 1 MB BIOS boot partition
(legacy BIOS), and one btrfs partition with zstd compression (less to write, more room) and the usual @ subvolumes.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import stat
import sys
import tempfile
import time

sys.path.insert(0, '/usr/share/mwx7/lib')
import mwx7nvidia as nvidia  # the NVIDIA driver steps, shared with Settings (mwx7-admin)

MEDIUM = '/run/live/medium'
SQUASHFS = MEDIUM + '/live/filesystem.squashfs'
STATE = '/run/mwx7-install'
TARGET = STATE + '/target'
MIN_SIZE = 20 * 2 ** 30  # the system needs ~6 GB; 20 GB leaves room for updates and some files
ESP_TYPE = 'c12a7328-f81f-11d2-ba4b-00a0c93ec93b'
BIOS_BOOT_TYPE = '21686148-6449-6e6f-744e-656564454649'
MOUNT_OPTS = 'compress=zstd:1,noatime'
SUBVOLS = (('@', ''), ('@home', 'home'), ('@log', 'var/log'), ('@cache', 'var/cache'))
GIB = 2 ** 30
MIB = 2 ** 20
ALONGSIDE_MIN = 40 * GIB  # MWX 7 next to Windows: the system plus room for updates and some files
WINDOWS_KEEP_FREE = 30 * GIB  # Windows must keep this much free space after it is shrunk (updates, hibernation, paging)
ESP_MIN_FREE = 15 * MIB  # GRUB, shim and the MWX 7 menu files
DRYRUN = os.environ.get('MWX7_INSTALL_DRYRUN') == '1'
MSG_BITLOCKER = 'Turn off BitLocker in Windows first, or back up your recovery key.'
MSG_FASTSTART = ('Windows was not shut down completely (Fast Startup or hibernation leaves its disk half-asleep, and changing '
                 'it would damage Windows). In Windows: Control Panel, Power Options, "Choose what the power buttons do", '
                 '"Change settings that are currently unavailable", untick "Turn on fast startup". Then choose Restart once, '
                 'and shut the PC down.')
GROUPS = ('cdrom', 'sudo', 'audio', 'dip', 'video', 'render', 'input', 'plugdev', 'netdev', 'users', 'lpadmin')


def sh(*cmd, quiet=True, **kw):
    if 'input' not in kw:
        kw['stdin'] = subprocess.DEVNULL  # nothing here may ever wait for the keyboard (apt, dpkg)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    except subprocess.TimeoutExpired as e:
        # A hung step must end the setup with a reason, never leave it at a frozen percentage.
        out = (e.stdout or b'')[-600:] if isinstance(e.stdout, bytes) else (e.stdout or '')[-600:]
        ps = subprocess.run(['ps', '-eo', 'pid,etime,args', '--sort=start_time'], capture_output=True, text=True).stdout
        raise RuntimeError(f"{' '.join(cmd[:4])} took too long. Last output: {out!s} Processes: {ps[-900:]}")
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)} failed: {(r.stderr or r.stdout).strip()[-400:]}")
    return r.stdout


def chroot(*cmd, **kw):
    env = dict(os.environ, DEBIAN_FRONTEND='noninteractive', LANG='C.UTF-8')
    return sh('chroot', TARGET, *cmd, env=env, **kw)


def wr(*cmd, **kw):
    """Every command that changes a disk goes through here, so that MWX7_INSTALL_DRYRUN=1 can print instead of run."""
    if DRYRUN:
        say('DRYRUN', ' '.join(cmd) + (' <<< ' + repr(kw['input']) if 'input' in kw else ''))
        return ''
    return sh(*cmd, **kw)


def say(kind, value):
    print(kind, value, flush=True)


def uefi():
    return os.path.isdir('/sys/firmware/efi')


# ---- survey -----------------------------------------------------------------------------------------------------
def live_disk():
    """The disk the ISO itself runs from (a USB stick, or none in a VM's CD drive): never offered."""
    try:
        src = sh('findmnt', '-no', 'SOURCE', MEDIUM).strip()
        return sh('lsblk', '-no', 'PKNAME', src).strip().splitlines()[0] or None
    except (RuntimeError, IndexError):
        return None


def is_installer_stick(parts):
    """Second line of defence for the live disk: the MWX 7 ISO's own volume, when findmnt could not say where it runs from
    (a stick copied to RAM, a different boot loader). Wiping the stick we are running from would be fatal."""
    return any((p.get('fstype') == 'iso9660' or (p.get('label') or '') in ('MWX7_LIVE', 'MWX7_EFI')) for p in parts)


def kind_of(part):
    fs, ptype = part.get('fstype') or '', (part.get('parttype') or '').lower()
    label = (part.get('label') or part.get('partlabel') or '')
    if ptype == ESP_TYPE or ptype == '0xef':
        return 'efi'
    if ptype == 'de94bba4-06d1-4d40-a16a-bfd50179d6ac' or ptype == '0x27':
        return 'recovery'
    if ptype == BIOS_BOOT_TYPE:
        return 'bios'
    if fs == 'ntfs':
        return 'windows' if label.lower() not in ('data', 'recovery') else 'data'
    if fs in ('ext4', 'btrfs', 'xfs', 'f2fs'):
        return 'linux'
    if fs in ('vfat', 'exfat'):
        return 'data'
    if fs == 'swap':
        return 'swap'
    if fs in ('crypto_LUKS', 'BitLocker'):
        return 'encrypted'
    return 'other' if fs else 'empty'


def free_space(dev):
    """Largest stretch of the disk no partition uses (start sector, sectors), aligned to 1 MiB."""
    if os.geteuid() != 0:
        return None, 0, 512
    try:
        t = json.loads(sh('sfdisk', '-J', dev))['partitiontable']
    except (RuntimeError, ValueError, KeyError):
        return None, 0, 512  # no partition table at all: the whole disk is free, handled as "empty"
    ss = t.get('sectorsize', 512)
    total = int(sh('blockdev', '--getsz', dev)) * 512 // ss
    first, last = t.get('firstlba', 2048), t.get('lastlba', total - 1)
    used = sorted((p['start'], p['start'] + p['size']) for p in t.get('partitions', []))
    best, pos = (0, 0), max(first, 2048)
    for s, e in used + [(last + 1, last + 1)]:
        start = -(-pos // 2048) * 2048
        if s - start > best[1]:
            best = (start, s - start)
        pos = max(pos, e)
    return best[0], best[1], ss


def gbs(n):
    g = n / GIB
    return f'{g:.0f} GB' if g >= 10 else f'{g:.1f} GB'


def probe_mount(dev, fstype, fn):
    """fn(mount point) with dev mounted read-only, always unmounted again. None when it cannot be mounted. Reads only."""
    mnt = tempfile.mkdtemp(prefix='mwx7-probe-')
    try:
        for t in (['ntfs-3g', 'ntfs3'] if fstype == 'ntfs' else [fstype]):
            if subprocess.run(['mount', '-t', t, '-o', 'ro,nodev,nosuid,noexec', dev, mnt], capture_output=True,
                              stdin=subprocess.DEVNULL).returncode == 0:
                try:
                    return fn(mnt)
                finally:
                    subprocess.run(['umount', mnt], capture_output=True)
        return None
    finally:
        try:
            os.rmdir(mnt)
        except OSError:
            pass


def is_bitlocker(part):
    """BitLocker volumes: blkid says TYPE=BitLocker, and every one starts with "-FVE-FS-" after the 3 jump bytes."""
    if part.get('fstype') == 'BitLocker':
        return True
    if part.get('fstype') not in (None, '', 'ntfs'):
        return False
    try:
        with open(part['path'], 'rb') as f:
            f.seek(3)
            return f.read(8) == b'-FVE-FS-'
    except OSError:
        return False


def windows_name(mnt):
    if not os.path.isdir(f'{mnt}/Windows/System32'):
        return None
    if glob.glob(f'{mnt}/Windows/SystemApps/MicrosoftWindows.Client.*'):
        return 'Windows 11'
    return 'Windows 10' if os.path.isdir(f'{mnt}/Windows/SystemApps') else 'Windows'


def detect_systems(parts):
    """What is installed on a disk, found by reading only: Windows (NTFS with Windows/System32, or the Windows boot manager on
    the EFI partition when the NTFS volume is BitLocker-encrypted), other Linux. Needs root; without it nothing is known."""
    out = {'systems': [], 'esp': None, 'esp_free': 0}
    if os.geteuid() != 0:
        return out
    for p in parts:
        if p['kind'] == 'efi' and p.get('fstype') == 'vfat':
            def look(m):
                st = os.statvfs(m)
                return os.path.exists(f'{m}/EFI/Microsoft/Boot/bootmgfw.efi'), st.f_bavail * st.f_frsize
            r = probe_mount(p['path'], 'vfat', look)
            if r and (out['esp'] is None or (r[0] and not out.get('esp_windows'))):
                out.update(esp=p['path'], esp_free=r[1], esp_windows=r[0])
    for p in parts:
        if p['kind'] in ('windows', 'data') and p.get('fstype') == 'ntfs':
            name = probe_mount(p['path'], 'ntfs', windows_name)
            if name:
                out['systems'].append({'part': p['path'], 'name': name, 'kind': 'windows', 'bitlocker': False})
        elif p['kind'] == 'linux':
            label = p.get('label') or ''
            name = 'MWX 7' if label == 'MWX7' else 'Linux'
            out['systems'].append({'part': p['path'], 'name': name, 'kind': 'linux', 'bitlocker': False})
    if not any(s['kind'] == 'windows' for s in out['systems']) and out.get('esp_windows'):
        # The Windows volume itself cannot be read: BitLocker (the biggest encrypted volume is Windows' C:).
        locked = sorted((p for p in parts if p['kind'] == 'encrypted' and is_bitlocker(p)), key=lambda p: -p['size'])
        if locked:
            out['systems'].append({'part': locked[0]['path'], 'name': 'Windows', 'kind': 'windows', 'bitlocker': True})
    return out


def survey():
    print(json.dumps(surveyed()))


def disk_info(path):
    return next(d for d in surveyed()['disks'] if d['path'] == path)


def surveyed():
    tree = json.loads(sh('lsblk', '-J', '-b', '-o', 'NAME,PATH,SIZE,TYPE,TRAN,RM,RO,MODEL,PTTYPE,FSTYPE,LABEL,'
                         'PARTTYPE,PARTLABEL,MOUNTPOINTS'))
    skip = live_disk()
    disks = []
    for d in tree.get('blockdevices', []):
        if d.get('type') != 'disk' or d['name'].startswith(('zram', 'loop', 'sr', 'fd')) or d.get('ro'):
            continue
        parts = [{'path': p['path'], 'size': int(p['size']), 'fstype': p.get('fstype'), 'label': p.get('label'),
                  'partlabel': p.get('partlabel'), 'kind': kind_of(p)} for p in d.get('children') or []]
        for p in parts:  # an encrypted volume that blkid did not name must still never look "empty"
            if p['kind'] in ('empty', 'other') and is_bitlocker(p):
                p['fstype'], p['kind'] = 'BitLocker', 'encrypted'
        start, sectors, ss = free_space(d['path']) if parts or d.get('pttype') else (None, 0, 512)
        empty = all(p['kind'] == 'empty' for p in parts) and not d.get('fstype')
        has_mwx7 = any(p['label'] == 'MWX7' and p['fstype'] == 'btrfs' for p in parts)
        disk = {'path': d['path'], 'name': d['name'], 'model': (d.get('model') or '').strip(), 'size': int(d['size']),
                'tran': d.get('tran'), 'removable': bool(d.get('rm')), 'pttype': d.get('pttype'), 'parts': parts,
                'empty': empty, 'free': sectors * ss if not empty else int(d['size']),
                'live': d['name'] == skip or is_installer_stick(parts), 'big_enough': int(d['size']) >= MIN_SIZE, 'has_mwx7': has_mwx7}
        disk['can_free'] = (not empty and not disk['live'] and disk['free'] >= MIN_SIZE and free_mode_ok(disk))
        det = detect_systems(parts) if not disk['live'] else {'systems': [], 'esp': None, 'esp_free': 0}
        disk.update(systems=det['systems'], esp=det['esp'], esp_free=det['esp_free'],
                    has_windows=any(s['kind'] == 'windows' for s in det['systems']),
                    bitlocker=any(s['bitlocker'] for s in det['systems']),
                    win_part=next((s['part'] for s in det['systems'] if s['kind'] == 'windows' and not s['bitlocker']), None))
        disks.append(disk)
    return {'firmware': 'uefi' if uefi() else 'bios', 'min_size': MIN_SIZE, 'disks': disks}


def free_mode_ok(disk):
    """Free space is usable when the partition table can take what MWX 7 adds there."""
    if disk['pttype'] == 'gpt':
        return True
    if disk['pttype'] == 'dos':
        needed = 1 + (1 if uefi() and not any(p['kind'] == 'efi' for p in disk['parts']) else 0)
        return len(disk['parts']) + needed <= 4
    return False


# ---- copy -------------------------------------------------------------------------------------------------------
def partitions_of(disk):
    tree = json.loads(sh('lsblk', '-J', '-o', 'NAME,PATH,TYPE,PARTTYPE', disk))
    return {p['path']: (p.get('parttype') or '').lower() for p in tree['blockdevices'][0].get('children') or []}


def settle():
    subprocess.run(['udevadm', 'settle', '--timeout=15'])


def release(disk):
    """Nothing of the chosen disk may be in use while it is partitioned: file managers and the live system sometimes mount
    or swap on a partition they found (a Windows volume, a Linux swap)."""
    for p in partitions_of(disk):
        subprocess.run(['swapoff', p], capture_output=True)
        subprocess.run(['umount', '-R', p], capture_output=True)


def wait_partitions(disk, expected):
    """The kernel and udev announce new partitions a moment after sfdisk returns."""
    for _ in range(40):
        settle()
        after = partitions_of(disk)
        if len(after) >= expected and all(after.values()) and all(os.path.exists(p) for p in after):
            return after
        time.sleep(0.5)
    raise RuntimeError('The new partitions did not appear.')


# ---- alongside Windows ------------------------------------------------------------------------------------------
def ntfs_info(part):
    """(volume bytes, smallest possible size in bytes) of a Windows volume, from ntfsresize --info, which also checks the
    volume and refuses one that is hibernated or marked for a disk check."""
    try:
        out = sh('ntfsresize', '--info', part)
    except RuntimeError as e:
        if re.search(r'unsafe|hibernat|fast restart|scheduled for check|dirty', str(e), re.I):
            raise RuntimeError(MSG_FASTSTART + ' If Windows offers to check or repair the drive, let it finish first.')
        raise RuntimeError('Windows’ disk did not pass the safety check, so it was not touched. Start Windows and run '
                           f'"chkdsk /f" on it, then restart and shut down. ({str(e)[-160:]})')
    vol = re.search(r'Current volume size\s*:\s*(\d+) bytes', out)
    low = re.search(r'resize at (\d+) bytes', out)
    if not vol or not low:
        raise RuntimeError('Windows’ disk could not be measured (it cannot be shrunk safely), so it was not touched.')
    return int(vol.group(1)), int(low.group(1))


def hibernated(part):
    """Windows' Fast Startup / hibernation leaves "hibr" at the start of hiberfil.sys until Windows has started again."""
    def look(m):
        for name in ('hiberfil.sys', 'Hiberfil.sys'):
            try:
                with open(f'{m}/{name}', 'rb') as f:
                    return f.read(4) in (b'hibr', b'HIBR')
            except OSError:
                continue
        return False
    return bool(probe_mount(part, 'ntfs', look))


def alongside_check(d, gib=None):
    """Everything that must hold before Windows is touched; nothing is written. Raises RuntimeError with the reason to show
    the person. With gib=None: the range MWX 7 may take; else the exact layout for gib gigabytes (a dict, all in sectors)."""
    if not uefi():
        raise RuntimeError('Installing next to Windows needs the PC to start in UEFI mode (it is in legacy BIOS mode).')
    if d['live'] or not d.get('has_windows'):
        raise RuntimeError('There is no Windows on this disk.')
    if d.get('bitlocker'):
        raise RuntimeError(MSG_BITLOCKER)
    win = d.get('win_part')
    if not win or d.get('pttype') != 'gpt' or not d.get('esp'):
        raise RuntimeError('Windows is not on a GPT disk with an EFI partition here, which this way of installing needs. '
                           'Use "Advanced" instead.')
    if d.get('esp_free', 0) < ESP_MIN_FREE:
        raise RuntimeError('The EFI partition is nearly full, so the boot files do not fit. Use "Advanced" instead.')
    if hibernated(win):
        raise RuntimeError(MSG_FASTSTART)
    vol, low = ntfs_info(win)
    t = json.loads(sh('sfdisk', '-J', d['path']))['partitiontable']
    ss = t.get('sectorsize', 512)
    node = next((p for p in t['partitions'] if p['node'] == win), None)
    if node is None or vol > node['size'] * ss:
        raise RuntimeError('The partition table does not match Windows’ disk, so it was not touched.')
    a = MIB // ss
    start, end = node['start'], (node['start'] + node['size']) // a * a  # end: exclusive, 1 MiB aligned
    keep = -(-(low + WINDOWS_KEEP_FREE) // MIB) * MIB  # the smallest size Windows may be shrunk to

    def layout(g):
        m_start = (end - g * GIB // ss) // a * a
        if g * GIB < ALONGSIDE_MIN or (m_start - start) * ss < keep:
            return None
        return {'disk': d['path'], 'win': win, 'num': int(re.search(r'(\d+)$', win).group(1)), 'ss': ss, 'old_sectors': node['size'],
                'win_sectors': m_start - start, 'm_start': m_start, 'm_sectors': end - m_start, 'esp': d['esp'],
                'gib': g, 'used': low}
    top = (node['size'] * ss - keep) // GIB
    while top >= 1 and layout(top) is None:
        top -= 1
    if top < ALONGSIDE_MIN // GIB:
        raise RuntimeError(f'There is not enough room to share. MWX 7 needs {ALONGSIDE_MIN // GIB} GB and Windows must keep '
                           f'{WINDOWS_KEEP_FREE // GIB} GB free after shrinking, but only {max(top, 0)} GB can be taken. '
                           'Free some space in Windows first (Disk Cleanup, uninstall programs), restart and shut it down.')
    if gib is None:
        return {'min': ALONGSIDE_MIN // GIB, 'max': top, 'default': min(top, 60), 'volume': vol}
    lay = layout(gib) if gib <= top else None
    if lay is None:
        raise RuntimeError(f'MWX 7 cannot have {gib} GB there (between {ALONGSIDE_MIN // GIB} and {top} GB).')
    return lay


def alongside_apply(lay):
    """The only code that shrinks Windows. Order matters: the file system first (checked with a dry run), then the partition
    (never smaller than the file system), then the new partition in the freed gap. Stopping after any step leaves Windows
    working; every command's failure aborts."""
    disk, ss, win = lay['disk'], lay['ss'], lay['win']
    nb = lay['win_sectors'] * ss
    say('STEP', 'Checking Windows’ disk')
    sh('ntfsresize', '--no-action', '--size', str(nb), win)  # a test run that changes nothing: must pass before any write
    say('STEP', 'Making room: shrinking Windows')
    say('PROGRESS', 2)
    wr('ntfsresize', '--size', str(nb), win, input='y\n')

    def win_sectors():
        t = json.loads(sh('sfdisk', '-J', disk))['partitiontable']
        return next(p['size'] for p in t['partitions'] if p['node'] == win)
    try:
        wr('parted', '-s', disk, 'resizepart', str(lay['num']), f"{lay['m_start'] - 1}s")
    except RuntimeError:
        pass  # parted may ask for a confirmation it cannot get in a script; sfdisk below does the same without asking
    if not DRYRUN and win_sectors() != lay['win_sectors']:
        wr('sfdisk', '-q', '--no-reread', '-N', str(lay['num']), disk, input=f"size={lay['win_sectors']}\n")
        if win_sectors() != lay['win_sectors']:
            raise RuntimeError('Windows’ file system was shrunk but its partition could not be. Windows still works; nothing '
                               'else was changed.')
    wr('sfdisk', '-q', '--append', disk, input=f"start={lay['m_start']}, size={lay['m_sectors']}, type=L\n")


def alongside_partition(lay):
    """Returns (root partition, EFI partition, False): the EFI partition is Windows' own and is never formatted."""
    before = partitions_of(lay['disk'])
    alongside_apply(lay)
    if DRYRUN:
        return None, lay['esp'], False
    after = wait_partitions(lay['disk'], len(before) + 1)
    new = [p for p in after if p not in before]
    if len(new) != 1 or lay['esp'] not in after:
        raise RuntimeError('The new partition did not appear as expected.')
    return new[0], lay['esp'], False


def ensure_windows_entry(esp):
    """os-prober normally adds Windows to the boot menu; if it did not, chainload Windows' boot manager directly."""
    if re.search(r'menuentry\s+[\'"]Windows', open(TARGET + '/boot/grub/grub.cfg').read()):
        return
    write('etc/grub.d/40_custom', '#!/bin/sh\n[ -s /run/mwx7-grub-windows ] && [ -x /etc/grub.d/06_mwx7_windows ] && exit 0  # MWX 7: 06_mwx7_windows lists '
          'this Windows first\nexec tail -n +4 $0\n'
          'menuentry "Windows" --class windows --class os {\n  insmod part_gpt\n  insmod fat\n'
          f'  search --no-floppy --fs-uuid --set=root {uuid(esp)}\n  chainloader /EFI/Microsoft/Boot/bootmgfw.efi\n}}\n', 0o755)
    chroot('update-grub')


def next_start_mwx7(root=''):
    """The restart that ends a setup, a Repair or a Reset goes straight into MWX 7, not to Windows (the boot menu's default
    next to Windows, etc/grub.d/01_mwx7_safe): mwx7_next=mwx7 in GRUB's small file on the EFI partition. root is where
    the system is mounted ('' for the running one). Never fails: without it the menu simply shows its default."""
    if DRYRUN:
        say('DRYRUN', 'grub-editenv /boot/efi/EFI/MWX7/mwx7.env set mwx7_next=mwx7')
        return
    env = '/boot/efi/EFI/MWX7/mwx7.env'
    if not uefi() or not os.path.isdir(root + '/boot/efi/EFI/MWX7'):
        return
    run = ['chroot', root] if root else []
    try:
        if not os.path.exists(root + env):
            subprocess.run(run + ['grub-editenv', env, 'create'], capture_output=True, timeout=30)
        subprocess.run(run + ['grub-editenv', env, 'set', 'mwx7_next=mwx7'], capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        pass


def plan(mode, disk, gib=None):
    """The exact list of what a copy will change, for the confirmation page. Writes nothing."""
    d = disk_info(disk)
    name = f"{d['model'] or 'Disk'} ({gbs(d['size'])}, {d['name']})"
    if d['live'] or not d['big_enough']:
        raise RuntimeError('That disk cannot be used.')
    if mode == 'erase':
        lines = [f'EVERYTHING on {name} will be deleted and cannot be brought back:']
        lines += [f"    {p['path']}: {p['label'] or p['kind']}, {gbs(p['size'])}" for p in d['parts']] or ['    (nothing is on it)']
        lines += ['MWX 7 will be installed on the whole disk (a 512 MB EFI partition and the system partition).']
    elif mode == 'free':
        if not d['can_free']:
            raise RuntimeError('There is not enough free space on that disk.')
        lines = [f"MWX 7 will use the free space on {name} ({gbs(d['free'])} available).",
                 'Nothing that is on the disk now is changed or deleted.',
                 'New partitions are added in that space' + ('' if d['esp'] else ' (including a 512 MB EFI partition)') + '.']
    elif mode == 'alongside':
        lay = alongside_check(d, gib)
        sysname = next(s['name'] for s in d['systems'] if s['kind'] == 'windows')
        lines = [f"{sysname} on {name} will be SHRUNK from {gbs(lay['old_sectors'] * lay['ss'])} to "
                 f"{gbs(lay['win_sectors'] * lay['ss'])} ({lay['win']}). Its files and programs stay; it keeps at least "
                 f"{WINDOWS_KEEP_FREE // GIB} GB free.",
                 f"A new {gbs(lay['m_sectors'] * lay['ss'])} partition for MWX 7 will be created in the freed space and "
                 'formatted (it is empty now).',
                 f"The existing EFI partition ({lay['esp']}) is reused and NOT formatted: MWX 7's boot files are added "
                 'to it (folders EFI/MWX7 and EFI/debian); Windows’ boot files are not changed.',
                 f'The boot menu will list MWX 7 and {sysname}.']
    else:
        raise RuntimeError('Unknown mode.')
    return {'ok': True, 'lines': lines + ['Nothing else on this PC is changed.']}


def partition(mode, disk):
    """Returns (root partition, EFI partition or None, whether the EFI partition is MWX 7's own)."""
    efi = uefi()
    before = partitions_of(disk)
    if mode == 'erase':
        for p in before:
            subprocess.run(['wipefs', '-a', '-q', p])
        sh('wipefs', '-a', '-q', disk)
        boot = 'size=512MiB, type=U, name="EFI"' if efi else f'size=1MiB, type={BIOS_BOOT_TYPE}, name="BIOS boot"'
        sh('sfdisk', '-q', '--wipe', 'always', '--wipe-partitions', 'always', disk,
           input=f'label: gpt\n{boot}\ntype=L, name="MWX 7"\n')
        expected = 2
    else:
        start, sectors, ss = free_space(disk)
        if sectors * ss < MIN_SIZE:
            raise RuntimeError('There is not enough free space on this disk any more.')
        gpt = json.loads(sh('sfdisk', '-J', disk))['partitiontable']['label'] == 'gpt'
        lines, pos = [], start
        has_esp = any(t in (ESP_TYPE, '0xef') for t in before.values())
        has_bios = any(t == BIOS_BOOT_TYPE for t in before.values())
        if efi and not has_esp:
            n = 512 * 1024 * 1024 // ss
            lines.append(f'start={pos}, size={n}, type=U'); pos += n
        if not efi and gpt and not has_bios:
            n = 1024 * 1024 // ss
            lines.append(f'start={pos}, size={n}, type={BIOS_BOOT_TYPE}'); pos += n
        lines.append(f'start={pos}, size={start + sectors - pos}, type=L')
        sh('sfdisk', '-q', '--append', disk, input='\n'.join(lines) + '\n')
        expected = len(before) + len(lines)
    after = wait_partitions(disk, expected)
    new = [p for p in after if p not in before] if mode == 'free' else list(after)
    root = next(p for p in reversed(new) if after[p] not in (ESP_TYPE, '0xef', BIOS_BOOT_TYPE))
    esp = next((p for p in new if after[p] in (ESP_TYPE, '0xef')), None)
    own_esp = esp is not None
    if efi and esp is None:
        esp = next(p for p, t in after.items() if t in (ESP_TYPE, '0xef'))
    return root, esp, own_esp


def mount_target(root, esp):
    os.makedirs(TARGET, exist_ok=True)
    sh('mount', root, TARGET)
    for sub, _ in SUBVOLS:
        sh('btrfs', '-q', 'subvolume', 'create', f'{TARGET}/{sub}')
    sh('umount', TARGET)
    for sub, where in SUBVOLS:
        path = os.path.join(TARGET, where)
        os.makedirs(path, exist_ok=True)
        sh('mount', '-o', f'subvol=/{sub},{MOUNT_OPTS}', root, path)
    if esp:
        os.makedirs(TARGET + '/boot/efi', exist_ok=True)
        sh('mount', '-o', 'umask=0077', esp, TARGET + '/boot/efi')


def bind_system():
    for d in ('dev', 'proc', 'sys'):
        sh('mount', '--rbind', '/' + d, f'{TARGET}/{d}')
        sh('mount', '--make-rslave', f'{TARGET}/{d}')
    sh('mount', '-t', 'tmpfs', 'tmpfs', TARGET + '/run')
    os.makedirs(TARGET + '/run/udev', exist_ok=True)
    sh('mount', '--bind', '/run/udev', TARGET + '/run/udev')


def unmount_all():
    subprocess.run(['sync'])
    if os.path.ismount(TARGET):
        subprocess.run(['umount', '-R', TARGET])
    if os.path.ismount(TARGET):  # something still busy: detach it so the restart can't hang on it
        subprocess.run(['umount', '-R', '-l', TARGET])


def uuid(dev):
    return sh('blkid', '-s', 'UUID', '-o', 'value', dev).strip()


def copy(mode, disk, gib=None):
    if mode not in ('erase', 'free', 'alongside'):
        raise SystemExit('mode must be erase, free or alongside')
    if DRYRUN and mode != 'alongside':
        raise SystemExit('MWX7_INSTALL_DRYRUN only covers "alongside"')
    info = disk_info(disk)
    if info['live'] or not info['big_enough'] or (mode == 'free' and not info['can_free']):
        raise SystemExit('That disk cannot be used.')
    unmount_all()
    release(disk)
    lay = alongside_check(info, gib) if mode == 'alongside' else None  # every check, before the first write
    say('STEP', 'Preparing the disk')
    say('PROGRESS', 1)
    root, esp, own_esp = alongside_partition(lay) if lay else partition(mode, disk)
    if DRYRUN:
        if nvidia.gpu_present():
            say('DRYRUN', 'chroot TARGET: install the NVIDIA driver (apt-get install ' + ' '.join(nvidia.PACKAGES) + ')')
        say('STEP', 'Dry run: nothing was changed')
        return
    sh('mkfs.btrfs', '-q', '-f', '-L', 'MWX7', root)
    if esp and own_esp:
        sh('mkfs.vfat', '-F', '32', '-n', 'EFI', esp)
    mount_target(root, esp)
    say('PROGRESS', 3)

    # The system itself: unpacked straight from the ISO on every processor core, the slow part (~1-3 minutes).
    say('STEP', 'Copying MWX 7')
    p = subprocess.Popen(['unsquashfs', '-f', '-d', TARGET, '-p', str(os.cpu_count() or 2), '-percentage', SQUASHFS],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in p.stdout:
        if line.strip().isdigit():
            say('PROGRESS', 3 + int(line) * 72 // 100)
    if p.wait() != 0:
        raise RuntimeError('Copying the system failed (the ISO file may be damaged; downloading it again helps).')
    kver = os.listdir(TARGET + '/lib/modules')[0]
    shutil.copyfile(MEDIUM + '/live/vmlinuz', f'{TARGET}/boot/vmlinuz-{kver}')
    shutil.copyfile(MEDIUM + '/live/initrd.img', f'{TARGET}/boot/initrd.img-{kver}')

    say('STEP', 'Setting up MWX 7')
    r = uuid(root)
    fstab = ['# <file system> <mount point> <type> <options> <dump> <pass>']
    for sub, where in SUBVOLS:
        fstab.append(f'UUID={r} /{where} btrfs subvol=/{sub},{MOUNT_OPTS} 0 0')
    if esp:
        fstab.append(f'UUID={uuid(esp)} /boot/efi vfat umask=0077 0 1')
    write('etc/fstab', '\n'.join(fstab) + '\n')
    write('etc/machine-id', '')  # a new one on the first start
    for f in ('var/lib/dbus/machine-id',):
        if os.path.lexists(os.path.join(TARGET, f)):
            os.unlink(os.path.join(TARGET, f))
    # ISO-only pieces: the setup's passwordless sudo, its session and the advanced installer.
    for f in ('etc/sudoers.d/mwx7-live', 'usr/local/bin/mwx7-install', 'usr/local/bin/mwx7-oobe-session'):
        if os.path.lexists(os.path.join(TARGET, f)):
            os.unlink(os.path.join(TARGET, f))
    for d in ('etc/calamares', 'usr/lib/calamares'):
        shutil.rmtree(os.path.join(TARGET, d), ignore_errors=True)
    write('etc/mwx7/installed', 'Installed by the MWX 7 first-start setup.\n')
    write('etc/default/grub', GRUB_DEFAULTS)
    write('etc/greetd/config.toml', greetd_config(None))
    bind_system()
    say('PROGRESS', 77)
    # live-boot and the advanced installer only make sense on the ISO. Removing live-boot also rebuilds the start-up
    # files (initramfs) for this PC.
    chroot('apt-get', 'purge', '-y', '-qq', '--autoremove', '-o', 'Dpkg::Use-Pty=0', 'live-boot',
           'live-boot-initramfs-tools', 'calamares', 'qt6-wayland', 'qml6-module-qtquick', 'qml6-module-qtquick-window',
           timeout=900)
    say('PROGRESS', 90)
    nvidia_driver()

    say('STEP', 'Installing the boot menu')
    if uefi():
        extra = ['--force-extra-removable'] if own_esp else []  # never replace another system's fallback loader
        cmd = ['grub-install', '--target=x86_64-efi', '--efi-directory=/boot/efi', '--bootloader-id=MWX7', '--uefi-secure-boot']
        try:
            chroot(*cmd, *extra)
        except RuntimeError:
            if not own_esp:
                raise
            # Some firmware refuses new boot entries (efibootmgr fails). On our own EFI partition the removable-media path
            # (EFI/BOOT/BOOTX64.EFI, which every UEFI PC tries) still boots; the PC just has no named entry.
            chroot(*cmd, '--force-extra-removable', '--no-nvram')
        # Debian's signed GRUB (the one Secure Boot accepts) reads its first config from /EFI/debian, whatever folder it
        # was installed to.
        stub = f'{TARGET}/boot/efi/EFI/MWX7/grub.cfg'
        for folder in ('debian',) + (('BOOT',) if own_esp else ()):
            os.makedirs(f'{TARGET}/boot/efi/EFI/{folder}', exist_ok=True)
            shutil.copyfile(stub, f'{TARGET}/boot/efi/EFI/{folder}/grub.cfg')
    else:
        chroot('grub-install', '--target=i386-pc', disk)
    chroot('update-grub')
    # "Use the free space" next to an existing Windows (its EFI partition is reused) needs the same safety net as "alongside": the boot
    # menu must offer Windows even when os-prober did not find it.
    if mode == 'alongside' or (mode == 'free' and esp and not own_esp and
                               os.path.exists(f'{TARGET}/boot/efi/EFI/Microsoft/Boot/bootmgfw.efi')):
        ensure_windows_entry(esp)
    # Next to Windows the PC's hardware clock holds local time (Windows' way). MWX 7 reads it the same way, else it took
    # it for UTC and showed the time 2 hours ahead in Bucharest (real PC, Dec 2026). Windows itself is not changed.
    if os.path.exists(f'{TARGET}/boot/efi/EFI/Microsoft/Boot/bootmgfw.efi'):
        write('etc/adjtime', ADJTIME_LOCAL)
    next_start_mwx7(TARGET)
    say('STEP', 'Keeping a recovery copy')
    store_install_medium(root)
    with open(STATE + '/state.json', 'w') as f:
        json.dump({'disk': disk, 'root': root, 'esp': esp}, f)
    say('PROGRESS', 100)
    say('STEP', 'Done')


def nvidia_driver():
    """An NVIDIA card works without any manual step: its driver goes into the new system now. Never fails the setup: without
    internet (or when apt fails) a flag makes mwx7-nvidia-firstboot.service retry in the background at the first start."""
    if not nvidia.gpu_present():
        return
    if nvidia.secure_boot_on():
        # With Secure Boot on, a driver built on this PC only loads after a key is enrolled at a firmware screen at
        # restart. No surprise screens: the built-in driver stays, and Settings -> Display explains the choice.
        say('STEP', 'NVIDIA card: the built-in driver is used (Secure Boot is on)')
        return
    flag = os.path.join(TARGET, nvidia.FLAG)

    def later():
        os.makedirs(os.path.dirname(flag), exist_ok=True)
        open(flag, 'w').close()
    if not nvidia.online():
        say('STEP', 'No internet: the NVIDIA driver follows at the first start')
        return later()
    try:
        nvidia.install(TARGET, lambda text: say('STEP', text))
    except Exception as e:  # anything at all: a graphics driver must never cost the person their installed system
        say('STEP', 'The NVIDIA driver follows at the first start')
        print('NVIDIA driver:', e, file=sys.stderr, flush=True)
        return later()
    if os.path.exists(os.path.join(TARGET, nvidia.MOK_FLAG)):
        say('NOTE', nvidia.MOK_STEPS)  # the setup's last page shows it


FIRSTBOOT_SUDOERS = ('# MWX 7 first start after a reset: the setup runs as this user and needs root for its own steps only.\n'
                     'mwx ALL=(root) NOPASSWD: /usr/bin/python3 /usr/share/mwx7/oobe/install.py *\n')


# ---- The recovery copy (Settings -> Repair MWX 7 / Reset to factory, and "Repair MWX 7" in the boot menu) ---------
# The btrfs subvolume @recovery (never mounted while MWX 7 runs, never touched by Repair or Reset) holds the ISO this PC
# was set up from, plus the exact package files of everything that has changed since (updates, apps added). Together
# they rebuild this PC's current version without downloading anything. An apt hook keeps the packages in step.
GITHUB = 'https://github.com/cosminflrn/MWX7/releases'
RELEASES = 'https://api.github.com/repos/cosminflrn/MWX7/releases'
KEYRING = '/usr/share/keyrings/mwx7-updates.gpg'
REC = STATE + '/recovery'  # where @recovery is mounted while it is used
# Repair (keep everything): this PC's accounts, logon, network, language, keyboard and time zone come along whole...
KEEP = ('etc/passwd', 'etc/shadow', 'etc/group', 'etc/gshadow', 'etc/subuid', 'etc/subgid', 'etc/greetd/config.toml',
        'etc/hostname', 'etc/hosts', 'etc/default/locale', 'etc/default/keyboard', 'etc/timezone', 'etc/localtime',
        'etc/machine-id', 'etc/NetworkManager/system-connections', 'etc/sudoers.d', 'var/lib/AccountsService',
        'var/lib/flatpak', 'var/lib/bluetooth')
# ...and from these, whatever the new system doesn't have (apps put in /opt or /usr/local, extra app sources).
ADD = ('opt', 'usr/local', 'etc/apt/sources.list.d', 'etc/apt/keyrings', 'etc/apt/trusted.gpg.d', 'usr/share/keyrings')


def root_device():
    source = sh('findmnt', '-no', 'SOURCE', '/').strip()  # /dev/sda2[/@]
    if sh('findmnt', '-no', 'FSTYPE', '/').strip() != 'btrfs' or not source.endswith('[/@]'):
        raise RuntimeError('This needs the disk layout MWX 7 sets up.')
    return source.split('[')[0]


class Recovery:
    """@recovery mounted for the duration of a with-block (created on first use)."""
    def __init__(self, root):
        self.root = root

    def __enter__(self):
        top = STATE + '/rtop'
        os.makedirs(top, exist_ok=True)
        sh('mount', '-o', 'subvolid=5', self.root, top)
        try:
            if not os.path.isdir(top + '/@recovery'):
                sh('btrfs', '-q', 'subvolume', 'create', top + '/@recovery')
        finally:
            sh('umount', top)
        os.makedirs(REC, exist_ok=True)
        if not os.path.ismount(REC):
            sh('mount', '-o', f'subvol=@recovery,{MOUNT_OPTS}', self.root, REC)
        os.makedirs(REC + '/debs', exist_ok=True)
        return REC

    def __exit__(self, *_exc):
        subprocess.run(['umount', REC], capture_output=True)


def iso_manifest(iso_path):
    """{package: version} of the system inside an ISO, read from its dpkg database without unpacking it."""
    mnt = STATE + '/iso-m'
    os.makedirs(mnt, exist_ok=True)
    sh('mount', '-o', 'loop,ro', iso_path, mnt)
    try:
        status = sh('unsquashfs', '-cat', mnt + '/live/filesystem.squashfs', 'var/lib/dpkg/status')
    finally:
        subprocess.run(['umount', mnt])
    out, pkg = {}, None
    for line in status.splitlines():
        if line.startswith('Package: '):
            pkg = line[9:].strip()
        elif line.startswith('Status: ') and not line.endswith(' installed'):
            pkg = None
        elif line.startswith('Version: ') and pkg:
            out[pkg] = line[9:].strip()
    return out


def deb_name(pkg, version, arch):
    return f"{pkg}_{version.replace(':', '%3a')}_{arch}.deb"


def recovery_sync(fetch):
    """The packages that differ from the ISO, at the versions installed now. Run after every package change (apt
    hook); fetch: also download what apt's cache no longer has (needs internet; never during a dpkg run)."""
    with Recovery(root_device()) as rec:
        if not os.path.exists(rec + '/manifest.json'):
            return
        base = json.load(open(rec + '/manifest.json'))
        want = {}
        for line in sh('dpkg-query', '-W', '-f', '${db:Status-Abbrev} ${Package} ${Version} ${Architecture}\n').splitlines():
            st, pkg, ver, arch = line.split()
            if st.startswith('ii') and base.get(pkg) != ver:
                want[deb_name(pkg, ver, arch)] = (pkg, ver)
        have = set(os.listdir(rec + '/debs'))
        for name in have - set(want) - {'Packages'}:
            os.unlink(f'{rec}/debs/{name}')
        missing = []
        for name, (pkg, ver) in want.items():
            if name in have:
                continue
            cached = f'/var/cache/apt/archives/{name}'
            if os.path.exists(cached):
                sh('cp', '--reflink=auto', cached, f'{rec}/debs/{name}')
            else:
                missing.append((name, pkg, ver))
        if fetch:
            for name, pkg, ver in missing:
                subprocess.run(['apt-get', 'download', '-q', f'{pkg}={ver}'], cwd=rec + '/debs', capture_output=True)
        with open(rec + '/debs/Packages', 'w') as f:
            subprocess.run(['apt-ftparchive', 'packages', '.'], cwd=rec + '/debs', stdout=f, check=True)
        n = len([d for d in os.listdir(rec + '/debs') if d.endswith('.deb')])
        try:
            version = open('/usr/share/mwx7/version').read().strip()
        except OSError:  # a damaged system must still be able to record what the recovery copy holds
            version = ''
        state = {'version': version, 'packages': n, 'missing': len(want) - n}
        # Settings reads this copy (it can't look inside @recovery) to say whether Repair and Reset are ready.
        os.makedirs('/var/lib/mwx7', exist_ok=True)
        for path in (rec + '/state.json', '/var/lib/mwx7/recovery.json'):
            with open(path, 'w') as f:
                json.dump(state, f)


def fetch_iso(dest):
    """The newest MWX 7 ISO from GitHub into dest, for PCs set up before the recovery copy existed. Resumes a broken
    download and checks the ISO's signature (the update channel's key) or, for ISOs published before signing, its
    checksum."""
    import hashlib
    import urllib.error
    import urllib.request
    try:
        latest = json.load(urllib.request.urlopen(GITHUB + '/latest/download/latest.json', timeout=30))
        name = latest['iso']
        url = f'{GITHUB}/latest/download/{name}'
    except (OSError, ValueError, KeyError):
        req = urllib.request.Request(RELEASES + '?per_page=20', headers={'Accept': 'application/vnd.github+json'})
        rels = json.load(urllib.request.urlopen(req, timeout=30))
        name, url = next((a['name'], a['browser_download_url']) for r in rels for a in r.get('assets', [])
                         if a['name'].endswith('.iso'))
    part = dest + '.part'
    while True:
        done = os.path.getsize(part) if os.path.exists(part) else 0
        req = urllib.request.Request(url, headers={'Range': f'bytes={done}-'} if done else {})
        try:
            r = urllib.request.urlopen(req, timeout=60)
        except urllib.error.HTTPError as e:
            if e.code == 416 and done:
                break  # an earlier try already got all of it: only the check below is left
            raise
        with r:
            if done and r.status != 206:
                done = 0  # the server ignored the resume: start over
            total = done + int(r.headers.get('Content-Length') or 0)
            with open(part, 'ab' if done else 'wb') as out:
                while True:
                    block = r.read(1 << 20)
                    if not block:
                        break
                    out.write(block)
                    done += len(block)
                    if total:
                        say('PROGRESS', done * 100 // total)
        if not total or done >= total:
            break
    sig = None
    try:
        sig = urllib.request.urlopen(url + '.sig', timeout=30).read()
    except OSError:
        pass
    if sig:
        with open(part + '.sig', 'wb') as f:
            f.write(sig)
        if not shutil.which('gpgv'):
            # Debian 13's apt checks signatures with sqv, so gpgv may be missing on PCs set up before it was a
            # dependency; it is tiny and comes from the same repository.
            subprocess.run(['apt-get', 'install', '-y', '-q', 'gpgv'], capture_output=True,
                           env=dict(os.environ, DEBIAN_FRONTEND='noninteractive'))
        ok = subprocess.run(['gpgv', '--keyring', KEYRING, part + '.sig', part], capture_output=True).returncode == 0
        os.unlink(part + '.sig')
    else:
        want = urllib.request.urlopen(url + '.sha256', timeout=30).read().decode().split()[0].lower()
        h = hashlib.sha256()
        with open(part, 'rb') as f:
            for block in iter(lambda: f.read(1 << 20), b''):
                h.update(block)
        ok = h.hexdigest() == want
    if not ok:
        os.unlink(part)
        raise RuntimeError('The downloaded MWX 7 was damaged or not genuine. Try again.')
    os.replace(part, dest)


def recovery_prepare():
    """Makes sure the recovery copy is complete: the ISO (downloaded once if this PC never had it) and its packages."""
    with Recovery(root_device()) as rec:
        if not os.path.exists(rec + '/manifest.json'):
            say('STEP', 'Downloading MWX 7 for the recovery copy')
            if not os.path.exists(rec + '/mwx7.iso'):
                fetch_iso(rec + '/mwx7.iso')
            with open(rec + '/manifest.json', 'w') as f:
                json.dump(iso_manifest(rec + '/mwx7.iso'), f)
    say('STEP', 'Copying the packages of this version')
    recovery_sync(fetch=True)


def iso_size(dev):
    """The ISO's own length, read from its volume descriptor. On a USB stick the medium is the whole stick (live-boot
    mounts the disk itself), so the device size would copy every byte of a 64 GB stick instead of the 1.2 GB ISO."""
    sizes = []
    with open(dev, 'rb') as f:
        # The image's GPT (xorriso writes one) puts its backup header in the image's last sector: that end includes the
        # EFI partition appended after the ISO 9660 volume, so the copy is the whole, byte-identical ISO file.
        f.seek(512)
        gpt = f.read(512)
        if gpt[:8] == b'EFI PART':
            sizes.append((int.from_bytes(gpt[32:40], 'little') + 1) * 512)
        f.seek(16 * 2048)
        pvd = f.read(2048)
        if pvd[1:6] == b'CD001':
            sizes.append(int.from_bytes(pvd[80:84], 'little') * (int.from_bytes(pvd[128:130], 'little') or 2048))
    sizes = [n for n in sizes if 0 < n <= 16 << 30]
    if sizes:
        return max(sizes)
    return int(sh('blockdev', '--getsize64', dev)) if dev.startswith('/dev/') else os.path.getsize(dev)


def store_install_medium(root):
    """At setup: the ISO MWX 7 was installed from becomes the recovery copy (no download ever needed)."""
    dev = sh('findmnt', '-no', 'SOURCE', MEDIUM).strip()
    if not dev:
        return
    with Recovery(root) as rec:
        size = iso_size(dev)
        done, shown = 0, -1
        with open(dev, 'rb') as src, open(rec + '/mwx7.iso.part', 'wb') as out:
            left = size
            while left > 0:
                block = src.read(min(4 << 20, left))
                if not block:
                    break
                out.write(block)
                left -= len(block)
                done += len(block)
                mb = done >> 20
                if mb // 50 != shown:  # a step that takes minutes must show it is moving
                    shown = mb // 50
                    say('STEP', f'Keeping a recovery copy ({mb:,} of {size >> 20:,} MB)')
        os.replace(rec + '/mwx7.iso.part', rec + '/mwx7.iso')
        with open(rec + '/manifest.json', 'w') as f:
            json.dump(iso_manifest(rec + '/mwx7.iso'), f)
    write('var/lib/mwx7/recovery.json', json.dumps({'packages': 0, 'missing': 0}) + '\n')


def keep_everything(old, new):
    """Repair: the rebuilt system gets the old one's accounts and settings; the homes (with every app's settings)
    are untouched. Only MWX 7's and Debian's own files come back new: that is what repairs a broken system."""
    def cp(src, dst):
        sh('cp', '-a', '--reflink=auto', src, dst)
    for rel in KEEP:
        src, dst = f'{old}/{rel}', f'{new}/{rel}'
        if not os.path.lexists(src):
            continue
        if os.path.isdir(dst) and not os.path.islink(dst):
            shutil.rmtree(dst)
        elif os.path.lexists(dst):
            os.unlink(dst)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        cp(src, dst)
    for rel in ADD:
        if os.path.isdir(f'{old}/{rel}'):
            for name in os.listdir(f'{old}/{rel}'):
                if not os.path.lexists(f'{new}/{rel}/{name}'):
                    os.makedirs(f'{new}/{rel}', exist_ok=True)
                    cp(f'{old}/{rel}/{name}', f'{new}/{rel}/{name}')


def reinstall(keep):
    """Settings -> Repair MWX 7 (keep) / Reset to factory, or the boot menu's Repair: MWX 7 rebuilt from the recovery
    copy at the version this PC runs, no download. The new system is unpacked beside the old one; the swap happens
    only once it is complete, and anything failing before that leaves the PC as it was."""
    global TARGET
    root = root_device()
    top, iso = STATE + '/top', STATE + '/iso'
    for d in (top, iso):
        os.makedirs(d, exist_ok=True)
    # The person only asks for Repair or Reset: a recovery copy that is missing is completed first (needs internet). One
    # that holds the ISO is used as it is, offline: the copy's own state decides (/var/lib/mwx7 may be what is broken);
    # package files it lacks only mean those packages come back at the ISO's version.
    with Recovery(root) as rec:
        complete = os.path.exists(rec + '/mwx7.iso') and os.path.exists(rec + '/manifest.json')
        try:
            missing = json.load(open(rec + '/state.json')).get('missing', 0)
        except (OSError, ValueError):
            missing = 0
    if not complete:
        recovery_prepare()
    elif missing:
        try:
            recovery_prepare()
        except (RuntimeError, OSError):
            pass  # offline: go on with what the copy has
    with Recovery(root) as rec:
        if not os.path.exists(rec + '/manifest.json'):
            raise RuntimeError('MWX 7 could not be downloaded for this. Connect to the internet and try again.')
        sh('mount', '-o', 'subvolid=5', root, top)
        new, swapped = top + '/@new', False
        try:
            for old in ('@new', '@old', '@home-old', '@log-old', '@cache-old', '@factory'):
                if os.path.isdir(f'{top}/{old}'):
                    subprocess.run(['btrfs', 'property', 'set', '-ts', f'{top}/{old}', 'ro', 'false'], capture_output=True)
                    sh('btrfs', '-q', 'subvolume', 'delete', f'{top}/{old}')
            free = shutil.disk_usage(top).free
            if free < 5 << 30:
                raise RuntimeError(f'This needs about 5 GB free on the disk; there are {free / (1 << 30):.1f} GB.')
            say('STEP', 'Unpacking MWX 7')
            sh('mount', '-o', 'loop,ro', rec + '/mwx7.iso', iso)
            try:
                sh('btrfs', '-q', 'subvolume', 'create', new)
                p = subprocess.Popen(['unsquashfs', '-f', '-d', new, '-p', str(os.cpu_count() or 2), '-percentage',
                                      iso + '/live/filesystem.squashfs'], stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True)
                for line in p.stdout:
                    if line.strip().isdigit():
                        say('PROGRESS', int(line) * 50 // 100)
                if p.wait() != 0:
                    raise RuntimeError('Unpacking MWX 7 failed.')
                kver = os.listdir(new + '/lib/modules')[0]
                shutil.copyfile(iso + '/live/vmlinuz', f'{new}/boot/vmlinuz-{kver}')
                shutil.copyfile(iso + '/live/initrd.img', f'{new}/boot/initrd.img-{kver}')
            finally:
                subprocess.run(['umount', iso])
            # The swap comes first so everything below runs where the system will live (the boot menu records the
            # subvolume's name); a failure below swaps back.
            os.rename(f'{top}/@', f'{top}/@old')
            os.rename(new, f'{top}/@')
            swapped = True
            TARGET = STATE + '/target'
            os.makedirs(TARGET, exist_ok=True)
            sh('mount', '-o', f'subvol=@,{MOUNT_OPTS}', root, TARGET)
            old = top + '/@old'
            say('STEP', 'Setting up MWX 7')
            say('PROGRESS', 52)
            shutil.copyfile(old + '/etc/fstab', TARGET + '/etc/fstab')  # same disk, same subvolumes
            for f in ('etc/sudoers.d/mwx7-live', 'usr/local/bin/mwx7-install', 'usr/local/bin/mwx7-oobe-session',
                      'var/lib/dbus/machine-id'):
                if os.path.lexists(os.path.join(TARGET, f)):
                    os.unlink(os.path.join(TARGET, f))
            for d in ('etc/calamares', 'usr/lib/calamares'):
                shutil.rmtree(os.path.join(TARGET, d), ignore_errors=True)
            write('etc/machine-id', '')
            write('etc/mwx7/installed', 'Installed by MWX 7 (repair or reset).\n')
            write('etc/default/grub', GRUB_DEFAULTS)
            if keep:
                keep_everything(old, TARGET)
            else:
                # Absolutely clean: the first-start setup runs (it offers the newest version) as the ISO's setup user.
                write('etc/mwx7/firstboot', 'Start into the first-start setup.\n')
                write('etc/sudoers.d/mwx7-firstboot', FIRSTBOOT_SUDOERS, 0o440)
                write('etc/greetd/config.toml', greetd_config(None, firstboot=True))
            bind_system()
            os.makedirs(TARGET + '/recovery', exist_ok=True)
            sh('mount', '--bind', rec, TARGET + '/recovery')
            if os.path.ismount('/boot/efi'):
                os.makedirs(TARGET + '/boot/efi', exist_ok=True)
                sh('mount', '--bind', '/boot/efi', TARGET + '/boot/efi')
            env = dict(os.environ, DEBIAN_FRONTEND='noninteractive')
            chroot('apt-get', 'purge', '-y', '-qq', '-o', 'Dpkg::Use-Pty=0', 'live-boot', 'live-boot-initramfs-tools',
                   'calamares', 'qt6-wayland', 'qml6-module-qtquick', 'qml6-module-qtquick-window')
            say('PROGRESS', 60)
            # This PC's versions, from the recovery copy only (no internet): updated packages always; for Repair also
            # the apps added since setup.
            say('STEP', 'Bringing MWX 7 to this PC\'s version')
            base = json.load(open(rec + '/manifest.json'))
            wanted = []
            for line in open(rec + '/debs/Packages').read().split('\n\n'):
                m = dict(re.findall(r'^(Package|Version): (.*)$', line, re.M))
                if m.get('Package') and (keep or m['Package'] in base):
                    wanted.append(f"{m['Package']}={m['Version']}")
            if wanted:
                src = TARGET + '/tmp/mwx7-recovery.list'
                write('tmp/mwx7-recovery.list', 'deb [trusted=yes] file:/recovery/debs ./\n')
                opts = ['-o', 'Dir::Etc::SourceList=/tmp/mwx7-recovery.list', '-o', 'Dir::Etc::SourceParts=-',
                        '-o', 'APT::Get::List-Cleanup=0', '-o', 'Dpkg::Use-Pty=0']
                chroot('apt-get', *opts, 'update', '-q')
                r = subprocess.run(['chroot', TARGET, 'apt-get', *opts, 'install', '-y', '-q', '--allow-downgrades',
                                    '-o', 'Dpkg::Options::=--force-confold', *wanted], capture_output=True, text=True,
                                   env=env, stdin=subprocess.DEVNULL)
                if r.returncode != 0:
                    raise RuntimeError('Installing this PC\'s version failed: ' + (r.stdout + r.stderr).strip()[-300:])
                os.unlink(src)
            chroot('apt-get', 'autoremove', '--purge', '-y', '-qq', '-o', 'Dpkg::Use-Pty=0')
            say('PROGRESS', 88)
            say('STEP', 'Installing the boot menu')
            if uefi():
                chroot('grub-install', '--target=x86_64-efi', '--efi-directory=/boot/efi', '--bootloader-id=MWX7',
                       '--uefi-secure-boot')
                os.makedirs(f'{TARGET}/boot/efi/EFI/debian', exist_ok=True)
                shutil.copyfile(f'{TARGET}/boot/efi/EFI/MWX7/grub.cfg', f'{TARGET}/boot/efi/EFI/debian/grub.cfg')
            else:
                chroot('grub-install', '--target=i386-pc', '/dev/' + sh('lsblk', '-no', 'PKNAME', root).strip())
            chroot('update-grub')
            # A repaired system starts with a clean count (a Repair after failed starts must not be sent back by them).
            subprocess.run(['chroot', TARGET, '/usr/share/mwx7/bin/mwx7-bootcount', 'clear'], capture_output=True)
            next_start_mwx7(TARGET)
            unmount_all()
            if not keep:
                for sub in ('@home', '@log', '@cache'):
                    if os.path.isdir(f'{top}/{sub}'):
                        os.rename(f'{top}/{sub}', f'{top}/{sub}-old')
                    sh('btrfs', '-q', 'subvolume', 'create', f'{top}/{sub}')
            else:
                # Repair has no setup to delete the replaced system: a one-time job on the next start does.
                write_cleanup(top + '/@')
        except BaseException:
            unmount_all()
            if swapped:
                os.rename(f'{top}/@', f'{top}/@new')
                os.rename(f'{top}/@old', f'{top}/@')
            if os.path.isdir(new):
                subprocess.run(['btrfs', '-q', 'subvolume', 'delete', new], capture_output=True)
            raise
        finally:
            subprocess.run(['umount', top], capture_output=True)
    say('PROGRESS', 100)
    say('STEP', 'Restarting')
    subprocess.Popen(['systemctl', 'reboot'])


CLEANUP_UNIT = '''[Unit]
Description=MWX 7: delete the system replaced by Repair MWX 7

[Service]
Type=exec
ExecStart=/bin/sh -c 'd=$$(findmnt -no SOURCE / | cut -d[ -f1); mkdir -p /run/mwx7-cleanup && \\
  mount -o subvolid=5 "$$d" /run/mwx7-cleanup && { btrfs -q subvolume delete /run/mwx7-cleanup/@old || true; \\
  umount /run/mwx7-cleanup; }; rm -f /etc/systemd/system/multi-user.target.wants/mwx7-repair-cleanup.service \\
  /etc/systemd/system/mwx7-repair-cleanup.service'

[Install]
WantedBy=multi-user.target
'''


def write_cleanup(new):
    with open(f'{new}/etc/systemd/system/mwx7-repair-cleanup.service', 'w') as f:
        f.write(CLEANUP_UNIT)
    os.makedirs(f'{new}/etc/systemd/system/multi-user.target.wants', exist_ok=True)
    link = f'{new}/etc/systemd/system/multi-user.target.wants/mwx7-repair-cleanup.service'
    if not os.path.lexists(link):
        os.symlink('/etc/systemd/system/mwx7-repair-cleanup.service', link)


def update(action):
    """After a reset, before the setup's pages: "check" says what is new (NEWEST <version>, COUNT <n>), "install"
    installs it. The setup asks in between, so the person decides."""
    if action == 'check':
        say('STEP', 'Looking for updates')
        r = subprocess.run(['/usr/share/mwx7/bin/mwx7-update', 'check'], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError('No internet connection: updates can be installed later in Settings.')
        pkgs = dict(l.split()[:2] for l in r.stdout.splitlines() if len(l.split()) >= 2)
        if pkgs.get('mwx7-desktop'):
            say('NEWEST', pkgs['mwx7-desktop'])
        say('COUNT', len(pkgs))
        return
    say('STEP', 'Installing updates')
    p = subprocess.Popen(['/usr/share/mwx7/bin/mwx7-update', 'install'], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True)
    for line in p.stdout:
        if line.startswith(('Unpacking', 'Setting up')):
            say('STEP', line.strip()[:90])
    if p.wait() != 0:
        raise RuntimeError('Installing updates did not finish: try again later in Settings.')
    say('STEP', 'Updates installed')


GRUB_DEFAULTS = '''# MWX 7 boot menu settings. Run "sudo update-grub" after changing this file.
# The first entry (MWX 7); next to Windows, /etc/grub.d/01_mwx7_safe starts Windows unless MWX 7 restarted (it keeps
# that choice on the EFI partition: GRUB can't write to btrfs, "error: sparse file not allowed").
GRUB_DEFAULT=0
GRUB_TIMEOUT=1
GRUB_DISTRIBUTOR="MWX 7"
# loglevel=3 after "quiet" (which sets 4): only critical kernel messages may cover the splash. $mwx7_video is the
# screen mode measured at logon (video=..., GRUB fills it in at boot from MWX 7's file on the EFI partition).
GRUB_CMDLINE_LINUX_DEFAULT="quiet splash loglevel=3 vt.global_cursor_default=0 \\$mwx7_video"
GRUB_CMDLINE_LINUX=""
GRUB_DISABLE_OS_PROBER=false
GRUB_DISABLE_RECOVERY=true
# The menu in MWX 7's look. Hidden (straight into MWX 7; holding Esc during that one second shows it, with Repair MWX 7
# and the previous version) unless another system such as Windows is there to choose: then it shows for 5 seconds
# (mwx7-grub-names turns that on in GRUB's os-prober script).
GRUB_THEME=/usr/share/grub/themes/mwx7/theme.txt
# auto: the mode the PC's firmware already shows (normally the monitor's own resolution), so the monitor does not
# switch modes again and stay dark while the menu counts down.
GRUB_GFXMODE=auto
GRUB_GFXPAYLOAD_LINUX=keep
GRUB_TIMEOUT_STYLE=hidden
'''


def greetd_config(autologin_user, firstboot=False):
    """The MWX 7 logon screen; with automatic logon the desktop starts right after boot (Settings -> Account)."""
    if firstboot:
        return ('# Written by MWX 7: the first start after a reset runs the first-start setup.\n[terminal]\nvt = 1\n\n'
                '[default_session]\ncommand = "/usr/share/mwx7/oobe/oobe-session --firstboot"\nuser = "mwx"\n')
    text = ('# Written by MWX 7 (first-start setup, Settings -> Account).\n[terminal]\nvt = 1\n\n'
            '[default_session]\ncommand = "/usr/local/bin/mwx7-greeter-session"\nuser = "_greetd"\n')
    if autologin_user:
        text += f'\n[initial_session]\ncommand = "/usr/local/bin/mwx7-session"\nuser = "{autologin_user}"\n'
    return text


# /etc/adjtime for a hardware clock in local time: drift, last adjust, last calibration, then LOCAL (see hwclock(8)).
ADJTIME_LOCAL = '0.0 0 0.0\n0\nLOCAL\n'


def write(rel, text, mode=0o644):
    path = os.path.join(TARGET, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        f.write(text)
    os.chmod(path, mode)


# ---- finish -----------------------------------------------------------------------------------------------------
def finish(answers_path, here=False):
    global TARGET
    if here:
        TARGET = '/'
    with open(answers_path) as f:
        a = json.load(f)
    os.unlink(answers_path)  # it may hold the password
    login, full = a['login'], a['fullname']
    if not login.isascii() or not login.replace('-', '').replace('_', '').isalnum() or login in ('root', 'mwx'):
        raise SystemExit('invalid user name')
    say('STEP', 'Creating your account')
    # The ISO's setup user (its mail spool never existed, which userdel reports but is harmless).
    # -f: after a reset the setup itself runs as mwx.
    subprocess.run(['chroot', TARGET, 'userdel', '-f', '-r', 'mwx'], capture_output=True)
    shutil.rmtree(TARGET + '/home/mwx', ignore_errors=True)
    groups = [g for g in GROUPS if subprocess.run(['chroot', TARGET, 'getent', 'group', g],
                                                  capture_output=True).returncode == 0]
    chroot('useradd', '-m', '-s', '/bin/bash', '-c', full, '-G', ','.join(groups), login)
    if a.get('password'):
        chroot('chpasswd', input=f"{login}:{a['password']}\n")
    else:
        chroot('passwd', '-d', login)  # no password: the logon screen lets this account straight in
    chroot('passwd', '-l', 'root')  # nobody logs in as root; administration goes through the person's account
    pic = a.get('picture')
    if pic and os.path.isfile(pic):
        os.makedirs(TARGET + '/var/lib/AccountsService/icons', exist_ok=True)
        shutil.copyfile(pic, f'{TARGET}/var/lib/AccountsService/icons/{login}')

    say('STEP', 'Applying your settings')
    lang = a.get('language') or 'en_US.UTF-8'
    write('etc/default/locale', f'LANG={lang}\n')
    layout, variant = a.get('layout') or 'us', a.get('variant') or ''
    write('etc/default/keyboard', f'XKBMODEL="pc105"\nXKBLAYOUT="{layout}"\nXKBVARIANT="{variant}"\nXKBOPTIONS=""\n'
                                  'BACKSPACE="guess"\n')
    # The desktop's keyboard: the chosen layout first, US English as the second (Windows key + Space switches).
    ini = open(TARGET + '/etc/mwx7/wayfire.ini').read()
    lay, var = (layout, variant) if layout == 'us' else (f'{layout},us', f'{variant},')
    ini = re.sub(r'^xkb_layout = .*$', f'xkb_layout = {lay}', ini, flags=re.M)
    ini = re.sub(r'^xkb_variant = .*$', f'xkb_variant = {var}', ini, flags=re.M)
    home = f'{TARGET}/home/{login}'
    write(f'home/{login}/.config/mwx7/wayfire.ini', ini)
    tz = a.get('timezone') or 'Europe/Bucharest'
    if os.path.exists(f'{TARGET}/usr/share/zoneinfo/{tz}'):
        target_tz = f'{TARGET}/etc/localtime'
        if os.path.lexists(target_tz):
            os.unlink(target_tz)
        os.symlink(f'/usr/share/zoneinfo/{tz}', target_tz)
        write('etc/timezone', tz + '\n')
    host = a.get('hostname') or 'mwx7'
    write('etc/hostname', host + '\n')
    hosts = [l for l in open(TARGET + '/etc/hosts').read().splitlines() if not l.startswith('127.0.1.1')]
    write('etc/hosts', '\n'.join(hosts + [f'127.0.1.1\t{host}']) + '\n')
    # Wi-Fi networks joined during the setup (after a reset they are already in place).
    for f in [] if here else glob.glob('/etc/NetworkManager/system-connections/*'):
        dst = TARGET + '/etc/NetworkManager/system-connections/' + os.path.basename(f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(f, dst)
        os.chmod(dst, 0o600)
    write('etc/greetd/config.toml', greetd_config(login if a.get('autologin') else None))
    chroot('chown', '-R', f'{login}:{login}', f'/home/{login}')
    os.chmod(home, 0o700)
    if here:
        finish_reset()
    else:
        unmount_all()
    say('PROGRESS', 100)
    say('STEP', 'Done')


def keep_previous():
    """The PC fell back to @previous (the version before the last update) and the person keeps it: @previous becomes @
    with the same swap as reinstall(), the system that failed to start is deleted, and the boot menu is rebuilt from the
    new @ (its kernels are the old ones). Takes effect at the next start; a failure swaps back."""
    global TARGET
    if not sh('findmnt', '-no', 'SOURCE', '/').strip().endswith('[/@previous]'):
        raise RuntimeError('This PC is not running the previous version.')
    root = root_device()
    top = STATE + '/top'
    TARGET = STATE + '/target'
    for d in (top, TARGET):
        os.makedirs(d, exist_ok=True)
    sh('mount', '-o', 'subvolid=5', root, top)
    swapped = False
    try:
        if not (os.path.isdir(top + '/@previous') and os.path.isdir(top + '/@')):
            raise RuntimeError('The previous version is no longer there.')
        if os.path.isdir(top + '/@failed'):
            sh('btrfs', '-q', 'subvolume', 'delete', top + '/@failed')
        os.rename(top + '/@', top + '/@failed')
        os.rename(top + '/@previous', top + '/@')
        swapped = True
        fstab = top + '/@/etc/fstab'
        text = open(fstab).read()
        with open(fstab + '.tmp', 'w') as f:  # mwx7-update made it start as @previous
            f.write(text.replace('subvol=/@previous,', 'subvol=/@,'))
        os.replace(fstab + '.tmp', fstab)
        sh('mount', '-o', f'subvol=@,{MOUNT_OPTS}', root, TARGET)
        bind_system()
        if os.path.ismount('/boot/efi'):
            os.makedirs(TARGET + '/boot/efi', exist_ok=True)
            sh('mount', '--bind', '/boot/efi', TARGET + '/boot/efi')
        chroot('update-grub')
        # The counter starts over: nothing is being checked until the next update.
        subprocess.run(['/usr/share/mwx7/bin/mwx7-bootcount', 'clear'], capture_output=True)
        unmount_all()
        subprocess.run(['btrfs', '-q', 'subvolume', 'delete', top + '/@failed'], capture_output=True)
    except BaseException:
        unmount_all()
        if swapped:
            os.rename(top + '/@', top + '/@previous')
            os.rename(top + '/@failed', top + '/@')
        raise
    finally:
        subprocess.run(['umount', top], capture_output=True)


def finish_reset():
    """End of the first start after a reset: back to the normal logon, the old system's leftovers deleted, restart."""
    for f in ('/etc/mwx7/firstboot', '/etc/sudoers.d/mwx7-firstboot'):
        if os.path.exists(f):
            os.unlink(f)
    root = sh('findmnt', '-no', 'SOURCE', '/').strip().split('[')[0]
    top = STATE + '/top'
    os.makedirs(top, exist_ok=True)
    sh('mount', '-o', 'subvolid=5', root, top)
    try:
        for old in ('@old', '@home-old', '@log-old', '@cache-old'):
            if os.path.isdir(f'{top}/{old}'):
                subprocess.run(['btrfs', '-q', 'subvolume', 'delete', f'{top}/{old}'], capture_output=True)
    finally:
        sh('umount', top)
    next_start_mwx7()
    # The setup's own user is gone now; the restart is scheduled here so the setup can still say it is done.
    subprocess.run(['systemd-run', '--on-active=7', '--', 'systemctl', 'reboot'], capture_output=True)


def ready():
    for tty in ('/dev/ttyS0', '/dev/console'):
        try:
            with open(tty, 'w') as f:
                f.write('\nMWX7-SETUP-READY\n')
            return
        except OSError:
            continue


def serial(text):
    """Progress markers for the automated tests, on the serial console (and the journal)."""
    print(text, flush=True)
    for tty in ('/dev/ttyS0', '/dev/console'):
        try:
            with open(tty, 'w') as f:
                f.write(f'\n{text}\n')
            return
        except OSError:
            continue


def autoinstall_disk():
    """The disk named by mwx7.autoinstall= on the kernel command line, or None."""
    for word in open('/proc/cmdline').read().split():
        if word.startswith('mwx7.autoinstall='):
            return word.split('=', 1)[1]
    return None


def autoinstall():
    """Test hook, so the whole install can run without a person. Honoured only when booted from the live ISO and only
    when the disk has no partition table and no signature at all: a typo or a stray option can never erase real data."""
    disk = autoinstall_disk()
    if not disk:
        return
    serial('MWX7-INSTALL-START ' + disk)
    try:
        if not os.path.isfile(SQUASHFS) or os.path.exists('/etc/mwx7/installed'):
            raise RuntimeError('not running from the live ISO')
        if not re.fullmatch(r'/dev/[A-Za-z0-9_/-]+', disk) or not os.path.exists(disk) \
                or not stat.S_ISBLK(os.stat(disk).st_mode):
            raise RuntimeError(f'{disk} is not a block device')
        if sh('lsblk', '-dno', 'TYPE', disk).strip() != 'disk':
            raise RuntimeError(f'{disk} is not a whole disk')
        if sh('lsblk', '-no', 'NAME', disk).split()[1:]:
            raise RuntimeError(f'{disk} has partitions: refusing to erase it')
        if sh('wipefs', '--no-act', '--parsable', disk).strip() or subprocess.run(['blkid', '-p', disk], capture_output=True).returncode != 2:
            raise RuntimeError(f'{disk} has a partition table or signatures: refusing to erase it')
        copy('erase', disk)
        fd, path = tempfile.mkstemp(prefix='mwx7-answers-', suffix='.json')
        with os.fdopen(fd, 'w') as f:
            json.dump({'fullname': 'Test', 'login': 'test', 'password': 'test', 'hostname': 'test-pc', 'language': 'en_US.UTF-8',
                       'layout': 'us', 'variant': '', 'timezone': 'UTC', 'picture': None}, f)
        finish(path)
    except (RuntimeError, StopIteration, OSError, SystemExit) as e:
        reason = ' '.join(str(e).split()) or type(e).__name__
        serial('MWX7-INSTALL-FAILED ' + reason)
        raise SystemExit(1)
    serial('MWX7-INSTALL-DONE')
    subprocess.run(['systemctl', 'poweroff'])


if __name__ == '__main__':
    cmd, args = (sys.argv[1] if len(sys.argv) > 1 else ''), sys.argv[2:]
    if os.geteuid() != 0 and cmd != 'survey':  # survey also works unprivileged (the setup's preview), minus free space
        raise SystemExit('run as root')
    try:
        if cmd == 'survey':
            survey()
        elif cmd == 'plan' and len(args) in (2, 3):
            print(json.dumps(plan(args[0], args[1], int(args[2]) if len(args) == 3 else None)))
        elif cmd == 'alongside' and len(args) == 1:
            print(json.dumps(alongside_check(disk_info(args[0]))))
        elif cmd == 'copy' and len(args) in (2, 3) and not os.path.exists('/etc/mwx7/installed'):  # never on an installed PC
            copy(args[0], args[1], int(args[2]) if len(args) == 3 else None)
        elif cmd == 'finish' and len(args) == 1:
            finish(args[0])
        elif cmd == 'finish' and args[1:] == ['--here'] and os.path.exists('/etc/mwx7/firstboot'):
            finish(args[0], here=True)
        elif cmd == 'recovery' and args in (['sync'], ['prepare']) and os.path.exists('/etc/mwx7/installed'):
            recovery_sync(fetch=False) if args == ['sync'] else recovery_prepare()
        elif cmd == 'reinstall' and args in (['keep'], ['clean']) and os.path.exists('/etc/mwx7/installed'):
            reinstall(args[0] == 'keep')
        elif cmd == 'keep-previous' and not args and os.path.exists('/etc/mwx7/installed'):
            keep_previous()
        elif cmd == 'update' and args in (['check'], ['install']) and os.path.exists('/etc/mwx7/firstboot'):
            update(args[0])
        elif cmd == 'ready':
            ready()
        elif cmd == 'autoinstall':
            autoinstall()
        else:
            raise SystemExit(__doc__)
    except (RuntimeError, StopIteration, OSError) as e:
        say('ERROR', str(e) or type(e).__name__)
        sys.exit(1)
