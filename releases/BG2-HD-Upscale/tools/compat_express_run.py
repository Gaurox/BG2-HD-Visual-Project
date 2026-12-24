"""Run the isolated r3 QA circuit from startup or its existing world HUD.

The full route loads Q-PROM-2 by name, checks UI, maps, combat, and the circus,
then creates and reloads a unique save. Individual stages remain available.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import time
import uuid

import compat_express_input as ui

MARGIN = 0.18
QA_ROOT = Path(__file__).resolve().parents[3] / "backups/compat-tests/2026-12-23-r3-express"
MODULES = ("ui", "maps", "events", "combat", "equipment", "protections")
# Destructive branches (compat-branches-r3.lua): each one reloads the seed first.
BRANCHES = ("gate", "worldmap", "basin", "adalon", "shipwreck", "lakebridge", "pit", "vines", "eyes",
            "carston", "spellhold", "dungeon", "tob", "warrior", "wards")
# Branches written for one mod: played on request only, on the witness too.
MOD_BRANCHES = ("fixpack-maps", "fixpack-sprites", "southernedge",
                "bggo-city", "bggo-wild", "bggo-elves", "bggo-tob", "bggo-bridge", "bggo-gate",
                "bggo-ar6100", "bggo-oh5400", "bggo-ar2806",
                "ub-myara", "dbg-jasper", "summon-gate", "spell-visuals", "iwd-spells",
                "kelsey", "tidings", "luremaster", "questpack", "wheels", "rogue", "atweaks", "hidden-options", "deepgardens",
                "ir-shields", "tr-creatures",
                "ctb-candlekeep", "ctb-quests", "ctb-isles", "ctb-hlondeth", "ctb-dungeon", "denoised-water1", "denoised-water2", "denoised-water3", "denoised-dry",
                "ctb-night", "ctb-chores", "ctb-worldmap", "wmp-look", "wmp-trip", "wmp-tob")
REPORT_STEPS = {"state", "gearcheck", "demoncheck", "equipmentcheck", "protectcheck", "capsulecheck"}


def open_console():
    ui.activate(ui.game_window())
    ui.key(0x11)
    time.sleep(0.06)
    ui.tap(0x20)
    time.sleep(0.06)
    ui.key(0x11, True)
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline and not console_visible():
        time.sleep(0.06)


def console_visible():
    image = ui.ImageGrab.grab().convert("RGB")
    image.thumbnail((1280, 720))
    # Stable frame samples from the r3 debug entry at the tested QA window size.
    default = {(260, 620): (111, 95, 73), (300, 650): (155, 133, 105),
               (720, 650): (155, 136, 105), (923, 651): (165, 143, 106)}
    # Infinity UI++ replaces the entry with its own panel at the top left.
    infinity = {(44, 44): (236, 219, 155), (54, 52): (201, 179, 94), (90, 56): (121, 105, 62),
                (100, 44): (110, 92, 52), (125, 65): (93, 9, 0), (278, 432): (90, 8, 0)}
    return any(all(max(abs(a-b) for a,b in zip(image.getpixel(point), color)) < 22
                   for point, color in samples.items()) for samples in (default, infinity))


def console(text):
    ui.activate(ui.game_window())
    if not console_visible():
        for _ in range(2):
            open_console()
            if console_visible():
                break
        if not console_visible():
            raise RuntimeError("Debug entry did not open; check the QA window layout")
    ui.type_text(text)
    ui.tap(0x0D)
    time.sleep(MARGIN)


class Route:
    def __init__(self, game, evidence):
        self.game = game
        self.log = game / "InfinityLoader-startup.log"
        self.evidence = evidence
        evidence.mkdir(parents=True, exist_ok=True)
        self.start = self.log.stat().st_size
        self.renderer_start = self.renderer_offset()
        self.branch_results = {}

    def new_log(self):
        with self.log.open("rb") as stream:
            stream.seek(self.start)
            return stream.read().decode("utf-8", "replace")

    def screenshot(self, name):
        if console_visible():
            ui.tap(0x1B)
            time.sleep(MARGIN)
        image = ui.ImageGrab.grab()
        image.thumbnail((1280, 720))
        image.save(self.evidence / (name + ".png"))

    def expect(self, needle, limit=15, poll=False):
        deadline = time.monotonic() + limit
        while time.monotonic() < deadline:
            log = self.new_log()
            if needle in log:
                return
            if "BG2HD_EXPRESS error" in log or "BG2HD_EXPRESS timeout" in log:
                raise RuntimeError(log.split("BG2HD_EXPRESS")[-1])
            if poll:
                ui.activate(ui.game_window())
                ui.tap(0x77)  # F8, QA poll without opening console
            time.sleep(MARGIN)
        self.screenshot("timeout")
        raise TimeoutError(needle)

    def command(self, name, arrival=None, delay=MARGIN):
        token = name + "-" + uuid.uuid4().hex[:6]
        console(f'BG2HDQA_Run("{token}","{name}")')
        self.expect(f"queued {token} {name}")
        if console_visible():
            ui.tap(0x1B)
        if arrival:
            self.expect(f"arrived {token} {arrival}", limit=30, poll=True)
        elif name not in REPORT_STEPS:
            self.expect(f"done {token}", limit=25, poll=True)
        time.sleep(delay)
        print(f"{name}: acknowledged", flush=True)

    def hotkey_command(self, name, arrival=None):
        start = self.log.stat().st_size
        ui.activate(ui.game_window())
        ui.tap(0x7B if name == "state" else 0x7A)  # F12 state / F11 route
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            with self.log.open("rb") as stream:
                stream.seek(start)
                response = stream.read().decode("utf-8", "replace")
            match = re.search(r"queued (key\d+) (\w+)", response)
            if match:
                token, actual = match.groups()
                if actual != name:
                    raise RuntimeError(f"Expected route step {name}, got {actual}")
                break
            if "busy hotkey" in response or "rejected " in response:
                raise RuntimeError(response)
            time.sleep(MARGIN)
        else:
            raise TimeoutError(f"Route hotkey {name}")
        if arrival:
            self.expect(f"arrived {token} {arrival}", limit=30, poll=True)
        elif name not in REPORT_STEPS:
            self.expect(f"done {token}", limit=25, poll=True)
        time.sleep(MARGIN)
        print(f"{name}: acknowledged", flush=True)

    def renderer_offset(self):
        return (self.game / "InfinityEngine-Enhancer.log").stat().st_size

    def renderer_expect(self, marker, offset, limit=15):
        markers = (marker,) if isinstance(marker, str) else marker
        renderer = self.game / "InfinityEngine-Enhancer.log"
        deadline = time.monotonic() + limit
        while time.monotonic() < deadline:
            with renderer.open("rb") as stream:
                stream.seek(offset)
                fresh = stream.read()
            if any(name.encode("ascii") in fresh for name in markers):
                return
            time.sleep(MARGIN)
        self.screenshot("timeout-renderer")
        raise TimeoutError(marker)

    def map_module(self, send):
        offset = self.renderer_offset()
        send("arnise", "AR1300")
        send("bridgeview")
        self.renderer_expect("AR1300 BRIDGE01 rendered state acquired:", offset)
        for index in (1, 2):
            offset = self.renderer_offset()
            send("bridgetoggle")
            self.renderer_expect("AR1300 bridge transition began:", offset)
            self.screenshot(f"M-MAPS-bridge-{index}")
        send("oilroom", "AR0413")
        send("oilview")
        self.screenshot("M-MAPS-oilroom")

    def combat_module(self, send):
        send("demon")
        self.screenshot("M-COMBAT-demon")
        offset = self.renderer_offset()
        send("demoncast")
        # Cosmetic Enhancements draws the fireball with its own BAMs, unknown to the HD log: look at the capture.
        if (self.game / "override" / "dtkfirb.pro").exists():
            time.sleep(1.5)
        else:
            self.renderer_expect(("FIREBAT", "Y31N053"), offset)  # second: fireball of Spell Revisions
        self.screenshot("M-COMBAT-fireball")
        send("demonend")
        send("demoncheck")
        self.expect("demon dead=true")
        self.screenshot("M-COMBAT-death")

    def event_module(self, send):
        offset = self.renderer_offset()
        send("traproom", "AR1504")
        send("trapview")
        send("trapfire")
        self.renderer_expect("AR1504 bridge transition began: closing", offset)
        self.screenshot("M-EVENTS-trap-close")
        self.renderer_expect("AR1504 bridge transition began: opening", offset)
        self.screenshot("M-EVENTS-trap-open")
        send("carston", "AR3017")
        send("glassview")
        offset = self.renderer_offset()
        send("glassbreak")
        self.renderer_expect("AR3017 GLASS01 native broken tiles released", offset)
        self.screenshot("M-EVENTS-glass")
        send("capsules", "AR3021")
        send("capsuleview")
        offset = self.renderer_offset()
        send("capsuleopen")
        self.checked_report(send, "capsulecheck", "capsules first=", ("first=true", "second=true"))
        self.renderer_expect("AR3021 bridge transition began: opening", offset)
        self.screenshot("M-EVENTS-capsules")

    def checked_report(self, send, command, prefix, required):
        """Use only the report emitted by this specific state check."""
        send(command)
        reports = [line for line in self.new_log().splitlines() if prefix in line]
        if not reports:
            raise RuntimeError(f"Missing {prefix} report")
        report = reports[-1]
        if not all(value in report for value in required):
            raise RuntimeError(f"Unexpected state: {report}; expected {required}")
        return report

    def equipment_module(self, send):
        send("equipmentsetup")
        send("equipmentstaff")
        self.checked_report(send, "equipmentcheck", "equipment selected=", ("selected=36", "armor=true", "cloak=true", "staff=true"))
        self.screenshot("M-EQUIPMENT-staff")
        send("equipmentdual")
        self.checked_report(send, "equipmentcheck", "equipment selected=", ("selected=35", "katana=true", "dagger=true"))
        self.screenshot("M-EQUIPMENT-dual")
        send("equipmentbow")
        self.checked_report(send, "equipmentcheck", "equipment selected=", ("selected=11", "bow_ready=true", "arrows_used=false"))
        self.screenshot("M-EQUIPMENT-bow")
        send("equipmenttarget")
        send("equipmentshot")
        self.checked_report(send, "equipmentcheck", "equipment selected=", ("selected=11", "bow_ready=true", "arrows_used=true"))
        self.screenshot("M-EQUIPMENT-shot")
        send("equipmentcleanup")
        send("equipmentrestore")
        self.checked_report(send, "equipmentcheck", "equipment selected=", ("selected=35", "katana=true", "shield=true"))
        self.screenshot("M-EQUIPMENT-restored")

    def protection_module(self, send):
        send("protectglobe")
        self.checked_report(send, "protectcheck", "protection globe=", ("globe=true",))
        self.screenshot("M-PROTECTIONS-globe")
        send("protecthit")
        self.checked_report(send, "protectcheck", "protection globe=", ("globe=true", "no_drop=true"))
        send("protectthrust")
        self.checked_report(send, "protectcheck", "protection globe=", ("globe=false",))
        self.screenshot("M-PROTECTIONS-globe-removed")
        send("protectdeflection")
        report = self.checked_report(send, "protectcheck", "protection globe=", ("globe=false",))
        if not re.search(r"deflection=[1-9]\d*\b", report):
            raise RuntimeError(f"Expected a positive spell-deflection stat: {report}")
        before = int(re.search(r"charges=(\d+)", report).group(1))
        self.screenshot("M-PROTECTIONS-deflection")
        send("protecthit")
        report = self.checked_report(send, "protectcheck", "protection globe=", ("no_drop=true",))
        if not re.search(r"deflection=[1-9]\d*\b", report):
            raise RuntimeError(f"Expected remaining spell deflection after the projectile: {report}")
        after = int(re.search(r"charges=(\d+)", report).group(1))
        if not 0 < after < before:
            raise RuntimeError(f"Spell-deflection charges did not decrease: {before} -> {after}")
        self.screenshot("M-PROTECTIONS-deflection-hit")
        send("protectruby")
        self.checked_report(send, "protectcheck", "protection globe=", ("deflection=0",))
        self.screenshot("M-PROTECTIONS-deflection-removed")

    def run(self, announce=True, native=False, modules=()):
        send = self.hotkey_command if native else self.command
        send("state")
        if "area=AR0700" not in self.new_log() or "party=2" not in self.new_log() or "teleka=0" not in self.new_log():
            raise RuntimeError("Expected the two-member pre-Kalah Promenade checkpoint")
        self.screenshot("X01-prom")
        send("docks", "AR0300")
        send("night")
        self.screenshot("X02-night")
        send("day")
        self.screenshot("X02-day")
        if "maps" in modules:
            self.map_module(send)
        if "events" in modules:
            self.event_module(send)
        send("arena", "AR1100")
        send("gear")
        send("equip")
        self.screenshot("X03-ground")
        send("pickup")
        send("gearcheck")
        if "gear weapon=false shield=true helmet=true" in self.new_log():
            # FillSlot can leave the fist selected. This action was verified in game.
            console('C:Eval("SelectWeaponAbility(SLOT_WEAPON,0)",0)')
            time.sleep(MARGIN)
            self.command("gearcheck")
        self.expect("gear weapon=true shield=true helmet=true")
        send("ogre")
        send("cast")
        self.screenshot("X03-combat")
        if "combat" in modules:
            self.combat_module(send)
        if "equipment" in modules:
            self.equipment_module(send)
        if "protections" in modules:
            self.protection_module(send)
        send("circus", "AR0606")
        self.screenshot("X04-kalah-initial")
        if announce:
            print("X04: finish the native dialogue, then use defeat if needed.", flush=True)

    def pulse(self):
        ui.activate(ui.game_window())
        ui.tap(0x79)  # F10, native QA UI pump
        time.sleep(MARGIN)

    def pump_until(self, marker, limit=30, screens=None, skip_intro=False):
        start = time.monotonic()
        seen = set()
        while time.monotonic() - start < limit:
            log = self.new_log()
            if "BG2HD_EXPRESS ui error" in log:
                raise RuntimeError(log.split("BG2HD_EXPRESS ui error")[-1].splitlines()[0])
            for event, name in (screens or {}).items():
                if event in log and event not in seen:
                    self.screenshot(name)
                    seen.add(event)
            if marker in log:
                return
            intros = log.count("BG2HD_EXPRESS ui intro")
            self.pulse()
            # Skip intro only after giving the UI pump a chance to identify the
            # current menu/world. In-game reloads must never toggle Esc menus.
            if skip_intro:
                # Only a report of this very pulse counts: one Escape too many quits from the title menu of Infinity UI++.
                fresh = time.monotonic() + 1
                while time.monotonic() < fresh:
                    if self.new_log().count("BG2HD_EXPRESS ui intro") > intros:
                        ui.activate(ui.game_window())
                        ui.tap(0x1B)
                        time.sleep(0.8)
                        break
                    time.sleep(0.05)
        self.screenshot("timeout-ui")
        raise TimeoutError(marker)

    def title(self):
        """Title pages and character creation, from a fresh launch only."""
        ui.activate(ui.game_window())
        ui.tap(0x76)  # F7, title task
        self.pump_until("ui title-start", limit=60, skip_intro=True)
        self.screenshot("T01-start")
        self.pump_until("ui title-ready", limit=40, screens={
            f"ui title-{name}": f"T{index:02d}-{name}"
            for index, name in enumerate(("soa", "tob", "bp", "single", "chargen", "gender"), 2)})

    def ui_task(self, task, name=None, modules=None):
        args = f'"{task}"' + (f',"{name}"' if name else "")
        if modules is not None:
            args += f',"{",".join(modules)}"'
        console(f"BG2HDQA_UI({args})")
        self.expect(f"ui task {task}")
        if console_visible():
            ui.tap(0x1B)

    def full(self, save_name, modules=()):
        started = time.monotonic()
        # If already on the world's HUD or in the main menu, F9 restarts seed selection.
        self.seed()
        self.ui_task("inspect", save_name, modules)
        self.pump_until("ui inspect-ready", screens={
            "ui options-ready": "X01-options", "ui inventory-ready": "X01-inventory",
            "ui map-ready": "X01-map", "ui worldmap-ready": "X01-worldmap",
            "ui record-ready": "M-UI-record", "ui mage-ready": "M-UI-mage",
            "ui journal-ready": "M-UI-journal",
        })
        self.run(announce=False, native=True, modules=modules)
        renderer = self.game / "InfinityEngine-Enhancer.log"
        with renderer.open("rb") as stream:
            stream.seek(0, 2)
            renderer_start = stream.tell()
        self.pump_until("queued auto-defeat defeat")
        self.pump_until("SPRITE_IS_DEADKalahIllusion", limit=25)
        self.renderer_expect("Kalah final video frame presented: 158/158", renderer_start, limit=45)
        self.expect("arrived auto-defeat AR0607", limit=30, poll=True)
        self.pump_until("ui recruit-ready", limit=30)
        self.screenshot("X04-recruit")
        self.pump_until("ui outside-ready")
        self.expect("arrived auto-exit AR0700")
        self.screenshot("X04-exit")
        self.pump_until("ui save-ready")
        self.screenshot("X05-save")
        self.pump_until("ui reload-ready", limit=30)
        states = re.findall(r"state area=AR0700 x=\d+ y=\d+ party=3 chapter=1 teleka=1 circus=(\d+)", self.new_log())
        if not states or int(states[-1]) <= 0:
            raise RuntimeError("Reloaded save did not preserve the completed circus quest")
        self.screenshot("X05-reloaded")
        print(f"Full route complete in {time.monotonic() - started:.1f} s", flush=True)

    def seed(self):
        ui.activate(ui.game_window())
        ui.tap(0x78)
        self.pump_until("ui seed-ready", limit=60, skip_intro=True)

    def branch_screenshot(self, name):
        try:
            ui.activate(ui.game_window())
        except RuntimeError as error:
            print(f"capture {name} skipped: {error}", flush=True)
            return
        image = ui.ImageGrab.grab(ui.window_rect())
        image.thumbnail((1280, 720))
        image.save(self.evidence / (name + ".png"))

    def branches(self, names):
        """Pump the declarative Lua branches; a failure never prevents the next branch."""
        results = self.branch_results
        results.update((name, {"status": "NOT RUN", "seconds": 0, "error": None, "steps": []}) for name in names)
        position = self.log.stat().st_size
        console(f'BG2HDQA_RunBranches("{",".join(names)}")')
        if console_visible():
            ui.tap(0x1B)
        renderer = self.game / "InfinityEngine-Enhancer.log"
        current, media, buffer = None, None, b""
        renderer_start = self.renderer_offset()
        began = last_event = time.monotonic()
        while True:
            with self.log.open("rb") as stream:
                stream.seek(position)
                chunk = stream.read()
            position += len(chunk)
            *lines, buffer = (buffer + chunk).split(b"\n")
            for raw in lines:
                line = raw.decode("utf-8", "replace").strip()
                if "BG2HD_BRANCH " not in line:
                    continue
                last_event = time.monotonic()
                event, _, detail = line.split("BG2HD_BRANCH ", 1)[1].partition(" ")
                if event == "begin":
                    current, media, began, trace = detail, None, last_event, []
                elif event == "step":
                    trace.append(f"{last_event - began:.1f} {detail.split(' ', 1)[1]}")
                elif event in ("dialog", "chapter", "check"):
                    trace.append(f"{last_event - began:.1f} {event} {detail}")
                elif event == "mark":
                    renderer_start = self.renderer_offset()
                elif event == "movie":
                    trace.append(f"{last_event - began:.1f} movie skipped {detail}")
                    ui.post_tap(0x1B)
                elif event == "media":
                    media = detail.encode("ascii")
                elif event == "shot":
                    self.branch_screenshot(f"B-{current}-{detail}")
                    ui.post_tap(0x74)  # F5, capture done
                elif event == "end":
                    name, status, *reason = detail.split(" ", 2)
                    results[name] = {"status": status, "seconds": round(last_event - began, 1),
                                     "error": reason[0] if reason else None, "steps": trace}
                    media = None
                    if status != "OK":
                        self.branch_screenshot(f"B-{name}-failed")
                    print(f"branch {name}: {status} {results[name]['seconds']} s {results[name]['error'] or ''}", flush=True)
                elif event in ("unknown", "error"):
                    raise RuntimeError(line)
                elif event == "all":
                    return results
            if media:
                with renderer.open("rb") as stream:
                    stream.seek(renderer_start)
                    if media in stream.read():
                        media = None
                        ui.post_tap(0x74)  # F5, renderer marker confirmed
            if time.monotonic() - last_event > 90:
                self.branch_screenshot("timeout-branches")
                if current:
                    results[current].update(status="FAILED", error="no progress for 90 s", steps=trace)
                raise TimeoutError(f"No branch progress in {current}")
            ui.post_tap(0x75)  # F6, branch pump
            time.sleep(0.06)

    def clicks(self, batches):
        ui.activate(ui.game_window())
        for x, y, count, delay in batches:
            for _ in range(count):
                ui.click(x, y)
                time.sleep(delay)

    def run_stage(self, stage, save_name, modules=(), branches=()):
        if stage == "full":
            self.full(save_name, modules)
        elif stage == "title":
            self.title()
        elif stage == "branches":
            self.seed()
        elif stage == "route":
            self.run()
        elif stage == "recruit":
            # Start on Kalah's first dying dialogue in AR0607, after the video.
            self.clicks([(605, 640, 4, .65), (510, 542, 2, .65),
                         (605, 640, 11, .65), (542, 509, 2, .65),
                         (605, 640, 6, .65), (465, 525, 2, .65)])
            time.sleep(2)
            self.command("state")
            self.expect("party=3 chapter=1 teleka=1")
            self.screenshot("X04-recruit")
        elif stage == "exit":
            self.ui_task("outside")
            self.pump_until("ui outside-ready")
            self.expect("arrived auto-exit AR0700")
            self.screenshot("X04-exit")
        elif stage == "save":
            # Start on the native Save screen, new save at the top.
            self.clicks([(896, 178, 1, .8)])
            ui.type_text(save_name)
            time.sleep(.3)
            self.clicks([(726, 404, 1, 2)])
            self.screenshot("X05-save")
        elif stage == "reload":
            # Start on the native Load screen, the newly created slot at the top.
            self.clicks([(425, 87, 1, 1.6), (787, 630, 2, 1.6)])
            self.command("state")
            if "area=AR0700" not in self.new_log() or "party=3 chapter=1 teleka=1" not in self.new_log():
                raise RuntimeError("Expected the completed circus save")
            self.screenshot("X05-reloaded")
        if branches:
            self.branches(branches)
            failed = [name for name, item in self.branch_results.items() if item["status"] != "OK"]
            if failed:
                raise RuntimeError("Failed branches: " + ", ".join(failed))


def still_camera(settings):
    """The pointer resting on a window edge scrolls the area and loses the framed door."""
    if settings.is_file():
        text = settings.read_bytes()
        settings.write_bytes(re.sub(rb"('Mouse Scroll Speed',')\d+'", rb"\g<1>0'", text))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--game-root", type=Path, default=QA_ROOT / "game")
    parser.add_argument("--evidence", type=Path, help="New directory, default <stage>-<date> beside the QA game")
    parser.add_argument("--stage", choices=["full", "route", "recruit", "exit", "save", "reload", "branches", "title"], default="full")
    parser.add_argument("--save-name", default="Q-EXPRESS-R3-" + time.strftime("%Y%m%d-%H%M%S"))
    parser.add_argument("--modules", nargs="+", choices=MODULES, default=[], help="Optional independent coverage extensions (full route only)")
    parser.add_argument("--branches", nargs="+", choices=("all",) + BRANCHES + MOD_BRANCHES, default=[],
                        help="Destructive branches, each from the seed: after X05 (full) or alone (--stage branches)")
    args = parser.parse_args()
    if args.evidence is None:
        args.evidence = args.game_root.resolve().parent / (args.stage + "-" + time.strftime("%Y%m%d-%H%M%S"))
    if args.stage == "branches" and not args.branches:
        args.branches = ["all"]
    if args.branches and args.stage not in ("full", "branches"):
        parser.error("--branches requires --stage full or branches")
    selected_branches = tuple(name for name in BRANCHES if name in args.branches or "all" in args.branches)
    selected_branches += tuple(name for name in MOD_BRANCHES if name in args.branches)
    if args.modules and args.stage != "full":
        parser.error("--modules requires --stage full")
    if args.stage in ("full", "branches", "title"):
        if not re.fullmatch(r"Q-EXPRESS-R3-[A-Za-z0-9-]+", args.save_name):
            parser.error("The full route requires a unique Q-EXPRESS-R3-* save name")
        if args.evidence.exists() and any(args.evidence.iterdir()):
            parser.error("Choose a new evidence directory for this run")
        game = args.game_root.resolve()
        engine = game / "engine.lua"
        name = re.search(r'engine_name = "(BG2EE - BG2HD r3 (?:Express QA|QA [A-Za-z0-9-]+))"',
                         engine.read_text(encoding="utf-8", errors="replace") if engine.is_file() else "")
        if name:
            ui.TITLE = name[1]  # clones of compat_clone.py have their own title and profile
        else:
            parser.error("The full route requires the isolated, explicitly titled QA copy")
        probes = {Path(__file__).with_name("compat-express-r3.lua"): game / "override/M_QAEXP.lua",
                  Path(__file__).with_name("compat-branches-r3.lua"): game / "override/M_QAEXT.lua"}
        try:
            ui.game_window()
        except RuntimeError as error:
            if "found 0" not in str(error):
                raise
            for probe, installed in probes.items():
                shutil.copyfile(probe, installed)
            still_camera(Path.home() / "Documents" / ui.TITLE / "Baldur.lua")
            # With redirected handles the loader stops on "InitFPrint failed (9)": give it a console.
            subprocess.Popen([str(game / "InfinityLoader.exe")], cwd=game,
                             creationflags=subprocess.CREATE_NEW_CONSOLE)
            deadline = time.monotonic() + 45
            while time.monotonic() < deadline:
                try:
                    ui.game_window()
                    break
                except RuntimeError:
                    time.sleep(MARGIN)
            else:
                raise TimeoutError("QA game window")
        else:
            if any(not installed.is_file() or installed.read_bytes() != probe.read_bytes()
                   for probe, installed in probes.items()):
                parser.error("Close the QA game before restarting with the updated probe")
    route = Route(args.game_root, args.evidence)
    selected_modules = tuple(name for name in MODULES if name in args.modules)
    started = time.monotonic()
    error = None
    try:
        route.run_stage(args.stage, args.save_name, selected_modules, selected_branches)
    except BaseException as exc:
        error = str(exc) or type(exc).__name__
        raise
    finally:
        (route.evidence / (args.stage + ".log")).write_text(route.new_log(), encoding="utf-8")
        if args.stage in ("full", "branches", "title"):
            with (route.game / "InfinityEngine-Enhancer.log").open("rb") as stream:
                stream.seek(route.renderer_start)
                (route.evidence / "renderer.log").write_bytes(stream.read())
            shutil.copyfile(route.game / "WeiDU.log", route.evidence / "WeiDU.log")
            result = {
                "status": "OK" if error is None else "FAILED",
                "modules": selected_modules,
                "seed": "Q-PROM-2",
                "save": args.save_name if args.stage == "full" else None,
                "branches": route.branch_results,
                "duration_seconds": round(time.monotonic() - started, 1),
                "error": error,
            }
            (route.evidence / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
