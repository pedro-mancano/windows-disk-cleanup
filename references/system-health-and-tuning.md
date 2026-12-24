# System Health, RAM, CPU, GPU, & SSD Companion Diagnostics

Use these **locale-independent** Windows checks whenever a user reports high idle RAM, sluggishness, or asks for additional workstation optimizations alongside disk cleanup.

---

## 1. Locale-Independent RAM & Kernel Pool Audit

Never rely on localized `Get-Counter '\Memory\...'` paths (they return empty on non-English Windows such as pt-BR). Use CIM `Win32_OperatingSystem` + `Win32_PerfRawData_PerfOS_Memory`:

```powershell
$os = Get-CimInstance Win32_OperatingSystem
$totalGB = [math]::Round($os.TotalVisibleMemorySize / 1MB, 2)
$freeGB  = [math]::Round($os.FreePhysicalMemory / 1MB, 2)
$usedGB  = [math]::Round($totalGB - $freeGB, 2)
Write-Output "RAM: $usedGB / $totalGB GB ($([math]::Round(($usedGB/$totalGB)*100,1))%)"

$mem = Get-CimInstance Win32_PerfRawData_PerfOS_Memory
Write-Output ("NonPaged: {0} MB | Paged: {1} MB | Committed: {2}/{3} MB | Standby: {4} MB" -f `
    [math]::Round($mem.PoolNonpagedBytes/1MB,1),
    [math]::Round($mem.PoolPagedBytes/1MB,1),
    [math]::Round($mem.CommittedBytes/1MB,1),
    [math]::Round($mem.CommitLimit/1MB,1),
    [math]::Round(($mem.StandbyCacheNormalPriorityBytes + $mem.StandbyCacheReserveBytes + $mem.StandbyCacheCoreBytes)/1MB,1))
```

### Interpreting RAM Numbers Accurately
- **Group processes by name** (`WorkingSet64` and `PrivateMemorySize64`) — browsers spawn 40–60 processes; inspecting single PIDs hides the true footprint.
- **Check hidden hypervisor/container processes**: always inspect `vmmem*`, `Memory Compression`, and `Secure System` by `PrivateMemorySize64` (hypervisor VMs often report `WorkingSet = 0` while holding 800 MB–8+ GB private memory!).
- **Driver leak check**: On a 32 GB machine, `Pool Nonpaged` ~500 MB–1.2 GB and `Pool Paged` ~800 MB–1.5 GB are normal. A real kernel driver leak typically pushes `Pool Nonpaged` above **3–4+ GB** continuously growing.
- **Memory Compression**: Normal and healthy (Windows compresses inactive pages in RAM to avoid SSD paging). High values (1–2+ GB) after long uptimes drop naturally after closing heavy browsers or restarting weekly.
- **Realistic Windows 11 idle baseline (32 GB RAM)**: ~4.5–6 GB pure idle (without browsers/IDEs) is completely normal; Windows keeps caches warm and releases them automatically under load.

---

## 2. CPU, Power Plan, & Background Polling Audit

```powershell
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
Write-Output "$($cpu.Name) | $($cpu.NumberOfCores)C/$($cpu.NumberOfLogicalProcessors)T | Load: $($cpu.LoadPercentage)%"
powercfg /getactivescheme
```

### Real Optimizations (No Snake Oil)
1. **Intel 12th Gen+ Hybrid CPUs (Alder Lake / Raptor Lake / Arrow Lake — P-cores + E-cores)**:
   - Recommend **Balanced** (`381b4222-f694-41f0-9685-ff5bb260df2e`) over **High Performance** (`8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c`).
   - *Why*: High Performance pins minimum processor clocks high at idle (wasted heat/power) and interferes with Windows 11's **Intel Thread Director** P/E-core scheduling. Balanced still hits full turbo under load.
2. **RGB & Motherboard Bloatware Polling**:
   - Check accumulated `CPU` seconds since boot (`Get-Process | Sort-Object CPU -Descending`). Vendor RGB/utility suites (e.g., Gigabyte `RGBFusion`, `ApCent`, `EasyTune`; Razer `GameManagerService3` / Chroma SDK) frequently burn continuous background CPU and can cause micro-stuttering in games.
3. **Startup Hygiene**:
   - Inspect `Get-CimInstance Win32_StartupCommand` for duplicated entries, browser background auto-launchers (`--win-session-start`, `--no-startup-window`), and heavy launchers (`Teams`, `Epic`, `CurseForge`, `Spotify`) that don't need to boot with Windows.
4. **Weekly Restart Habit**:
   - Check uptime (`(Get-Date) - $os.LastBootUpTime`). If >10–14 days, recommend a full **Restart** (not Shutdown with Fast Startup) to clear accumulated memory compression, kernel caches, and pending updates.

---

## 3. GPU & SSD Health Checks

- **NVIDIA GPU**: If `nvidia-smi` exists, check VRAM consumption & idle power draw (`nvidia-smi --query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw --format=csv,noheader`) — local LLM servers (`llama-server`, `ollama`) often hold 90% of VRAM and keep GPUs at 50–60W idle.
- **HAGS (`HwSchMode`)**: On older Pascal/GTX 10-series GPUs, Hardware-Accelerated GPU Scheduling (`HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\HwSchMode = 2`) can occasionally worsen frame pacing near VRAM limits — mention as an optional toggle if the user reports gaming stutter.
- **VBS / Memory Integrity**: If the user relies on WSL2 or Windows Sandbox, **do not disable virtualization/VBS**.
- **SSD Free Space & TRIM**:
  - Keep SSDs below **85–90% full** so SLC write cache and wear-leveling stay healthy.
  - Verify TRIM is enabled (`fsutil behavior query DisableDeleteNotify` → `0` = enabled) and disk health (`Get-PhysicalDisk | Select-Object FriendlyName, MediaType, HealthStatus, OperationalStatus`).
