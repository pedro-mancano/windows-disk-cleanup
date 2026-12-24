# Tier 3 — Downloads, Archives (`.zip`), & Duplicate Hygiene

Tier 3 targets messy `Downloads` directories (note: `Downloads` may be redirected off `C:`, e.g. `E:\Downloads` — always resolve via `Shell.Application` or `HKCU\...\User Shell Folders` before assuming `%USERPROFILE%\Downloads`).

**Always run [scripts/analyze_downloads_zips.py](../scripts/analyze_downloads_zips.py) in read-only mode first** and present results before deleting anything.

---

## 1. ZIP vs. Extracted Folder Verification Rules

Users frequently extract a `.zip` and keep both the archive and the extracted folder forever. Because the `.zip` is smaller, **keeping the `.zip` and deleting the redundant extracted folder** saves more space — **ONLY** when verified against these strict buckets:

| Bucket | Condition | Recommended Action |
| :--- | :--- | :--- |
| **A. Exact Match** | Extracted folder has the exact same relative file paths, file count, and uncompressed byte sizes (or SHA-256) as the `.zip` archive (handling single root-wrapper folders cleanly). | **Safe to propose:** remove extracted folder, keep `.zip`. |
| **B. Config/Log-Only Diff** | Extracted folder differs from `.zip` **only** by ephemeral runtime files generated when opening the app (e.g., `.log`, `.ini`, `settings.json`, `cache/`, `Thumbs.db`, `.DS_Store`, `*.aux`/`*.fls` LaTeX build junk). | **Present diff details** (exact extra/modified filenames) so the user can confirm removing the folder while keeping the `.zip`. |
| **C. Real Modifications / Extra Files** | Extracted folder contains user-edited files, saved worlds/projects, added scripts/images, or merged parts larger than the `.zip`. | **NEVER delete.** Mark as kept/modified and ignore. |
| **D. Corrupted / Incomplete `.zip`** | `zipfile.ZipFile.testzip()` fails or archive raises `BadZipFile` while the extracted folder is intact. | **Invert the rule:** keep the intact extracted folder and propose deleting the **corrupted `.zip`**. |

---

## 2. Exact Duplicate Detection (SHA-256)

1. Pre-filter candidates by identical file size (`st_size > 0`) to avoid hashing unique files.
2. Hash size-collision groups using **SHA-256** (64 KB streaming chunks).
3. Split verified SHA-256 duplicates into two buckets:
   - **Obvious browser duplicates** (`file (1).pdf`, `video (2).mp4`, `Copy of ...`): safe to propose deleting numbered copies while keeping the clean original filename.
   - **Renamed duplicates** (same SHA-256, different descriptive names — e.g., `Thermo_4ed.pdf` and `HeatTransfer-Ch4.pdf`): **ask the user**, or offer to consolidate into **one single file** whose filename preserves the distinct keywords from both names so searchability isn't lost.

---

## 3. Official vs. Custom Installers (`.exe` / `.msi`)

- **Only suggest removing well-known, official, easily re-downloadable installers** (e.g., KiCad, MongoDB Compass, VS Code, Python, Node, Git, official game launchers, hardware vendor setups).
- **Never suggest deleting** unfamiliar `.exe`/`.msi`, portable suites, custom builds, older niche versions, or patched/third-party archives — ask the user or skip them.
- **Versioned portable tools** (e.g., `tool_v10.3` alongside `tool_v11.1`): flag the older version for user confirmation rather than auto-deleting.

---

## 4. Abandoned Project Build Artifacts (Optional)

In developer project directories (e.g., `Projects/`), offer to scan (with user consent) for heavy regenerable build directories that haven't been modified in >30–60 days:
- `node_modules/`
- Rust `target/`
- Python `.venv/` / `venv/` / `__pycache__/`
- `.NET` `bin/` & `obj/`
- C/C++ `build/` / `cmake-build-*`

Always show **project path, folder type, size, and last-modified date** before deleting any build directory.
