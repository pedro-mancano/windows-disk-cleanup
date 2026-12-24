# Tier 2 — WSL2 Disk Compaction & Container/Sandbox Services

## 1. Auditing WSL2 Storage (`ext4.vhdx`)

WSL2 stores each Linux distribution inside a dynamically expanding virtual disk (`ext4.vhdx`) that **grows automatically but rarely shrinks back to Windows on its own** after files are deleted inside Linux.

### Locate `.vhdx` Files (No Need to Boot WSL First)
```powershell
Get-ChildItem "$env:LOCALAPPDATA\Packages","$env:LOCALAPPDATA\wsl" -Filter "*.vhdx" -Recurse -ErrorAction SilentlyContinue |
    Select-Object FullName, @{N='GB';E={[math]::Round($_.Length/1GB,2)}} | Format-Table -AutoSize -Wrap
```

### Safe Internal Cleanup Inside WSL2 (Only After User Approval)
Before compacting, check internal disk usage (`wsl -e df -h /`) and common regenerable caches inside the distro:
- `~/.cache/vscode-cpptools` (often multiple GBs)
- `~/.cache/pip`, `~/.cache/uv`, `~/.cache/yarn`, `~/.cache/ccache`, `~/.cache/huggingface`
- `~/.npm`
- `~/.cargo/git` and `~/.cargo/registry` (keep `~/.cargo/bin`!)
- `/var/cache/apt/archives` (`sudo apt-get clean` — requires user password; hand off if interactive sudo is needed)
- Abandoned Rust `target/` or JS `node_modules/` directories inside user projects (always list project path + size and ask before deleting).

---

## 2. Safe `ext4.vhdx` Compaction (`diskpart`)

Deleting files inside WSL2 frees blocks **inside** the virtual disk, not on the Windows host `C:` drive. To reclaim that space back to Windows safely:

### Why This Procedure Has Zero Data-Loss Risk
1. `wsl --shutdown` cleanly stops all distros so no writes are in flight.
2. `attach vdisk readonly` mounts the `.vhdx` in **read-only mode** — files inside Linux cannot be altered.
3. `compact vdisk` only releases already-zeroed/unallocated blocks back to NTFS.

### Exact Steps for the User (Run PowerShell as Administrator)
1. Shut down WSL and confirm all distros are `Stopped`:
   ```powershell
   wsl --shutdown
   wsl -l -v
   ```
2. Run `diskpart` with the exact `.vhdx` path found earlier:
   ```powershell
   $vhdx = "C:\Users\<USER>\AppData\Local\Packages\CanonicalGroupLimited.Ubuntu_...\LocalState\ext4.vhdx"
   @"
   select vdisk file="$vhdx"
   attach vdisk readonly
   compact vdisk
   detach vdisk
   exit
   "@ | diskpart
   ```
   *(If Windows Pro/Enterprise with Hyper-V PowerShell module installed, `Optimize-VHD -Path $vhdx -Mode Full` is an equivalent alternative.)*

---

## 3. `vmmemCmZygote` & `CmService` (RAM Optimization Without Breaking Sandbox or WSL)

### Diagnosing `vmmemCmZygote`
- **`vmmemWSL`** belongs to WSL2 (`WSLService`) and stops with `wsl --shutdown`.
- **`vmmemCmZygote`** does **NOT** stop with `wsl --shutdown`. It belongs to **`CmService` (Container Manager Service)**, enabled automatically when **Windows Sandbox** (`%WINDIR%\System32\WindowsSandbox.exe`) or **Windows Containers** are installed.
- **Why it runs idle**: Windows keeps a pre-warmed mini-VM ("zygote") resident in RAM from boot (typically **~700–950 MB** private memory) so Windows Sandbox opens in ~2 seconds instead of ~20 seconds.

### Best Fix — Switch `CmService` to `Manual` (No Reboot Required!)
Verify zero services depend on `CmService` (`(Get-Service CmService).DependentServices`), then advise the user to run in **Administrator PowerShell**:

```powershell
Set-Service CmService -StartupType Manual
Stop-Service CmService
```

**Behavior after setting `Manual`:**
- On boot, `CmService` does not auto-start → immediately saves **~800–900 MB RAM** at idle.
- **WSL2 is completely unaffected** (WSL2 depends on *Virtual Machine Platform*, not `CmService`).
- **Windows Sandbox still works on demand without rebooting**: launching Windows Sandbox starts `CmService` automatically (just a few seconds slower on first launch). Afterward, `Stop-Service CmService` reclaims the RAM again.
- Only uninstall *Windows Sandbox* via `optionalfeatures` (which requires a reboot) if the user never intends to use Sandbox at all.

---

## 4. High-Impact SSD Relief (Tier 2 Moves)

When a secondary SSD (e.g., `E:`) is >90% full while a larger SSD or HDD has ample space:
1. **Steam Games**: Never manually drag Steam folders. Instruct the user to use Steam's built-in mover: *Right-click game → Properties → Installed Files → Move install folder*.
2. **Local LLM Weights (`.gguf` / HuggingFace / Ollama)**:
   - Check `%LOCALAPPDATA%\llama.cpp`, `%USERPROFILE%\.cache\huggingface`, `%USERPROFILE%\.ollama\models`.
   - Remind the user to stop any running inference server (`llama-server`, `ollama`) before moving models to a roomier drive, and note active VRAM usage if they plan to game.
