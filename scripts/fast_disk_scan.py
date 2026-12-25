#!/usr/bin/env python3
"""
Fast, junction-safe, time-bounded Windows disk & cache auditor (READ-ONLY).

- Skips all NTFS junctions / symlinks / reparse points (FILE_ATTRIBUTE_REPARSE_POINT = 0x400)
  so legacy Windows junctions (e.g. AppData\\Local\\Application Data) never cause infinite loops.
- Locale-independent (does not parse localized robocopy or perf counter strings).
- Time-bounds per-directory traversal so 300k-file game/project trees never hang the scan.

Usage:
    python -u fast_disk_scan.py [--drives C E D] [--timeout 3.0] [--min-gb 0.5]
"""

import argparse
import ctypes
import os
import shutil
import sys
import time
from pathlib import Path

FILE_ATTRIBUTE_REPARSE_POINT = 0x400


def is_reparse_point(entry: os.DirEntry) -> bool:
    try:
        if entry.is_symlink():
            return True
        if hasattr(entry, "is_junction") and entry.is_junction():
            return True
        st = entry.stat(follow_symlinks=False)
        return bool(getattr(st, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT)
    except OSError:
        return True


def dir_size_fast(path: str, timeout: float = 3.0) -> tuple[int, int, bool]:
    """Return (bytes, file_count, was_truncated)."""
    total = 0
    files = 0
    truncated = False
    t0 = time.monotonic()
    stack = [path]

    while stack:
        if timeout > 0 and (time.monotonic() - t0) > timeout:
            truncated = True
            break
        current = stack.pop()
        try:
            with os.scandir(current) as it:
                for entry in it:
                    try:
                        if is_reparse_point(entry):
                            continue
                        if entry.is_file(follow_symlinks=False):
                            total += entry.stat(follow_symlinks=False).st_size
                            files += 1
                        elif entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                    except OSError:
                        pass
        except OSError:
            pass

    return total, files, truncated


def format_gb(num_bytes: int) -> str:
    return f"{num_bytes / (1024 ** 3):6.2f} GB"


def print_fixed_drives() -> list[str]:
    print("=== FIXED DRIVES ===", flush=True)
    drives = []
    bitmask = ctypes.windll.kernel32.GetLogicalDrives()
    for i in range(26):
        if bitmask & (1 << i):
            letter = chr(65 + i)
            root = f"{letter}:\\"
            drive_type = ctypes.windll.kernel32.GetDriveTypeW(root)
            if drive_type == 3:  # DRIVE_FIXED
                try:
                    usage = shutil.disk_usage(root)
                    used_pct = (usage.used / usage.total) * 100 if usage.total else 0
                    rb_path = os.path.join(root, "$RECYCLE.BIN")
                    rb_bytes = 0
                    if os.path.exists(rb_path):
                        rb_bytes, _, _ = dir_size_fast(rb_path, timeout=1.5)
                    rb_str = f" | RecycleBin: {rb_bytes / 1024**3:.2f} GB" if rb_bytes >= 50 * 1024**2 else ""
                    flag = "  <-- CRITICAL (>90%)" if used_pct >= 90 else ("  <-- HIGH (>85%)" if used_pct >= 85 else "")
                    print(
                        f"  {letter}:  Free: {usage.free / 1024**3:6.1f} GB | "
                        f"Used: {usage.used / 1024**3:6.1f} / {usage.total / 1024**3:6.1f} GB ({used_pct:5.1f}%){rb_str}{flag}",
                        flush=True,
                    )
                    drives.append(letter)
                except OSError:
                    pass
    return drives


def scan_tier1_caches(timeout: float) -> None:
    print("\n=== TIER 1 SAFE CACHES (READ-ONLY) ===", flush=True)
    local = os.environ.get("LOCALAPPDATA", "")
    roaming = os.environ.get("APPDATA", "")
    home = os.environ.get("USERPROFILE", "")

    candidates = [
        ("Temp (User)", os.path.join(local, "Temp")),
        ("Temp (Windows)", r"C:\Windows\Temp"),
        ("Windows Update Cache", r"C:\Windows\SoftwareDistribution\Download"),
        ("CrashDumps", os.path.join(local, "CrashDumps")),
        ("Cargo git", os.path.join(home, ".cargo", "git")),
        ("Cargo registry", os.path.join(home, ".cargo", "registry")),
        ("Gradle", os.path.join(home, ".gradle")),
        ("NuGet (user)", os.path.join(home, ".nuget")),
        ("NuGet (local)", os.path.join(local, "NuGet")),
        ("npm-cache (local)", os.path.join(local, "npm-cache")),
        ("npm-cache (roaming)", os.path.join(roaming, "npm-cache")),
        ("Yarn Cache", os.path.join(local, "Yarn", "Cache")),
        ("pip cache", os.path.join(local, "pip")),
        ("uv cache", os.path.join(local, "uv")),
        ("Electron Cache", os.path.join(local, "electron", "Cache")),
        ("Playwright Browsers", os.path.join(local, "ms-playwright")),
        ("VS Code cpptools", os.path.join(local, "Microsoft", "vscode-cpptools")),
        ("VS Code logs", os.path.join(roaming, "Code", "logs")),
        ("VS Code VSIXs", os.path.join(roaming, "Code", "CachedExtensionVSIXs")),
        ("VS Code Crashpad", os.path.join(roaming, "Code", "Crashpad")),
        ("VS Code CachedData", os.path.join(roaming, "Code", "CachedData")),
        ("VS Code ServiceWorker (opt)", os.path.join(roaming, "Code", "Service Worker")),
        ("VS Code WebStorage (opt)", os.path.join(roaming, "Code", "WebStorage")),
        ("NVIDIA DXCache", os.path.join(local, "NVIDIA", "DXCache")),
        ("NVIDIA GLCache", os.path.join(local, "NVIDIA", "GLCache")),
        ("D3DSCache", os.path.join(local, "D3DSCache")),
        (".cache (user)", os.path.join(home, ".cache")),
    ]

    rows = []
    for label, path in candidates:
        if path and os.path.exists(path):
            sz, _, tr = dir_size_fast(path, timeout=timeout)
            if sz >= 50 * 1024**2:
                rows.append((sz, "+" if tr else " ", label, path))

    for sz, mark, label, path in sorted(rows, reverse=True):
        print(f"  {format_gb(sz)}{mark}  [{label}]  {path}", flush=True)


def scan_wsl_and_llm() -> None:
    print("\n=== WSL2 VHDX & LOCAL LLM WEIGHTS ===", flush=True)
    local = os.environ.get("LOCALAPPDATA", "")
    home = os.environ.get("USERPROFILE", "")

    for root_dir in [os.path.join(local, "Packages"), os.path.join(local, "wsl")]:
        if not os.path.exists(root_dir):
            continue
        for p in Path(root_dir).rglob("*.vhdx"):
            try:
                sz = p.stat().st_size
                print(f"  {format_gb(sz)}   [WSL2 VHDX]  {p}", flush=True)
            except OSError:
                pass

    llm_dirs = [
        ("llama.cpp", os.path.join(local, "llama.cpp")),
        ("HuggingFace", os.path.join(home, ".cache", "huggingface")),
        ("Ollama", os.path.join(home, ".ollama", "models")),
    ]
    for label, path in llm_dirs:
        if os.path.exists(path):
            sz, _, tr = dir_size_fast(path, timeout=3.0)
            if sz >= 100 * 1024**2:
                print(f"  {format_gb(sz)}{'+' if tr else ' '}  [{label}]  {path}", flush=True)


def scan_top_level(root: str, timeout: float, min_gb: float, skip_names: set[str] | None = None) -> None:
    if not os.path.exists(root):
        return
    print(f"\n=== TOP FOLDERS IN {root} (>= {min_gb:.1f} GB) ===", flush=True)
    skip = {s.lower() for s in (skip_names or set())}
    rows = []
    try:
        with os.scandir(root) as it:
            for entry in it:
                if entry.name.lower() in skip or is_reparse_point(entry):
                    continue
                try:
                    if entry.is_file(follow_symlinks=False):
                        sz, tr = entry.stat(follow_symlinks=False).st_size, False
                    else:
                        sz, _, tr = dir_size_fast(entry.path, timeout=timeout)
                    if sz >= min_gb * (1024 ** 3) or tr:
                        rows.append((sz, "+" if tr else " ", entry.name))
                except OSError:
                    pass
    except OSError:
        return

    for sz, mark, name in sorted(rows, reverse=True):
        print(f"  {format_gb(sz)}{mark}  {name}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fast junction-safe Windows disk auditor (read-only).")
    parser.add_argument("--drives", nargs="*", help="Extra drive letters to scan top-level folders (e.g., D E)")
    parser.add_argument("--timeout", type=float, default=3.0, help="Per-folder scan timeout in seconds (default: 3.0)")
    parser.add_argument("--min-gb", type=float, default=0.8, help="Minimum GB to display in folder summaries")
    args = parser.parse_args()

    drives = print_fixed_drives()
    scan_tier1_caches(timeout=args.timeout)
    scan_wsl_and_llm()

    local = os.environ.get("LOCALAPPDATA", "")
    roaming = os.environ.get("APPDATA", "")
    scan_top_level(local, timeout=args.timeout, min_gb=args.min_gb, skip_names={"Packages"})
    scan_top_level(roaming, timeout=args.timeout, min_gb=args.min_gb)

    target_drives = args.drives if args.drives else [d for d in drives if d != "C"]
    for d in target_drives:
        letter = d.rstrip(":\\").upper()
        scan_top_level(
            f"{letter}:\\",
            timeout=args.timeout,
            min_gb=args.min_gb,
            skip_names={"System Volume Information", "$RECYCLE.BIN"},
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
