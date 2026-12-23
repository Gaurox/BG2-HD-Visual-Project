"""Compare a mod run with one or more r3 reference runs of the same route.

Reads evidence directories only; the game is not needed. Writes report.md and side by
side sheets. Exit code 1 when a step regressed or an unknown warning/error appeared.
"""
import argparse
import json
from pathlib import Path
import re
import sys

from PIL import Image, ImageChops, ImageDraw, ImageStat

CELL = (620, 349)
ROWS = 6
# HD events which a compatible run must still emit for the same modules and branches.
HD_EVENT = re.compile(r"final video frame presented|bridge transition began|video playback|playing closure"
                      r"|death rendering|returned to native terrain|native broken tiles released")


def signature(line):
    """Drop timestamps, paths and measures; keep resource names and animation ids."""
    line = re.sub(r"^\[[^\]]*\] ", "", line.strip())
    line = re.sub(r"[A-Za-z]:[/\\]\S*[/\\]", "", line)
    return re.sub(r"(?<![\w.])\d+(?:[.:/]\d+)*(?!\w)", "#", line)


def signatures(run):
    issues, events = set(), set()
    renderer = run / "renderer.log"
    for line in renderer.read_text(encoding="utf-8", errors="replace").splitlines():
        if re.search(r"\] \[(warning|error|critical)\]", line):
            issues.add("renderer " + signature(line))
        elif HD_EVENT.search(line):
            found = HD_EVENT.search(line)
            event = line[:found.start()].split("] ")[-1] + found[0]
            if "began: " in line:
                event += ": " + line.split("began: ")[1].split(",")[0]
            events.add(event)
    for log in run.glob("*.log"):
        if log.name in ("renderer.log", "WeiDU.log"):
            continue
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            # Lua errors, missing resources and pilot failures; the pilot's own traces otherwise vary.
            if re.search(r"ERROR|\[string |BG2HD_EXPRESS (error|timeout|rejected)", line):
                issues.add("engine " + signature(line))
    return issues, events


def components(run):
    log = run / "WeiDU.log"
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines() if log.is_file() else []
    return [line.strip() for line in lines if line.startswith("~")]


def outcomes(run):
    result = json.loads((run / "result.json").read_text(encoding="utf-8"))
    steps = {"route": (result["status"], result["duration_seconds"], result["error"])}
    for name, item in (result.get("branches") or {}).items():
        steps[name] = (item["status"], item["seconds"], item["error"])
    played = set(result.get("modules") or ())
    return steps, played | ({"X01–X05"} if result.get("save") else set())


def sheets(reference, run, out):
    names = sorted(path.name for path in run.glob("*.png") if (reference / path.name).is_file())
    differences = []
    for start in range(0, len(names), ROWS):
        page = names[start:start + ROWS]
        sheet = Image.new("RGB", (CELL[0] * 2, (CELL[1] + 16) * len(page)))
        draw = ImageDraw.Draw(sheet)
        for row, name in enumerate(page):
            pair = [Image.open(root / name).convert("RGB").resize(CELL) for root in (reference, run)]
            delta = sum(ImageStat.Stat(ImageChops.difference(*pair)).mean) / 3
            differences.append((round(delta, 1), name, start // ROWS + 1))
            top = row * (CELL[1] + 16)
            draw.text((4, top + 2), f"{name}   reference | run   delta={delta:.1f}", fill="white")
            for column, image in enumerate(pair):
                sheet.paste(image, (column * CELL[0], top + 16))
        sheet.save(out / f"sheet-{start // ROWS + 1:02d}.jpg", quality=88)
    missing = sorted(path.name for path in reference.glob("*.png") if not (run / path.name).is_file())
    return sorted(differences, reverse=True), missing


def section(title, lines):
    return [f"## {title} ({len(lines)})", ""] + [f"- {line}" for line in lines or ["Aucun"]] + [""]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="Evidence directory of the mod run")
    parser.add_argument("--reference", type=Path, nargs="+", required=True,
                        help="r3 reference runs; images come from the first, known warnings from all")
    parser.add_argument("--out", type=Path, help="Default <run>/compare")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    out = args.out or args.run / "compare"
    out.mkdir(parents=True, exist_ok=True)

    steps, modules = outcomes(args.run)
    base, base_modules = outcomes(args.reference[0])
    issues, events = signatures(args.run)
    known, per_reference = set(), []
    for reference in args.reference:
        reference_issues, reference_events = signatures(reference)
        known |= reference_issues
        per_reference.append(reference_events)
    # An event absent from one reference is not guaranteed by the route itself.
    expected = set.intersection(*per_reference)

    failed = [f"`{name}` : {status}, {error or 'sans message'}" for name, (status, _, error) in steps.items() if status != "OK"]
    skipped = sorted(set(base) - set(steps)) + sorted(base_modules - modules)
    new = sorted(issues - known)
    lost = sorted(expected - events)
    reference_components = components(args.reference[0])
    added = [line for line in components(args.run) if line not in reference_components]
    removed = [line for line in reference_components if line not in components(args.run)]
    differences, missing = sheets(args.reference[0], args.run, out)

    # Skipped steps explain lost events: they make the comparison partial, not failed.
    regressed = bool(failed or new or (lost and not skipped))
    verdict = "À EXAMINER" if regressed else "PARTIEL" if skipped else "AUCUNE RÉGRESSION DÉTECTÉE"
    report = [f"# Comparaison `{args.run.name}`", "",
              f"Référence : {', '.join(f'`{path.name}`' for path in args.reference)}. Verdict automatique : **{verdict}**. "
              "Les images restent à lire.", ""]
    report += section("Étapes en échec", failed)
    report += section("Étapes du témoin non jouées", skipped)
    report += section("Avertissements et erreurs nouveaux", new)
    report += section("Événements HD du témoin absents", lost)
    report += section("Composants WeiDU ajoutés", added)
    report += section("Composants WeiDU absents", removed)
    report += section("Captures du témoin absentes", missing)
    report += section("Captures, de la plus différente à la moins différente",
                      [f"{delta} · {name} · sheet-{page:02d}.jpg" for delta, name, page in differences])
    (out / "report.md").write_text("\n".join(report), encoding="utf-8")
    print(f"{verdict}: failed={len(failed)} new={len(new)} lost={len(lost)} skipped={len(skipped)} images={len(differences)}\n{out / 'report.md'}")
    raise SystemExit(1 if regressed else 0)


if __name__ == "__main__":
    main()
