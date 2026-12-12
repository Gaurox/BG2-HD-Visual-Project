"""Recalcule le temps de fonctionnement de BG2EE depuis le début du projet Codex."""

import argparse
import re
import winreg
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


PARIS = ZoneInfo("Europe/Paris")
PROJECT_START = datetime(2026, 8, 14, 1, 26, 9, tzinfo=PARIS)
APP_ID = 257350
LOG_LINE = re.compile(r"^\[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\] (.*)")


def find_steam_log():
    locations = (
        (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
    )
    for hive, key, value in locations:
        try:
            with winreg.OpenKey(hive, key) as registry_key:
                root, _ = winreg.QueryValueEx(registry_key, value)
        except OSError:
            continue
        log = Path(root) / "logs" / "gameprocess_log.txt"
        if log.is_file():
            return log
    raise ValueError("Journal Steam introuvable. Indiquer son chemin avec --log.")


def read_sessions(log):
    start = PROJECT_START.timestamp()
    add = f"AppID {APP_ID} adding PID "
    remove = f"Remove {APP_ID} from running list"
    first_stamp = session_start = last_end = None
    count = seconds = 0
    with log.open(encoding="utf-8-sig", errors="replace") as stream:
        for line in stream:
            match = LOG_LINE.match(line)
            if not match:
                continue
            timestamp, event = match.groups()
            if first_stamp is not None and not event.startswith((add, remove)):
                continue
            stamp = int(datetime.fromisoformat(timestamp).replace(tzinfo=PARIS).timestamp())
            if first_stamp is None:
                first_stamp = stamp
            if event.startswith(add) and session_start is None:
                session_start = stamp
            if event.startswith(remove) and session_start is not None:
                if stamp < session_start:
                    raise ValueError(f"Heure de fermeture antérieure au lancement dans le journal : {timestamp}")
                if stamp >= start:
                    count += 1
                    seconds += stamp - max(session_start, start)
                    last_end = stamp
                session_start = None
    if first_stamp is None or first_stamp > start:
        raise ValueError("Le journal ne couvre pas le début du projet. Fournir le journal complet avec --log.")
    return count, seconds, last_end, session_start is not None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, help="Chemin du journal Steam complet.")
    args = parser.parse_args()
    try:
        count, seconds, last_end, open_session = read_sessions(args.log or find_steam_log())
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    days, remaining_hours = divmod(hours, 24)
    last = datetime.fromtimestamp(last_end, PARIS).isoformat(sep=" ") if last_end is not None else "-"
    print(f"Vérification (Paris) : {datetime.now(PARIS):%Y-%m-%d %H:%M:%S}")
    print(f"Dernière fermeture (Paris) : {last}")
    print(f"Sessions terminées : {count}")
    print(f"Temps cumulé : {hours} h {minutes:02} min {seconds:02} s")
    print(f"Équivalent en jours : {days} j {remaining_hours:02} h {minutes:02} min {seconds:02} s")
    if open_session:
        print("Une session sans fermeture enregistrée reste hors du total.")


if __name__ == "__main__":
    main()
