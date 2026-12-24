# Windows Disk Cleanup Skill

Reusable AI agent skill for safe, privacy-respecting, tiered disk cleanup and workstation maintenance on Windows 10/11 (including WSL2, developer caches, GPU shader caches, and Downloads deduplication).

Compatible with **Antigravity**, **Claude Code**, **Codex**, **Cursor**, and **Gemini CLI**.

## Key Principles

- **Zero deletion before approval**: Audits are strictly read-only until the user approves the exact cleanup list.
- **No-snooping privacy rule**: Never inspects personal media, documents, or opaque user folders — reports only top-level folder sizes when relevant.
- **Tiered cleanup**:
  - **Tier 1 (Zero-Risk):** Temp leftovers (e.g., Visual Studio Installer / Driver extractions), dev caches (`.cargo/git` + `registry` while keeping `bin`, `.gradle`, `.nuget`, `npm-cache`, `Yarn/Cache`, `pip`, `uv`, `CARGO_TARGET_DIR`, `electron/Cache`), IDE caches (`vscode-cpptools`, VS Code `CachedExtensionVSIXs`/`logs`/`Crashpad`), `NVIDIA/DXCache`, Recycle Bin, and verified official installers.
  - **Tier 2 (High-Impact & WSL2):** Full-SSD relief (moving Steam libraries or local LLM `.gguf` models), WSL2 internal cache cleanup + safe read-only `diskpart` `ext4.vhdx` compaction, and `CmService`/`vmmemCmZygote` `Manual` startup tuning.
  - **Tier 3 (Deep Downloads Hygiene):** SHA-256 exact duplicate detection (with keyword-preserving consolidation) and ZIP-vs-extracted-folder diff verification.
- **Windows-hardened scripts**: Junction-safe (`FILE_ATTRIBUTE_REPARSE_POINT`), locale-independent, and time-bounded Python utilities that never hang on legacy Windows junctions or 300k-file game/project trees.

## Structure

```text
windows-disk-cleanup/
├── SKILL.md
├── README.md
├── references/
│   ├── tier-1-safe-caches.md
│   ├── wsl2-and-containers.md
│   ├── downloads-and-archives.md
│   └── system-health-and-tuning.md
└── scripts/
    ├── fast_disk_scan.py
    └── analyze_downloads_zips.py
```

## Installation

### Global (Antigravity)
Clone into `~/.gemini/config/skills/windows-disk-cleanup`:
```powershell
git clone https://github.com/pedro-mancano/windows-disk-cleanup.git "$env:USERPROFILE\.gemini\config\skills\windows-disk-cleanup"
```

### Workspace / Cross-Agent
Clone into `.agents/skills/windows-disk-cleanup` (or `.claude/skills/windows-disk-cleanup`) in any repository.
