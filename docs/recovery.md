# If MWX 7 won't start

Your files are safe. Try in this order:

1. **Wait.** After an update that fails to start twice, the third start uses the previous version by itself.
2. **Repair** (keeps everything): hold **Esc** while the PC starts, choose **Repair MWX 7**, then **Repair, keeping my
   files**. Works offline, takes a few minutes.
3. **Reset to factory** (deletes everything): same menu, **Reset to factory**.
4. Nothing helps: start from the MWX 7 USB stick and set it up again; at the disk page keep what you need.

The menu also has **MWX 7 (previous version)**.

Internals: boot entries `etc/grub.d/42_mwx7`, `01_mwx7_safe`; boot state in `EFI/MWX7/mwx7.env`; Repair runs
`/boot/mwx7-recovery/mwx7-repair` from the `@recovery` subvolume.
