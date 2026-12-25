---
name: windows-disk-cleanup
description: >-
  Safe, privacy-respecting, tiered disk cleanup and system hygiene runbook for Windows 10/11
  developer workstations (including WSL2, Docker/Containers, Steam/GPU caches, and Downloads
  deduplication). Consult this skill whenever a user asks to free disk space, audit storage,
  clean caches, compact WSL2 ext4.vhdx, deduplicate Downloads/ZIPs, or diagnose RAM/CPU/SSD
  bloat on Windows. Enforces strict zero-deletion-before-approval and no-snooping rules.
---

# Windows Disk Cleanup & Workstation Hygiene

## 1. Mandatory Directives & Safety Contract

**Directive for AI Coding Agents (Antigravity, Claude Code, Codex, Cursor, Gemini CLI, etc.):**
Always read this skill **before** scanning drives or deleting files when a user asks to clean up a Windows workstation. Your goal is to reclaim maximum space with **zero risk of data loss** and **strict respect for user privacy**.

### Non-Negotiable Rules
1. **Zero Deletion Before Explicit Approval**: Phase 1 is **100% read-only**. Never delete, move, truncate, or modify any file, folder, or service until the user explicitly approves the presented plan (or explicitly instructs you to clean a specific tier/item).
2. **Strict Privacy / No-Snooping Policy**:
   - **Never** open, read, list deeply, or inspect the contents of personal folders (e.g., `Pictures`, `Videos`, `Documents`, personal chat exports, opaque/ambiguously named directories like `D:\t` or personal archives).
   - If an opaque user directory is unusually large, report **only its top-level path and total size** as an informational note so the user can decide on their own.
   - Never fabricate or offer to scan user media against external hash databases (e.g., NCMEC/StopNCII — those databases are not publicly downloadable).
3. **Never Break Toolchains, Saves, or Custom Software**:
   - **Rust (`.cargo`)**: Clean only `.cargo\git` and `.cargo\registry` — **never** delete `.cargo\bin`.
   - **Yarn**: Verify global binaries/packages (`Yarn\Data\global`, `bin`) are untouched — clean only `Yarn\Cache`.
   - **Visual Studio (`C:\ProgramData\Microsoft\VisualStudio\Packages`)**: **NEVER** delete `_Instances`, `_Channels`, or `_bootstrapper` (any `_*` folder). Deleting `_Instances` breaks Visual Studio Installer and `vswhere.exe` (Rust/CMake/Unity). Prefer disabling the download cache inside Visual Studio Installer.
   - **Active Installers in `%TEMP%`**: Check timestamps before clearing `%LOCALAPPDATA%\Temp` — skip actively growing installer directories (e.g., `CORE-Unity-*`, `unityhub-*`) from the current session.
   - **Recycle Bin**: Measure `<Drive>:\$RECYCLE.BIN` directly across all fixed drives; do not rely solely on `Shell.Application NameSpace(0xA)`.
   - **Browser caches (Chrome/Edge/Firefox)**: Keep **opt-in / untouched by default** unless the user explicitly asks to clear them. Never touch profiles, bookmarks, passwords, or extensions.
   - **Installers**: Suggest removing **only** well-known, easily re-downloadable official installers (e.g., KiCad, MongoDB Compass, official IDE/SDK setups). Never suggest deleting unknown, portable, patched, or custom installers without explicit user confirmation.
   - **ZIP + Extracted Folder Pairs**: Prefer keeping the `.zip` and removing the redundant extracted folder **only** when verified identical (or confirmed config/log-only changes). If the `.zip` is corrupted/incomplete, keep the intact folder and flag the broken `.zip` for removal instead.
4. **Windows Technical Guardrails**:
   - **Never follow NTFS Junctions / Reparse Points** (`FILE_ATTRIBUTE_REPARSE_POINT = 0x400`). Legacy Windows junctions (such as `AppData\Local\Application Data`) cause infinite recursion loops. Always use the bundled junction-safe Python scanner [scripts/fast_disk_scan.py](./scripts/fast_disk_scan.py).
   - **Never assume English Windows locale**: Avoid parsing localized output from `robocopy` or `Get-Counter '\Memory\...'`. Use locale-independent CIM classes (`Win32_LogicalDisk`, `Win32_PerfRawData_PerfOS_Memory`) or Python's `os.scandir`.
   - **Time-bound scans**: Large game or project directories can contain 300,000+ tiny files. Use per-folder timeouts and unbuffered output (`python -u`).
   - **Graceful lock handling**: Running apps lock temp/cache files. Always ignore lock errors cleanly (`-ErrorAction SilentlyContinue`) and report both **freed GB** and **remaining GB**.
   - **Shell compatibility**: Default Windows PowerShell 5.1 does not support `&&` / `||` chaining or POSIX utilities (`rm -rf`, `grep`, `head`). Use PowerShell cmdlets (`;`, `Remove-Item`) or Python scripts.

---

## 2. Standard 4-Phase Workflow

### Phase 1 — Read-Only Storage Audit
1. Check free/used space and SSD fill percentages across all fixed drives (`DriveType=3`):
   - Flag any SSD above **85–90% full** (SLC cache exhaustion degrades write speed and accelerates NAND wear).
2. Run [scripts/fast_disk_scan.py](./scripts/fast_disk_scan.py) to audit:
   - Top-level folders on target drives (`C:`, secondary SSDs, `Downloads`).
   - All known Tier 1 safe caches (Temp, dev toolchains, IDE caches, GPU shader caches, Recycle Bin).
   - WSL2 virtual disk (`ext4.vhdx`) footprint and local LLM/model caches (`llama.cpp`, `huggingface`, `ollama`).
3. Present findings grouped cleanly into **Tier 1**, **Tier 2**, and (if requested) **Tier 3**, with exact sizes and **zero deletions performed**.

### Phase 2 — Tiered Cleanup Plan

| Tier | Scope | Risk | Strategy |
| :--- | :--- | :--- | :--- |
| **Tier 1** | Temp files, abandoned installer extractions, dev package caches, IDE caches/logs, GPU shader cache, Recycle Bin, verified official installers | **Zero risk** (100% regenerable) | Present itemized table with GB per target; execute all approved items cleanly. See [references/tier-1-safe-caches.md](./references/tier-1-safe-caches.md). |
| **Tier 2** | Full-SSD relief (moving Steam games / LLM models to HDD or roomier SSD), WSL2 internal cleanup + `ext4.vhdx` compaction, `CmService` / `vmmemCmZygote` tuning | **Low risk** (requires user choice or Admin step) | Provide exact GUI/Admin steps (never silently run destructive moves). See [references/wsl2-and-containers.md](./references/wsl2-and-containers.md). |
| **Tier 3** | Deep `Downloads` hygiene (SHA-256 deduplication, ZIP vs extracted folder diffing) and abandoned `node_modules` / `target` / `.venv` trees in old projects | **Opt-in** (review ambiguous items) | Run [scripts/analyze_downloads_zips.py](./scripts/analyze_downloads_zips.py). Auto-propose only 100% verified safe matches; ask on every edge case. See [references/downloads-and-archives.md](./references/downloads-and-archives.md). |

### Phase 3 — Safe Execution
- Record **before** free space for all affected drives (`Win32_LogicalDisk`).
- Remove only the exact paths approved by the user, logging `Freed GB` and `Remaining GB` per path.
- If a task requires Administrator elevation (e.g., `diskpart compact vdisk`, `C:\Windows\SoftwareDistribution\Download`, `Set-Service CmService -StartupType Manual`) and the current shell is not elevated, **do not attempt to bypass UAC** — output the exact copy-paste Admin PowerShell snippet for the user.

### Phase 4 — Verification & Report
- Record **after** free space for all affected drives.
- Present a concise before/after table (`Drive | Before | After | Freed`) plus any items skipped due to active file locks or Admin elevation requirements.
- If the user also asks about RAM, CPU, or system sluggishness, consult [references/system-health-and-tuning.md](./references/system-health-and-tuning.md).

---

## 3. Reference Guides & Executable Helpers

Read only the reference file relevant to the current phase:

- [references/tier-1-safe-caches.md](./references/tier-1-safe-caches.md) — Exact paths, safety notes, and exclusion rules for Windows, IDE, Rust/Node/Gradle/Python/NuGet, and GPU caches.
- [references/wsl2-and-containers.md](./references/wsl2-and-containers.md) — Cleaning caches inside WSL2 Ubuntu/Linux, read-only `diskpart` `.vhdx` compaction, and managing `vmmemCmZygote` (`CmService`).
- [references/downloads-and-archives.md](./references/downloads-and-archives.md) — SHA-256 deduplication with keyword consolidation, ZIP vs extracted directory diff buckets, and installer filtering rules.
- [references/system-health-and-tuning.md](./references/system-health-and-tuning.md) — Locale-safe RAM/CPU/GPU/SSD diagnostics, Power Plan guidance for hybrid Intel CPUs, Startup bloat, and SSD TRIM/SMART checks.
- [scripts/fast_disk_scan.py](./scripts/fast_disk_scan.py) — Fast, junction-safe, time-bounded Python audit script.
- [scripts/analyze_downloads_zips.py](./scripts/analyze_downloads_zips.py) — Read-only Downloads duplicate (SHA-256) and ZIP-vs-folder comparison script.
