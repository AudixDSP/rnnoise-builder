#!/usr/bin/env python3
"""
Official RNNoise Neural Network Model Weights Downloader.

Downloads the official pretrained neural network model weights published by
Xiph.Org (Jean-Marc Valin), verifies its SHA-256 cryptographic checksum,
and extracts the embedded C dataset source files (rnnoise_data.c, rnnoise_data.h).
"""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import sys
import tarfile
import urllib.request

# Canonical upstream model metadata from xiph/rnnoise (model_version)
CANONICAL_MODEL_HASH = "0a8755f8e2d834eff6a54714ecc7d75f9932e845df35f8b59bc52a7cfe6e8b37"
PRIMARY_URL = f"https://media.xiph.org/rnnoise/models/rnnoise_data-{CANONICAL_MODEL_HASH}.tar.gz"
FALLBACK_URLS = [
    f"https://gitlab.xiph.org/xiph/rnnoise/-/raw/master/models/rnnoise_data-{CANONICAL_MODEL_HASH}.tar.gz",
]


def compute_sha256(file_path: Path) -> str:
    """Compute hex SHA-256 digest of a local file."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            hasher.update(chunk)
    return hasher.hexdigest().lower()


def download_file_with_progress(url: str, dest_path: Path) -> bool:
    """Download file from url to dest_path with download reporting."""
    print(f"[*] Downloading from: {url}")
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = dest_path.with_suffix(".download.tmp")

    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "rnnoise-builder-ci/1.0"},
        )
        with urllib.request.urlopen(req, timeout=60) as response, open(temp_path, "wb") as out_file:
            total_size = response.getheader("Content-Length")
            total_bytes = int(total_size) if total_size and total_size.isdigit() else 0
            downloaded = 0
            block_size = 64 * 1024

            while True:
                buffer = response.read(block_size)
                if not buffer:
                    break
                out_file.write(buffer)
                downloaded += len(buffer)
                if total_bytes > 0:
                    percent = downloaded * 100.0 / total_bytes
                    mb_downloaded = downloaded / (1024 * 1024)
                    mb_total = total_bytes / (1024 * 1024)
                    sys.stdout.write(f"\r    Progress: {mb_downloaded:.1f}/{mb_total:.1f} MB ({percent:.1f}%)")
                    sys.stdout.flush()
                else:
                    mb_downloaded = downloaded / (1024 * 1024)
                    sys.stdout.write(f"\r    Downloaded: {mb_downloaded:.1f} MB")
                    sys.stdout.flush()

        print("\n[*] Download finished successfully.")
        if temp_path.exists():
            temp_path.replace(dest_path)
        return True
    except Exception as exc:
        print(f"\n[!] Failed to download from {url}: {exc}")
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="Download and extract official RNNoise model weights.")
    parser.add_argument(
        "--dest",
        "-d",
        type=Path,
        default=Path("src"),
        help="Target directory where rnnoise_data.c and rnnoise_data.h should be placed (default: src)",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=None,
        help="Directory to cache downloaded tarball archives (default: ~/.cache/rnnoise or temp)",
    )
    parser.add_argument(
        "--checksum",
        type=str,
        default=CANONICAL_MODEL_HASH,
        help=f"Expected SHA-256 checksum (default: {CANONICAL_MODEL_HASH})",
    )
    parser.add_argument(
        "--force",
        "-f",
        action="store_true",
        help="Force re-download even if files already exist",
    )
    args = parser.parse_args()

    dest_dir = args.dest.resolve()
    target_c = dest_dir / "rnnoise_data.c"
    target_h = dest_dir / "rnnoise_data.h"

    if not args.force and target_c.exists() and target_c.stat().st_size > 1000000:
        print(f"[+] RNNoise model data already present at: {target_c} ({target_c.stat().st_size / (1024*1024):.1f} MB)")
        return 0

    dest_dir.mkdir(parents=True, exist_ok=True)

    # Determine cache directory
    if args.cache_dir:
        cache_dir = args.cache_dir.resolve()
    else:
        cache_dir = dest_dir.parent / ".model_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    archive_name = f"rnnoise_data-{args.checksum}.tar.gz"
    cached_archive = cache_dir / archive_name

    # Check if cached archive is valid
    need_download = True
    if cached_archive.exists() and not args.force:
        print(f"[*] Found cached archive at: {cached_archive}")
        actual_hash = compute_sha256(cached_archive)
        if actual_hash == args.checksum.lower():
            print(f"[+] Checksum matches: {actual_hash}")
            need_download = False
        else:
            print(f"[!] Cached file checksum mismatch: expected {args.checksum}, got {actual_hash}. Re-downloading...")
            cached_archive.unlink(missing_ok=True)

    if need_download:
        urls_to_try = [PRIMARY_URL] + FALLBACK_URLS
        downloaded = False
        for url in urls_to_try:
            if download_file_with_progress(url, cached_archive):
                actual_hash = compute_sha256(cached_archive)
                if actual_hash == args.checksum.lower():
                    print(f"[+] SHA-256 verification passed: {actual_hash}")
                    downloaded = True
                    break
                else:
                    print(f"[!] Checksum mismatch for {url}: expected {args.checksum}, got {actual_hash}")
                    cached_archive.unlink(missing_ok=True)

        if not downloaded:
            print("[ERROR] Failed to download valid model data from any source.", file=sys.stderr)
            return 1

    # Extract archive
    print(f"[*] Extracting archive into: {dest_dir} ...")
    extract_temp = cache_dir / "extracted_tmp"
    shutil.rmtree(extract_temp, ignore_errors=True)
    extract_temp.mkdir(parents=True, exist_ok=True)

    try:
        with tarfile.open(cached_archive, "r:gz") as tar:
            tar.extractall(extract_temp)

        # Locate extracted files and move to dest_dir
        for root, _, files in os.walk(extract_temp):
            for file_name in files:
                src_file = Path(root) / file_name
                # Copy C source files to dest_dir
                if file_name in ("rnnoise_data.c", "rnnoise_data.h", "rnnoise_data_little.c", "rnnoise_data_little.h"):
                    shutil.copy2(src_file, dest_dir / file_name)
                    print(f"    Copied: {file_name} -> {dest_dir / file_name}")

        shutil.rmtree(extract_temp, ignore_errors=True)

        if not target_c.exists():
            print(f"[ERROR] Expected {target_c} was not created during extraction!", file=sys.stderr)
            return 2

        print(f"[SUCCESS] Model data successfully extracted ({target_c.stat().st_size / (1024*1024):.1f} MB).")
        return 0
    except Exception as exc:
        print(f"[ERROR] Failed to extract archive: {exc}", file=sys.stderr)
        shutil.rmtree(extract_temp, ignore_errors=True)
        return 3


if __name__ == "__main__":
    sys.exit(main())
