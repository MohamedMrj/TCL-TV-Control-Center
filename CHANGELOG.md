# Changelog

## 2026-12-03
- Project scaffold, .gitignore, TASKS.md, CLAUDE.md created. Local git initialized.

## 2026-12-04
- Added scripts: connection/common.ps1 (identity-pinned adb wrapper + change journal), backup/snapshot.ps1, optimization/Set-TvPackageState.ps1 (journaled, protected-list, needs -Approved), recovery/restore.ps1, benchmarking/sample.ps1 (read-only playback sampler), diagnostics/audit.ps1.
- Baseline state record captured in backups/ (gitignored). Restore flow verified only for the "no changes" case; rollback of a real change is NOT yet tested.
