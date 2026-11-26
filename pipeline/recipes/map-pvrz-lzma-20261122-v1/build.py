"""Prototype lossless map-page transport. Run `build.py --help` for options."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import lzma
from pathlib import Path
import struct
import sys
from time import perf_counter, thread_time
import zipfile
import zlib


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "pipeline/scripts"))
from workspace_paths import get_path


PRESET = 6
PAGE_LEVELS = (9, 6, 8, 7, 5, 4, 3, 2, 1, 0)
PACK_INDEX = "map-pages.json"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def baseline_archive():
    return (get_path("installer_backup_root", required=True)
            / "installateur/0.1.0-alpha.15/volume-ui-deflate-test-20261122-v1"
            / "BG2HD-0.1.0-alpha.15-windows-local-ui-deflate-test.zip")


def make_pvrz(pvr, level):
    return struct.pack("<I", len(pvr)) + zlib.compress(pvr, level)


def encode(page, data, digest):
    if sha256(data) != digest:
        raise ValueError(f"Source SHA-256 mismatch: {page.filename}")
    pvr = zlib.decompress(data[4:])
    if data[:4] != struct.pack("<I", len(pvr)) or not pvr.startswith(b"PVR\x03"):
        raise ValueError(f"Invalid PVRZ header or size: {page.filename}")
    # The FLG byte identifies the zlib compression class. Only try matching levels.
    compression_class = data[5] >> 6
    level = next((level for level in PAGE_LEVELS
                  if (0 if level <= 1 else 1 if level <= 5 else 2 if level == 6 else 3)
                  == compression_class and make_pvrz(pvr, level) == data), None)
    row = {"path": page.filename, "sha256": digest, "pvrz_bytes": len(data),
           "pvr_bytes": len(pvr), "baseline_zip_bytes": page.compress_size}
    if level is not None:
        compressed = lzma.compress(pvr, preset=PRESET)
        if len(compressed) < page.compress_size:
            row.update(member=page.filename + ".xz", zlib_level=level, codec="xz")
            return row, compressed
    row.update(member=page.filename, codec="pvrz",
               fallback="zlib_mismatch" if level is None else "no_gain")
    return row, data


def build(source, target, jobs, limit):
    started = perf_counter()
    with zipfile.ZipFile(source) as base, zipfile.ZipFile(target, "x") as pack:
        checksums = dict((path, digest.lower()) for digest, path in
                         (line.split("  ", 1) for line in
                          base.read("checksums.sha256").decode("utf-8-sig").splitlines()))
        pages = [page for page in base.infolist()
                 if page.filename.startswith("bg2hd/payload/map-")
                 and page.filename.lower().endswith(".pvrz")][:limit]
        if not pages or len({page.filename for page in pages}) != len(pages):
            raise ValueError("Missing or duplicate map PVRZ members")
        rows = []
        batch_size = 2 * jobs
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for start in range(0, len(pages), batch_size):
                pending = [pool.submit(encode, page, base.read(page), checksums[page.filename])
                           for page in pages[start:start + batch_size]]
                for future in pending:
                    row, blob = future.result()
                    if row["codec"] == "xz":
                        pack.writestr(row["member"], blob, compress_type=zipfile.ZIP_STORED)
                    else:
                        pack.writestr(row["member"], blob, compress_type=zipfile.ZIP_DEFLATED,
                                      compresslevel=1)
                    rows.append(row)
                if (start // batch_size) % 8 == 0 or len(rows) == len(pages):
                    print(f"Encoded {len(rows)}/{len(pages)} ({perf_counter() - started:.0f} s)",
                          flush=True)
        pack.writestr(PACK_INDEX, json.dumps(rows, separators=(",", ":")),
                      compress_type=zipfile.ZIP_DEFLATED)
    return round(perf_counter() - started, 3)


def verify_page(row, data):
    xz_seconds = zlib_seconds = 0.0
    if row["codec"] == "xz":
        step = thread_time()
        pvr = lzma.decompress(data, format=lzma.FORMAT_XZ)
        xz_seconds = thread_time() - step
        if len(pvr) != row["pvr_bytes"]:
            raise ValueError(f"Unexpected PVR length: {row['path']}")
        step = thread_time()
        data = make_pvrz(pvr, row["zlib_level"])
        zlib_seconds = thread_time() - step
    if len(data) != row["pvrz_bytes"] or sha256(data) != row["sha256"]:
        raise ValueError(f"Reconstructed PVRZ SHA-256 mismatch: {row['path']}")
    return xz_seconds, zlib_seconds


def verify(target, jobs):
    started = perf_counter()
    xz_seconds = zlib_seconds = 0.0
    with zipfile.ZipFile(target) as pack:
        index = json.loads(pack.read(PACK_INDEX))
        expected = {PACK_INDEX, *(row["member"] for row in index)}
        if set(pack.namelist()) != expected or len(pack.namelist()) != len(index) + 1:
            raise ValueError("Unexpected or duplicate pack entries")
        codecs = Counter()
        fallbacks = Counter()
        levels = Counter()
        batch_size = 2 * jobs
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for start in range(0, len(index), batch_size):
                rows = index[start:start + batch_size]
                pending = [pool.submit(verify_page, row, pack.read(row["member"])) for row in rows]
                for row, future in zip(rows, pending):
                    xz_time, zlib_time = future.result()
                    xz_seconds += xz_time
                    zlib_seconds += zlib_time
                    codecs[row["codec"]] += 1
                    if row["codec"] == "xz":
                        levels[row["zlib_level"]] += 1
                    else:
                        fallbacks[row["fallback"]] += 1
                count = start + len(rows)
                if (start // batch_size) % 8 == 0 or count == len(index):
                    print(f"Verified {count}/{len(index)} ({perf_counter() - started:.0f} s)",
                          flush=True)
        return {"verified_pages": len(index), "codecs": dict(codecs),
                "fallback_reasons": dict(fallbacks), "zlib_levels": dict(levels),
                "original_zip_payload_bytes": sum(row["baseline_zip_bytes"] for row in index),
                "pack_payload_bytes": sum(pack.getinfo(row["member"]).compress_size for row in index),
                "pack_file_bytes": target.stat().st_size,
                "restored_unique_pvrz_bytes": sum(row["pvrz_bytes"] for row in index),
                "verify_seconds": round(perf_counter() - started, 3),
                "verify_jobs": jobs,
                "xz_decode_cpu_seconds": round(xz_seconds, 3),
                "zlib_encode_cpu_seconds": round(zlib_seconds, 3),
                "zlib_runtime": zlib.ZLIB_RUNTIME_VERSION}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Baseline installer ZIP with checksums.sha256")
    parser.add_argument("--output", type=Path, default=HERE / "run/full")
    parser.add_argument("--jobs", type=int, default=12)
    parser.add_argument("--limit", type=int, help="First N map pages for a smoke run")
    parser.add_argument("--verify-pack", type=Path, help="Replay reconstruction from an existing pack")
    args = parser.parse_args()
    if args.jobs < 1 or (args.limit is not None and args.limit < 1):
        parser.error("--jobs and --limit must be positive")
    if args.verify_pack:
        print(json.dumps(verify(args.verify_pack, args.jobs), indent=2))
        return
    source = args.source or baseline_archive()
    args.output.mkdir(parents=True, exist_ok=False)
    pack = args.output / "map-pages.zip"
    elapsed = build(source, pack, args.jobs, args.limit)
    result = verify(pack, args.jobs)
    result.update(source=source.name, source_archive_bytes=source.stat().st_size,
                  xz_preset=PRESET, jobs=args.jobs, build_seconds=elapsed)
    result["payload_saved_bytes"] = result["original_zip_payload_bytes"] - result["pack_payload_bytes"]
    (args.output / "verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
