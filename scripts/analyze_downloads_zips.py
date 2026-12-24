#!/usr/bin/env python3
"""
Read-only Tier 3 analyzer for a Downloads folder:
1. Detects exact duplicate files using size pre-filter + SHA-256.
2. Compares `.zip` archives against sibling extracted folders of the same stem,
   classifying each pair into:
     - EXACT_MATCH: Safe to remove extracted folder and keep `.zip`
     - CONFIG_ONLY: Only ephemeral logs/configs/thumbnails differ (ask user)
     - MODIFIED:    Real user changes or extra files exist (NEVER delete)
     - CORRUPT_ZIP: Archive is broken/incomplete while folder is intact (keep folder)

Usage:
    python -u analyze_downloads_zips.py <downloads_path> [--min-dup-mb 1.0]
"""

import argparse
import hashlib
import os
import re
import sys
import zipfile
from collections import defaultdict

EPHEMERAL_EXTS = {".log", ".tmp", ".ini", ".aux", ".fls", ".fdb_latexmk", ".synctex.gz", ".bak"}
EPHEMERAL_NAMES = {"thumbs.db", "desktop.ini", ".ds_store", "settings.json", "config.ini"}
COPY_SUFFIX_RE = re.compile(r"\s*\(\d+\)(\.[^.]+)?$|\s*-\s*copy(\.[^.]+)?$", re.IGNORECASE)


def sha256_file(path: str, chunk_size: int = 65536) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def analyze_duplicates(root: str, min_bytes: int) -> None:
    print(f"=== EXACT DUPLICATES (SHA-256, >= {min_bytes / 1024**2:.1f} MB) ===", flush=True)
    by_size: dict[int, list[str]] = defaultdict(list)

    for entry in os.scandir(root):
        try:
            if entry.is_file(follow_symlinks=False):
                sz = entry.stat(follow_symlinks=False).st_size
                if sz >= min_bytes:
                    by_size[sz].append(entry.path)
        except OSError:
            pass

    obvious_groups = []
    renamed_groups = []

    for sz, paths in sorted(by_size.items(), reverse=True):
        if len(paths) < 2:
            continue
        by_hash: dict[str, list[str]] = defaultdict(list)
        for p in paths:
            try:
                by_hash[sha256_file(p)].append(p)
            except OSError:
                pass
        for digest, group in by_hash.items():
            if len(group) < 2:
                continue
            names = [os.path.basename(p) for p in sorted(group)]
            stems = {COPY_SUFFIX_RE.sub(r"\1", n).lower() for n in names}
            if len(stems) == 1:
                obvious_groups.append((sz, names))
            else:
                renamed_groups.append((sz, names))

    print("\n--- Obvious numbered/copy duplicates (safe to keep 1 original) ---", flush=True)
    if not obvious_groups:
        print("  (none)", flush=True)
    for sz, names in obvious_groups:
        waste_mb = (sz * (len(names) - 1)) / 1024**2
        print(f"  Waste {waste_mb:7.1f} MB ({len(names)}x {sz / 1024**2:.1f} MB): {', '.join(names)}", flush=True)

    print("\n--- Renamed duplicates (ask user / consolidate keywords) ---", flush=True)
    if not renamed_groups:
        print("  (none)", flush=True)
    for sz, names in renamed_groups:
        waste_mb = (sz * (len(names) - 1)) / 1024**2
        print(f"  Waste {waste_mb:7.1f} MB ({len(names)}x {sz / 1024**2:.1f} MB): {' | '.join(names)}", flush=True)


def collect_folder_files(folder: str) -> dict[str, int]:
    """Return {normalized_relpath: size} for all files inside folder."""
    result: dict[str, int] = {}
    for dirpath, _, filenames in os.walk(folder):
        for fn in filenames:
            fp = os.path.join(dirpath, fn)
            rel = os.path.relpath(fp, folder).replace("\\", "/").lower()
            try:
                result[rel] = os.path.getsize(fp)
            except OSError:
                pass
    return result


def normalize_zip_entries(infos: list[zipfile.ZipInfo], stem: str) -> dict[str, int]:
    files = {i.filename.replace("\\", "/").lstrip("/").lower(): i.file_size for i in infos if not i.is_dir()}
    if not files:
        return files
    # Strip single top-level wrapper folder matching stem if present in all entries
    prefix = stem.lower() + "/"
    if all(k.startswith(prefix) for k in files):
        return {k[len(prefix):]: v for k, v in files.items()}
    return files


def is_ephemeral(relpath: str) -> bool:
    name = os.path.basename(relpath).lower()
    if name in EPHEMERAL_NAMES:
        return True
    _, ext = os.path.splitext(name)
    return ext in EPHEMERAL_EXTS


def analyze_zip_pairs(root: str) -> None:
    print("\n=== ZIP vs EXTRACTED FOLDER PAIRS ===", flush=True)
    entries = {e.name.lower(): e for e in os.scandir(root)}

    buckets: dict[str, list[tuple[float, str, str]]] = {
        "EXACT_MATCH": [],
        "CONFIG_ONLY": [],
        "MODIFIED": [],
        "CORRUPT_ZIP": [],
    }

    for lname, zentry in sorted(entries.items()):
        if not lname.endswith(".zip") or not zentry.is_file(follow_symlinks=False):
            continue
        stem = lname[:-4]
        dentry = entries.get(stem)
        if not dentry or not dentry.is_dir(follow_symlinks=False):
            continue

        dir_files = collect_folder_files(dentry.path)
        dir_mb = sum(dir_files.values()) / 1024**2

        try:
            with zipfile.ZipFile(zentry.path, "r") as zf:
                bad = zf.testzip()
                if bad is not None:
                    buckets["CORRUPT_ZIP"].append((dir_mb, dentry.name, f"bad member: {bad}"))
                    continue
                zip_files = normalize_zip_entries(zf.infolist(), dentry.name)
                # Also handle case where extracted folder wrapped everything inside a subfolder of same name
                if not zip_files == dir_files:
                    alt_zip = {i.filename.replace("\\", "/").lstrip("/").lower(): i.file_size for i in zf.infolist() if not i.is_dir()}
                    if alt_zip == dir_files:
                        zip_files = alt_zip
        except (zipfile.BadZipFile, OSError) as exc:
            buckets["CORRUPT_ZIP"].append((dir_mb, dentry.name, str(exc)))
            continue

        if dir_files == zip_files:
            buckets["EXACT_MATCH"].append((dir_mb, dentry.name, f"{len(dir_files)} files identical"))
            continue

        extra = set(dir_files) - set(zip_files)
        missing = set(zip_files) - set(dir_files)
        changed = {k for k in (set(dir_files) & set(zip_files)) if dir_files[k] != zip_files[k]}
        diffs = extra | missing | changed

        if diffs and all(is_ephemeral(p) for p in diffs):
            sample = ", ".join(sorted(diffs)[:4])
            buckets["CONFIG_ONLY"].append((dir_mb, dentry.name, f"ephemeral only: {sample}"))
        else:
            buckets["MODIFIED"].append(
                (dir_mb, dentry.name, f"+{len(extra)} extra, -{len(missing)} missing, ~{len(changed)} changed")
            )

    for label in ("EXACT_MATCH", "CONFIG_ONLY", "CORRUPT_ZIP", "MODIFIED"):
        items = sorted(buckets[label], reverse=True)
        print(f"\n--- {label} ({len(items)}) ---", flush=True)
        for mb, name, detail in items[:25]:
            print(f"  {mb:7.1f} MB  {name}  ({detail})", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only Downloads duplicate and ZIP-pair analyzer.")
    parser.add_argument("path", help="Path to Downloads directory")
    parser.add_argument("--min-dup-mb", type=float, default=1.0, help="Minimum file size in MB for duplicate check")
    args = parser.parse_args()

    if not os.path.isdir(args.path):
        print(f"Error: directory not found: {args.path}", file=sys.stderr)
        return 1

    analyze_duplicates(args.path, int(args.min_dup_mb * 1024**2))
    analyze_zip_pairs(args.path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
