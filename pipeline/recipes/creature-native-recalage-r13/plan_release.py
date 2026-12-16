"""Verify sources and emit the component 4200 delta for the validated sprite fixes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from run_creature_sprite_x2 import read_sealed_catalog_index


WORK = ROOT / ".work/clua-sprites-r13"
BASE_ZIP = ROOT / (
    "releases/BG2-HD-Upscale/dist-local/0.1.0-beta.2/"
    "BG2HD-0.1.0-beta.2-windows-local-r13-area-animations-x2-splash.zip")
BASE = "A48EECFE22FBB358B296293058264867A2D74311C1AB2C5CCD8BF14D9421F204"
TARGET = "04EF48D57E2AE823A798B7DF60EE2CB95F0F6949FC60AD87982203298B16AB5E"
CATALOG = "CreatureSprites-XN.catalog"
PAYLOAD = "bg2hd/payload/sprites-approved-creatures-x2/"
RUNS = ("skeleton-6403-full-v1", "character-old-full-v1", "monster-layered-full-v1",
        "monster-old-full-v1", "ogre-9000-full-v1")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-zip", type=Path, default=BASE_ZIP)
    parser.add_argument("--work", type=Path, default=WORK)
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    final_catalog = work / RUNS[-1] / CATALOG
    expected = read_sealed_catalog_index(final_catalog, TARGET)
    expected_members = {PAYLOAD + CATALOG}
    project = {PAYLOAD + CATALOG: {"source": str(final_catalog), "sha256": TARGET}}
    with ZipFile(args.base_zip) as archive:
        names = set(archive.namelist())
        original = archive.read(PAYLOAD + CATALOG)
        if sha256(original).hexdigest().upper() != BASE:
            raise ValueError("Le ZIP parent ne contient pas le catalogue 4200 attendu.")
        fingerprints = {}
        for line in archive.read("checksums.sha256").decode("utf-8-sig").splitlines():
            fingerprint, member = line.split("  ", 1)
            if member.startswith(PAYLOAD):
                fingerprints[member] = fingerprint.upper()
        for entry in expected["shards"]:
            filename = Path(entry["registry"]).name
            member = PAYLOAD + filename
            fingerprint = entry["sha256"]
            expected_members.add(member)
            if member in names and fingerprints.get(member) == fingerprint:
                continue
            paths = [work / run / "shards" / filename for run in RUNS]
            source = next((p for p in paths if p.is_file()), None)
            if source is None or sha256(source.read_bytes()).hexdigest().upper() != fingerprint:
                raise ValueError(f"Feuille locale manquante ou divergente : {filename}")
            project[member] = {"source": str(source), "sha256": fingerprint}
        remove = sorted(member for member in names - expected_members
                        if member.startswith(PAYLOAD)
                        and Path(member).name.startswith("CreatureSprites-XN-")
                        and member.endswith(".registry"))
    print(json.dumps({
        "component": 4200,
        "base_catalog_sha256": BASE,
        "catalog_sha256": TARGET,
        "keep_sheet_count": len(expected_members) - len(project),
        "replace_or_add": project,
        "remove": remove,
    }, indent=2))


if __name__ == "__main__":
    main()
