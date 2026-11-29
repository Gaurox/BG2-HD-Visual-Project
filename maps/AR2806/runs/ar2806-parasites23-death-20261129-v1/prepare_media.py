"""Prepare P2 and P3 death media using the validated P1 encoder."""

import importlib.util
import json
from pathlib import Path

RUN = Path(__file__).resolve().parent
P1_RUN = RUN.with_name("ar2806-parasite1-death-20261129-v1")
spec = importlib.util.spec_from_file_location("ar2806_death_encoder", P1_RUN / "prepare_media.py")
encoder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(encoder)


def main():
    parasites = {f"CREAT{n}": encoder.prepare_one(n, RUN) for n in (2, 3)}
    report = {"schema_version": 1, "area": "AR2806", "kind": "death", "parasites": parasites}
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
