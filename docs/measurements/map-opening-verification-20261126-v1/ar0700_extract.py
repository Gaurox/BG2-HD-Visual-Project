"""Extrait les huit présentations des rafales AR0700 des journaux historiques.

Usage : python -B ar0700_extract.py [journal.log ...] > fichier.csv
Sans argument, lit les rotations de config://bg2ee_game_root. Aucune entrée
clavier n'est consignée par ces deux sondes. L'empreinte porte sur les deux
lignes sources dans l'ordre vue, puis Demand, avec fins de ligne LF.
"""

import csv
import hashlib
from pathlib import Path
import re
import sys

SINCE = "2026-11-11 00:00:00.000"
UNTIL = "2026-11-24 20:54:36.000"
VIEW = b"Map wide-view burst telemetry: area=AR0700,"
DEMAND = b"Map PVR demand phase telemetry: area=AR0700,"
FIELDS = (
    "journal", "ligne_vue", "demarrage_local", "fin_capture_locale",
    "plan_prepare", "evenement", "vue_avant_declenchement", "sha256_paire",
    "offset", "frame", "largeur_monde", "hauteur_monde", "vue_fraiche",
    "intervalle_ms", "render_texture_cpu_ms", "tuiles", "nouvelles_pages_table",
    "soumissions_bc_octets", "demand_appels", "materialisations", "lectures",
    "lecture_processus_octets", "demand_ms", "creation_gl_cpu_ms",
    "upload_gl_cpu_ms", "residu_demand_ms",
)


def samples(line):
    return [row.split(",") for row in line.decode("ascii").split("samples=[")[1][:-1].split(";")]


def extract(path):
    started = plan = ""
    previous = b""
    with path.open("rb") as source:
        for number, raw in enumerate(source, 1):
            line = raw.rstrip(b"\r\n")
            stamp = line[1:24].decode("ascii", errors="replace")
            if b"Infinity Engine Enhancer initializing..." in line:
                started, plan = stamp, ""
            elif b"Map page B1 enabled: " in line:
                plan = line.split(b"Map page B1 enabled: ")[1].split(b",")[0].decode("ascii")
            if DEMAND in line and SINCE <= stamp <= UNTIL:
                match = re.search(rb"event=(\d+),", line)
                if VIEW not in previous or match[0] not in previous:
                    raise ValueError(f"{path.name}:{number} vue et Demand non appariés")
                before = re.search(rb"previousView=([^, ]+)", previous)[1].decode("ascii")
                digest = hashlib.sha256(previous + b"\n" + line + b"\n").hexdigest()
                for view, pvr in zip(samples(previous), samples(line), strict=True):
                    if view[0] != pvr[0]:
                        raise ValueError(f"{path.name}:{number} images non alignées")
                    offset, frame = view[0].split(":")
                    width, height = view[1].split("x")
                    yield (
                        path.name, number - 1, started, stamp, plan, int(match[1]),
                        before, digest, int(offset), int(frame), width, height,
                        view[2], view[3], view[4], view[5], view[6], view[9],
                        pvr[1], pvr[2], pvr[5], pvr[6], pvr[7], pvr[9], pvr[11],
                        pvr[12],
                    )
            previous = line


def main():
    if len(sys.argv) > 1:
        paths = list(map(Path, sys.argv[1:]))
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "pipeline/scripts"))
        from workspace_paths import get_path

        paths = sorted(get_path("bg2ee_game_root").glob("InfinityEngine-Enhancer*.log"))
    rows = sorted((row for path in paths for row in extract(path)), key=lambda row: (row[3], row[8]))
    if not rows:
        raise SystemExit("Aucune paire historique AR0700 dans ces journaux")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(FIELDS)
    writer.writerows(rows)


if __name__ == "__main__":
    main()
