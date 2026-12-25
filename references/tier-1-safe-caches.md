# Tier 1 — Safe Caches & Temporary Targets

All paths in this reference are **100% regenerable** (zero loss of source code, settings, saves, or installed binaries) when following the exact scope rules below.

---

## 1. Windows & Installer Temporaries

| Target Path | Typical Bloat | Notes / Guardrails |
| :--- | :--- | :--- |
| `%LOCALAPPDATA%\Temp` | 0.5 – 15+ GB | Frequently accumulates huge abandoned extractions from **Visual Studio Installer** (random 8-char folders containing hundreds of `Xamarin.*`/`Microsoft.*` packages), GPU/motherboard `DriverUpd`, `vscode-stable-*`, `bunx-*`, `Roslyn`. **Guardrail:** check modification timestamps first and **never** delete actively growing installer temp folders (e.g., `CORE-Unity-*`, `unityhub-*`) modified in the current session. Delete stale items with `-ErrorAction SilentlyContinue`. |
| `C:\Autodesk` | 2 – 8 GB | Self-extraction folder (`WI\`) left behind by Autodesk installers (Fusion/AutoCAD/Inventor). Safe to delete after installation completes. |
| `C:\ProgramData\Microsoft\VisualStudio\Packages` | 5 – 25 GB | **CRITICAL GUARDRAIL:** Contains **required instance metadata** in `_Instances`, `_Channels`, and `_bootstrapper`. **NEVER clear this entire folder!** Deleting `_Instances` breaks Visual Studio Installer and `vswhere.exe` (Rust/CMake/Unity). Prefer unchecking *"Keep download cache after installation"* inside Visual Studio Installer; if cleaning manually, **strictly exclude all `_*` directories** (`Where-Object { $_.Name -notlike '_*' }`). |
| `C:\ProgramData\Package Cache` | 1 – 6 GB | **NEVER delete.** Windows MSI repair/uninstall cache. |
| `C:\Windows\Temp` | 0 – 2 GB | Usually requires Admin for full cleanup; clean user-writable items or note Admin requirement. |
| `C:\Windows\SoftwareDistribution\Download` | 0.5 – 5 GB | Windows Update download cache. Requires Admin; stop `wuauserv` first if locked. |
| `%LOCALAPPDATA%\CrashDumps` | 0 – 3 GB | Application crash `.dmp` files. Safe to empty. |
| Recycle Bin (`$RECYCLE.BIN`) | Variable | **Check `<Drive>:\$RECYCLE.BIN` directly on every fixed drive** (e.g., via Python `os.walk`), not only `Shell.Application NameSpace(0xA)` — the Shell COM API can report `0 GB` even when a secondary drive's `$RECYCLE.BIN` holds gigabytes. Ask before emptying unless explicitly approved. |

---

## 2. Developer Toolchain Caches

| Ecosystem | Safe Path to Clean | MUST KEEP (Never Delete) |
| :--- | :--- | :--- |
| **Rust / Cargo** | `%USERPROFILE%\.cargo\git`, `%USERPROFILE%\.cargo\registry`, custom `CARGO_TARGET_DIR` (e.g., `D:\cargo-target`) | **`%USERPROFILE%\.cargo\bin`** (installed CLI tools!) and `.crates*.json` |
| **Node / npm** | `%LOCALAPPDATA%\npm-cache` (or `%APPDATA%\npm-cache`) | Global installed CLIs in `%APPDATA%\npm` |
| **Yarn** | `%LOCALAPPDATA%\Yarn\Cache` | **Inspect first**: keep `%LOCALAPPDATA%\Yarn\Data\global` and `bin` intact |
| **Python (pip / uv)** | `%LOCALAPPDATA%\pip\cache` (or `%LOCALAPPDATA%\pip`), `%LOCALAPPDATA%\uv\cache`, `%USERPROFILE%\.cache\pip`, `%USERPROFILE%\.cache\uv` | Virtual environments actively used by projects |
| **Gradle (Java/Android)** | `%USERPROFILE%\.gradle\caches`, `%USERPROFILE%\.gradle\wrapper\dists` (or full `.gradle` if user has no custom `gradle.properties` / signing configs — **check for `gradle.properties` and `init.d` first!**) | `%USERPROFILE%\.gradle\gradle.properties` if customized |
| **NuGet (.NET)** | `%USERPROFILE%\.nuget\packages`, `%LOCALAPPDATA%\NuGet\v3-cache` | NuGet config files in `%APPDATA%\NuGet` |
| **Playwright / Electron** | `%LOCALAPPDATA%\ms-playwright`, `%LOCALAPPDATA%\electron\Cache` | — (re-downloaded automatically on demand) |
| **AI / Agent Runtime Caches** | `%USERPROFILE%\.cache\codex-runtimes`, `%USERPROFILE%\.cache\selenium` | Do **not** auto-delete `~/.gemini/antigravity/conversations` or `brain` unless user asks |

---

## 3. IDE Caches (VS Code / Forks)

| Target Path | Safe by Default? | Notes |
| :--- | :--- | :--- |
| `%LOCALAPPDATA%\Microsoft\vscode-cpptools` | **Yes** (often 1–15 GB!) | C/C++ IntelliSense `.ipch` precompiled header cache. Rebuilt per open C/C++ project. |
| `%APPDATA%\Code\logs` | **Yes** (can grow to 5+ GB) | Diagnostic session logs only. Does not affect settings, extensions, or local history. |
| `%APPDATA%\Code\CachedExtensionVSIXs` | **Yes** | Cached `.vsix` installers for already-installed extensions. |
| `%APPDATA%\Code\Crashpad` | **Yes** | Crash reports. |
| `%APPDATA%\Code\CachedData` | **Yes** | V8 bytecode cache. |
| `%APPDATA%\Code\Service Worker` & `WebStorage` | **Optional (Ask first)** | Webview storage for extensions; clearing may reset visual state inside some extension webviews. |
| `%APPDATA%\Code\User` | **NEVER** | Contains `settings.json`, keybindings, snippets, and local file history! |

---

## 4. GPU & Graphics Shader Caches

| Target Path | Safe by Default? | Notes |
| :--- | :--- | :--- |
| `%LOCALAPPDATA%\NVIDIA\DXCache` | **Yes** (often 2–6 GB) | DirectX shader cache. Games simply recompile shaders on next launch. Locked active files are skipped safely. |
| `%LOCALAPPDATA%\NVIDIA\GLCache` | **Yes** | OpenGL shader cache. |
| `%LOCALAPPDATA%\D3DSCache` | **Yes** | Windows Direct3D shader cache. |

---

## 5. Browser Caches (Opt-In Only!)

- **Default rule**: Do **not** include browser caches (`Chrome`, `Edge`, `Brave`, `Firefox`) in Tier 1 auto-cleanup unless the user specifically asks to clean them. Many users prefer keeping browser caches warm.
- If explicitly requested, clean only `Cache`, `Code Cache`, and `Service Worker\CacheStorage` inside profile folders — **never** delete `Bookmarks`, `Login Data`, `Preferences`, `Extensions`, or `Local Storage`.

---

## 6. Safe PowerShell Cleanup Template

Always measure before/after and handle locked files gracefully:

```powershell
function Clear-DirContents($path) {
    if (-not (Test-Path $path)) { return }
    $before = (Get-ChildItem $path -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
    Get-ChildItem $path -Force -ErrorAction SilentlyContinue | ForEach-Object {
        Remove-Item $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
    }
    $after = (Get-ChildItem $path -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
    Write-Output ("OK  {0,-55} Freed: {1,5} GB | Left: {2,5} GB" -f $path, [math]::Round(($before - $after)/1GB, 2), [math]::Round($after/1GB, 2))
}
```
