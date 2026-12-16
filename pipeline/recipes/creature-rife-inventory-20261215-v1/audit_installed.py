"""Audit of the installed creature sprites: is every animation BG2 can show upscaled x2 and interpolated to 30 fps?

Read-only on the game. Sources:
  - animations the game can display: CRE (KEY/BIF + override) offset 0x28, plus opcode 53 "animation change"
    in SPL/ITM/EFF (KEY/BIF + override), joined to the stock BAM presence of the animation's INI resref;
  - installed sealed catalog (iee-assets/creature-sprites) and its shards: a shard is interpolated when its last
    cycle is the 30 fps marker [0xFFFF, 0xF30F, native_cycle_count] (creature_interp_30fps / produce.py contract).
A shard without marker is "nothing to interpolate" only if no cycle has two consecutive different native frames.

  py -3.11 -B pipeline/recipes/creature-rife-inventory-20261215-v1/audit_installed.py
Output: .work/creature-rife-audit-<date>/{summary.json,animations.csv,shards-flagged.csv}
"""
from __future__ import annotations

import collections
import concurrent.futures
import csv
import datetime
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "pipeline/scripts")]

import palette_compact_registry as compact  # noqa: E402
import run_creature_sprite_x2 as registry  # noqa: E402
from workspace_paths import get_path  # noqa: E402

NONE, MARKER = 0xFFFF, 0xF30F
FRAME = struct.Struct("<HHhhBBBBI256H32sIB3x")
PROFILE_BYTES = 2052
CRE, ITM, SPL, EFF, BAM = 0x3F1, 0x3ED, 0x3EE, 0x3F8, 0x3E8


def shard_cycles(path: Path):
    """(resref, version, frame count, cycles) from the V10 envelope metadata, without planes."""
    meta, _ = compact.expand_metadata(path.read_bytes())
    _magic, version, _scale, count, _anim, _pid, _rule = struct.unpack_from("<8s6I", meta, 0)
    pos, out = 32, []
    for _ in range(count):
        ref, _src, nf, nc = struct.unpack_from("<8s32sII", meta, pos)
        pos += 48 + (PROFILE_BYTES if version >= 7 else 0)  # V6 Character sheets: no Q3m profile block
        for _ in range(nf):
            pos += FRAME.size + (16 if version == 9 else 8 if version == 8 else 0)
        cycles = []
        for _ in range(nc):
            (n,) = struct.unpack_from("<I", meta, pos)
            cycles.append(list(struct.unpack_from(f"<{n}I", meta, pos + 4)))
            pos += 4 + 4 * n
        out.append((ref.rstrip(b"\0").decode(), version, nf, cycles))
    return out


def check_shard(task):
    si, path = task
    try:
        resources = shard_cycles(Path(path))
    except Exception as exc:  # noqa: BLE001
        return si, dict(error=str(exc))
    ref, version, nf, cycles = resources[0]
    if cycles and len(cycles[-1]) == 3 and cycles[-1][0] == NONE and cycles[-1][1] == MARKER:
        native = cycles[-1][2]
        table = cycles[native:native * 2]
        added = sum(v != NONE for t in table for v in t)
        return si, dict(ref=ref, version=version, state="interpolated", intermediates=added)
    movable = any(a != b and a != NONE and b != NONE for cy in cycles for a, b in zip(cy, cy[1:] + cy[:1]))
    return si, dict(ref=ref, version=version, state="no_table_motion" if movable else "static",
                    cycles=len(cycles), frames=nf)


def production_reasons() -> dict[str, str]:
    """Why a sheet carries no 30 fps table, from the production runs (resref -> reason)."""
    import glob, os, sqlite3
    reasons = {}
    for run in glob.glob(str(ROOT / ".work/creature-rife-*")):
        plan = os.path.join(run, "plan.sqlite")
        if os.path.exists(plan):
            db = sqlite3.connect(f"file:{Path(plan).as_posix()}?mode=ro", uri=True)
            try:
                for ref, status in db.execute("SELECT resref,status FROM shards"):
                    if ref and status == "nothing":
                        reasons.setdefault(ref, "no pair: consecutive HD frames identical")
            except sqlite3.OperationalError:
                pass
        for report in glob.glob(os.path.join(run, "per-shard", "*.json")):
            row = json.loads(Path(report).read_bytes())
            if not row.get("frames_added"):
                for ref in [row["ref"]] if "ref" in row else row.get("refs", []):
                    reasons.setdefault(ref, "every pair lost its silhouette: native kept")
    for report in glob.glob(str(ROOT / ".work/character-rife-pack-20261215-v1/per-ref/*.json")):
        row = json.loads(Path(report).read_bytes())
        if not row.get("frames_added"):
            reasons.setdefault(row["ref"], "Character pack: no frame added")
    return reasons


def never_displayed(ref: str) -> str | None:
    """Character equipment stock the game never draws (character-rife-6110 README): WQ?H6* = natural weapons
    of monster-animated creatures (59 items), WQ?ZW* = WINGS01, referenced by no CRE, script or spell."""
    if ref.startswith("WQ") and ref[3:5] in ("H6", "ZW"):
        return f"Character layer {ref[3:5]} never displayed in BG2"
    return None


def effects_animation_ids(raw: bytes, kind: int) -> set[int]:
    """Opcode 53 (animation change) parameter 2 in ITM/SPL feature blocks and EFF V2 files."""
    found = set()
    if kind == EFF and raw[:8] == b"EFF V2.0" and len(raw) >= 0x110:
        if struct.unpack_from("<I", raw, 0x10)[0] == 53:
            found.add(struct.unpack_from("<I", raw, 0x1C)[0] & 0xFFFF)
        return found
    if kind in (ITM, SPL) and raw[4:8] == b"V1  " and len(raw) >= 0x72:
        offset = struct.unpack_from("<I", raw, 0x6A)[0]
        size = len(raw)
        for at in range(offset, size - 0x30 + 1, 0x30):
            if struct.unpack_from("<H", raw, at)[0] == 53:
                found.add(struct.unpack_from("<I", raw, at + 8)[0] & 0xFFFF)
    return found


def main():
    game = Path(get_path("bg2ee_game_root", required=True))
    out = ROOT / f".work/creature-rife-audit-{datetime.date.today():%Y%m%d}"
    out.mkdir(parents=True, exist_ok=True)
    key = registry.KeyIndex(game)

    def resources(kind, ext):
        stock = key.resource_map(kind)
        files = {p.stem.upper(): p for p in (game / "override").glob("*" + ext)}
        files.update({p.stem.upper(): p for p in (game / "override").glob("*" + ext.lower())})
        for name in sorted(set(stock) | set(files)):
            if name in files:
                yield name, files[name].read_bytes(), "override"
            else:
                yield name, key.resolve(stock[name])[0], "key"

    used = collections.defaultdict(lambda: dict(cre=0, cre_override=0, effects=set()))
    for name, raw, origin in resources(CRE, ".CRE"):
        if raw[:8] == b"CRE V1.0" and len(raw) >= 0x2A:
            a = struct.unpack_from("<H", raw, 0x28)[0]
            used[a]["cre_override" if origin == "override" else "cre"] += 1
    for kind, ext in ((ITM, ".ITM"), (SPL, ".SPL"), (EFF, ".EFF")):
        for name, raw, _ in resources(kind, ext):
            for a in effects_animation_ids(raw, kind):
                used[a]["effects"].add(name)

    rows = {int(r["animation_id_decimal"]): r for r in
            csv.DictReader((ROOT / "sprite/index/sprite_animations.csv").open(encoding="utf-8-sig"))}
    families = collections.defaultdict(int)
    for r in csv.DictReader((ROOT / "sprite/index/sprite_families.csv").open(encoding="utf-8-sig")):
        families[r["animation_id"]] += int(r["resource_count"] or 0)

    shards_dir = game / "iee-assets/creature-sprites"
    cat_path = shards_dir / "CreatureSprites-XN.catalog"
    cat_sha = hashlib.sha256(cat_path.read_bytes()).hexdigest().upper()
    cat = registry.read_sealed_catalog_index(cat_path, cat_sha)
    routes = collections.defaultdict(set)
    for r in cat["directory"]:
        routes[r["animation_id"]].add(r["shard_index"])
    tasks = sorted({(si, str(shards_dir / Path(cat["shards"][si]["registry"]).name))
                    for s in routes.values() for si in s})
    with concurrent.futures.ProcessPoolExecutor(max_workers=16) as pool:
        shard_state = dict(pool.map(check_shard, tasks, chunksize=64))

    reasons = production_reasons()
    for st in shard_state.values():
        if st.get("state") == "no_table_motion":
            why = never_displayed(st["ref"]) or reasons.get(st["ref"])
            if why:
                st["state"], st["reason"] = "no_table_explained", why
    table, flagged = [], []
    for a in sorted(set(used) | {int(x, 16) for x in routes}):
        u = used.get(a, dict(cre=0, cre_override=0, effects=set()))
        r = rows.get(a, {})
        aid = f"0x{a:04X}"
        states = collections.Counter(shard_state[si].get("state", "error") for si in routes.get(aid, ()))
        stock_resources = families.get(aid, 0)
        if aid in routes:
            verdict = "upscaled+interpolated" if not states["no_table_motion"] and not states["error"] \
                else "upscaled, interpolation missing"
        elif a == 0:
            verdict = "0x0000 (no animation)"
        elif not stock_resources:
            verdict = "no stock sprite (nothing to display)"
        else:
            verdict = "NOT UPSCALED"
        table.append(dict(animation_id=aid, symbol=r.get("ids_symbol", ""), section=r.get("engine_section", ""),
                          cre=u["cre"], cre_override=u["cre_override"], effect_refs=len(u["effects"]),
                          stock_bam_resources=stock_resources, shards=sum(states.values()),
                          interpolated=states["interpolated"], static=states["static"],
                          no_table_explained=states["no_table_explained"],
                          no_table_motion=states["no_table_motion"], errors=states["error"], verdict=verdict))
        for si in routes.get(aid, ()):
            st = shard_state[si]
            if st.get("state") in ("no_table_motion", "no_table_explained", None):
                flagged.append(dict(animation_id=aid, shard_index=si, **{k: st.get(k) for k in
                                                                       ("ref", "version", "state", "reason", "error")}))
    with (out / "animations.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(table[0]))
        w.writeheader(); w.writerows(table)
    with (out / "shards-flagged.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["animation_id", "shard_index", "ref", "version", "state", "reason", "error"])
        w.writeheader(); w.writerows(flagged)
    shown = [t for t in table if t["cre"] or t["cre_override"] or t["effect_refs"]]
    summary = dict(catalog_sha256=cat_sha, catalog_animations=len(routes), shards=len(tasks),
                   shard_states=dict(collections.Counter(s.get("state", "error") for s in shard_state.values())),
                   used_animation_ids=len(shown),
                   verdict_used=dict(collections.Counter(t["verdict"] for t in shown)),
                   verdict_catalog=dict(collections.Counter(t["verdict"] for t in table if t["shards"])),
                   no_table_reasons=dict(collections.Counter(s.get("reason") for s in shard_state.values()
                                                             if s.get("state") == "no_table_explained")),
                   unexplained_shards=len({f["shard_index"] for f in flagged if f["state"] != "no_table_explained"}))
    (out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))
    for t in shown:
        if t["verdict"] not in ("upscaled+interpolated",):
            print(t["animation_id"], t["symbol"], t["verdict"], "CRE", t["cre"], "+ov", t["cre_override"],
                  "eff", t["effect_refs"], "BAM", t["stock_bam_resources"])


if __name__ == "__main__":
    main()
