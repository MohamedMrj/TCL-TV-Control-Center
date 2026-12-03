# Recovery

1. `pwsh scripts/recovery/restore.ps1` lists journaled changes; `-All` or `-Id <id>` rolls them back.
2. Manual (no repo needed): `adb connect 192.168.1.209:5555`, then `adb shell pm list packages -d` to list disabled packages and `adb shell pm enable <package>` for each.
3. If the TV UI is unusable, ADB usually still works; reboot the TV and reconnect.
4. Last resort (user-initiated only, never by this toolkit): factory reset from the TV's own settings.

Baseline state records: `backups/state-*/` (records only; app data cannot be backed up without root).
