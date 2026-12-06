"""Repack the existing open beta with localized install, uninstall and game menus."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

from build_volume_candidate import (
    BUILD, CHECKS, MOD, RELEASE, ROOT, TP2, WORKERS, checksums, json_bytes, require, sha,
    sha_bytes, transfer_entry, write_changed,
)
from prepare_alpha20_post_r16 import INSTALLER, SELECT, bind_gui, compile_gui
from prepare_alpha20_r20 import CATALOG_MARKER, INTERFACE
from project_patch_icons import RUNTIME, pin
from repack_local_candidate import verify_headers, verify_water_projection


VERSION = "0.1.0-beta.2"
RECEIPT = RELEASE / "manifests/local-archive-beta.2-r1.json"
MESSAGES = "bg2hd/tools/bg2hd-locales.txt"
LANGUAGES = MOD + "languages.json"
LUA = "bg2hd/options/M_BG2HDO.lua"
MENU = "bg2hd/options/BG2HDOPT.menu"
COMPONENT_REF = 100000
COMPONENT = re.compile(r"^BEGIN (?:~[^\r\n~]+~|@\d+)(\r?\n +DESIGNATED (\d+)\b)", re.M)
FIXED_LABELS = {
    0: ("core", ""), 100: ("mainMenu", " (x4)"), 110: ("selector", " (x4)"),
    120: ("hud", " (x4)"), 125: ("atlases", " (x4)"), 2999: ("sharedArchive", " (x4)"),
    4100: ("effects", " (x4)"), 4200: ("sprites", " (Q3m x2)"),
    4210: ("paperdolls", " (Q3m x2)"), 4300: ("movies", " (37)"),
    4310: ("itemDescriptions", " (x4)"), 4320: ("ground", " (x2)"), 6000: ("mapOpening", ""),
}


def read_catalog(data):
    head, *rows = [line.split("|") for line in data.decode("utf-8").splitlines() if line]
    require(len(head) == 13 and len(set(head[1:])) == 12, "Invalid locale header")
    catalogs = {locale: {} for locale in head[1:]}
    for key, *translations in rows:
        require(len(translations) == len(catalogs) and all(translations), f"Incomplete key: {key}")
        require(key not in catalogs["en_US"], f"Duplicate key: {key}")
        for locale, text in zip(catalogs, translations):
            require(sorted(re.findall(r"\{\d+\}|%d", text)) ==
                    sorted(re.findall(r"\{\d+\}|%d", translations[0])), f"Placeholder mismatch: {key}/{locale}")
            catalogs[locale][key] = text
    return catalogs


def component_name(component, messages):
    number, label, name = (component[k] for k in ("id", "label", "name"))
    if number in FIXED_LABELS:
        key, suffix = FIXED_LABELS[number]
        return messages[key] + suffix
    if label.startswith("custom-animation-"):
        area = label.rsplit("-", 1)[-1].upper()
        return area + " · " + messages[area]
    if label.startswith("overlay-"):
        return name.replace("technical overlay", messages["overlay"])
    match = re.fullmatch(r"((?:AR|OH)\d{4})( area animations)? \(([^)]+)\)", name)
    require(match is not None, f"Missing localized component mapping: {number} {name}")
    area, animation, detail = match.groups()
    if animation:
        return f"{area} · {messages['decor']} ({detail.replace('mixed ', '')})"
    return f"{area} ({detail.replace('day and night', messages['dayNight'])})"


def project_weidu(base, metadata, catalogs):
    languages = json.loads(metadata[LANGUAGES])["supported_game_languages"]
    require([entry["locale"] for entry in languages] == list(catalogs), "Locale order mismatch")
    components = json.loads(base.read(MOD + "components.json"))["components"]
    seen = set()

    def replace_component(match):
        number = int(match[2])
        require(number not in seen, f"Duplicate WeiDU component: {number}")
        seen.add(number)
        return f"BEGIN @{COMPONENT_REF + number}{match[1]}"

    tp2 = base.read(TP2).decode("utf-8")
    first, body = tp2.split("LANGUAGE ", 1)
    header, rest = ("LANGUAGE " + body).split("BEGIN ", 1)
    require(re.findall(r"^LANGUAGE ~[^~]+~ ~([^~]+)~", header, re.M) ==
            [entry["directory"] for entry in languages[:9]], "Existing WeiDU language indices changed")
    rest = COMPONENT.sub(replace_component, "BEGIN " + rest)
    require(seen == {entry["id"] for entry in components}, "TP2 component inventory differs from manifest")
    rest = rest.replace("~Install the shared area animation archive first.~", "@15")
    lines = []
    for entry in languages:
        locale, directory = entry["locale"], entry["directory"]
        messages = catalogs[locale]
        tra = f"bg2hd/tra/{directory}/setup.tra"
        lines.append(f"LANGUAGE ~{messages['native']}~ ~{directory}~ ~bg2hd/tra/english/setup.tra~ ~{tra}~")
        original = (RELEASE / tra).read_text(encoding="utf-8").rstrip()
        require(set(map(int, re.findall(r"^@(\d+) =", original, re.M))) == set(range(1, 20)),
                f"Invalid original WeiDU keys: {directory}")
        translated = [(COMPONENT_REF + item["id"], component_name(item, messages)) for item in components]
        require(all("~" not in name for _, name in translated), f"Invalid translated WeiDU name: {locale}")
        metadata[tra] = (original + "\n" + "".join(f"@{ref} = ~{name}~\n" for ref, name in translated)).encode()
    metadata[TP2] = (first + "\n".join(lines) + "\n\n" + rest).encode()


def project_options(base, build, metadata, catalogs):
    interface = json.loads(base.read(INTERFACE))
    runtime = json.loads(base.read(RUNTIME))
    for file in interface["game_options"]["files"]:
        member = file["package"]["path"]
        if member not in (LUA, MENU):
            continue
        data = (ROOT / file["source"]).read_bytes().replace(b"\r\n", b"\n")
        file["source_sha256_lf"] = sha_bytes(data)
        if member == LUA:
            previous = base.read(LUA)
            choices = re.search(rb"local customAnimations = \{\n(.*?)\n\}", previous, re.S)[1]
            keys = {key.decode() for key in re.findall(rb'area = "(\w+)"', choices)}
            require(keys <= catalogs["en_US"].keys(), "Missing game animation labels")
            require(data.count(CATALOG_MARKER) == 1 and data.count(b"-- BG2HD_LOCALES") == 1, "Missing Lua marker")
            data = data.replace(CATALOG_MARKER, b"local customAnimations = {\n" + choices + b"\n}")
            locales = ", ".join(json.dumps(locale) for locale in catalogs)
            lines = [f"localeOrder = {{ {locales} }}", "localized = {"]
            for locale, strings in catalogs.items():
                lines.append(f"    {locale} = {{")
                lines.extend(f"        {key} = {json.dumps(value, ensure_ascii=False)},"
                             for key, value in strings.items())
                lines.append("    },")
            lines.append("}")
            data = data.replace(b"-- BG2HD_LOCALES", "\n".join(lines).encode())
        metadata[member] = data
        file["package"] = dict(path=member, **pin(data))
        runtime["beta_reporter"]["core_files"][file["destination"]] = sha_bytes(data)
    interface["game_options"]["locales"] = list(catalogs)
    build["game_options"] = [file["package"] for file in interface["game_options"]["files"]]
    metadata[INTERFACE] = json_bytes(interface)
    metadata[RUNTIME] = json_bytes(runtime)


def package(output):
    manifest = json.loads(RECEIPT.read_bytes())
    parent = manifest["archive"].copy()
    source = ROOT / parent["path"]
    require(source.stat().st_size == parent["bytes"] and sha(source) == parent["sha256"],
            "The existing beta differs from its manifest")
    output.mkdir(parents=True, exist_ok=True)
    archive_path = output / source.name
    require(not archive_path.exists(), f"Candidate already exists: {archive_path}")
    metadata = {name: (RELEASE / name).read_bytes() for name in
                (INSTALLER, SELECT, MESSAGES, LANGUAGES, "docs/LOCALIZATION.md")}
    catalogs = read_catalog(metadata[MESSAGES])
    with ZipFile(source) as base:
        build = json.loads(base.read(BUILD))
        require(build["version"] == VERSION and build["revision"] == "r1", "Unexpected beta")
        project_weidu(base, metadata, catalogs)
        project_options(base, build, metadata, catalogs)
        gui = compile_gui(base, metadata, output)
        require(metadata[MESSAGES] in gui, "Missing embedded translation catalog")
        bind_gui(base, build, metadata, gui)
        launcher = output / "bootstrap.exe"
        subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(RELEASE / "tools/Build-BG2HDBootstrapLauncher.ps1"), "-ReleaseRoot", str(RELEASE),
                        "-OutputPath", str(launcher)], check=True)
        metadata["Install-BG2HD.exe"] = metadata["Uninstall-BG2HD.exe"] = launcher.read_bytes()
        build["bootstrap_launcher_sha256"] = build["uninstall_launcher_sha256"] = sha_bytes(launcher.read_bytes())
        build["localization"] = {"locales": list(catalogs), "source_archive_sha256": parent["sha256"]}
        metadata[BUILD] = json_bytes(build)
        expected = checksums(base)
        expected.update({name: sha_bytes(data) for name, data in metadata.items()})
        metadata[CHECKS] = "".join(f"{digest}  {name}\n" for name, digest in sorted(expected.items())).encode("ascii")
        for name, data in metadata.items():
            path = output / "projected" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        print(f"Assemblage de {VERSION} · {len(metadata)} fichiers localisés ou repointés", flush=True)
        with ZipFile(archive_path, "x") as archive, ThreadPoolExecutor(WORKERS) as pool:
            for index, name in enumerate(sorted(expected.keys() | {CHECKS}), 1):
                if name in metadata:
                    write_changed(archive, name, output / "projected" / name, sha_bytes(metadata[name]), pool)
                else:
                    transfer_entry(base, archive, base.getinfo(name), fixed_timestamp=True)
                if index % 5000 == 0:
                    print(f"{index} fichiers assemblés", flush=True)
    with ZipFile(archive_path) as archive:
        verify_headers(archive, expected)
        verify_water_projection(archive, {}, expected)
    subprocess.run(["pwsh", "-NoProfile", "-File", str(RELEASE / "tools/Test-BG2HD-Phase6BPackage.ps1"),
                    "-ArchivePath", str(archive_path)], check=True)
    digest = sha(archive_path)
    manifest["archive"].update(sha256=digest, bytes=archive_path.stat().st_size, members=len(expected) + 1)
    manifest["installer_gui"] = build["visual_installer"]
    manifest["localization_update"] = {
        "builder": "tools/prepare_beta_localization.py --output <staging>",
        "source_sha256": parent["sha256"], "languages": list(catalogs),
        "localized_components": len(re.findall(rb"^BEGIN @", metadata[TP2], re.M)),
        "game_launched": False,
    }
    (output / (archive_path.name + ".sha256")).write_text(f"{digest}  {archive_path.name}\n", encoding="ascii")
    (output / RECEIPT.name).write_bytes(json_bytes(manifest))
    print(digest, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    package(parser.parse_args().output.resolve())
