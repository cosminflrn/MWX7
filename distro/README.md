# Building MWX 7

- `desktop/`: the `mwx7-desktop` package (`build-deb.sh`): shell, apps, Settings, setup, boot menu (`overlay/`),
  Wayfire plugins. Dependencies: `desktop/debian/depends`.
- `../src/`: the web apps (Notepad, Paint…), built with `npx vite build` and shipped in the package.
- `build-iso.sh`: Debian minbase + the package, live ISO (BIOS, UEFI, Secure Boot) that boots into the setup.

```bash
npm ci && npx vite build
sudo ./distro/build-iso.sh        # distro/out/mwx7.iso
./distro/smoke-test.sh            # boot tests in QEMU
```
