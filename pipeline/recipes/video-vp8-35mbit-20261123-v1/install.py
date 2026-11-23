"""Install or roll back the verified VP8 movie lot on the configured dev game."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from build import ROOT, RUN, SELECTION, TARGET
from encode_release_movies import sha

sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from workspace_paths import get_path


def game_closed():
    tasks = subprocess.check_output(['tasklist', '/FO', 'CSV', '/NH'], text=True, errors='replace')
    if re.search(r'(?im)^"(?:baldur(?:real)?|bg2ee|infinityloader)\.exe"', tasks):
        raise RuntimeError('Fermer BG2EE et InfinityLoader avant de remplacer les vidéos.')


def checked_file(path, digest):
    if not path.is_file() or sha(path) != digest:
        raise ValueError(f'Identité inattendue : {path}')


def targets(game, row):
    name = row['destination']
    if not re.fullmatch(r'(?:lang/[a-z]{2}_[A-Z]{2}/)?movies/[A-Za-z0-9_]+\.wbm', name):
        raise ValueError(f'Destination vidéo inattendue : {name}')
    path = (game / name).resolve()
    if not path.is_relative_to(game):
        raise ValueError(f'Destination hors du jeu de dev : {path}')
    return path


def restore(game, backup, rows):
    game_closed()
    pending = []
    for row in rows:
        target = targets(game, row)
        original = backup / 'before' / row['destination']
        if not original.exists():
            checked_file(target, row['before_sha256'])
            continue
        checked_file(original, row['before_sha256'])
        retired = backup / 'retired-vp8' / row['destination']
        if target.exists():
            checked_file(target, row['after_sha256'])
            if retired.exists():
                raise FileExistsError(retired)
        pending.append((target, original, retired, row['before_sha256']))
    game_closed()
    for target, original, retired, expected in pending:
        if target.exists():
            retired.parent.mkdir(parents=True, exist_ok=True)
            target.rename(retired)
        original.rename(target)
        checked_file(target, expected)
    print(f'{len(rows)} vidéos d’origine vérifiées, {len(pending)} restaurées.')


def install(game, backup, run):
    game_closed()
    report = json.loads((run / 'verification.json').read_bytes())
    movies = report['movies']
    expected = {r['destination'] for r in json.loads(SELECTION.read_bytes())['movies']}
    if (len(movies) != len(expected) or {r['destination'] for r in movies} != expected
        or (report['codec'], report['target_video_bps']) != ('VP8', TARGET)):
        raise ValueError('Lot VP8 incomplet ou inattendu.')
    rows = []
    for movie in movies:
        target = targets(game, movie)
        source = run / 'assets' / movie['destination']
        checked_file(source, movie['sha256'])
        rows.append(dict(destination=movie['destination'], before_sha256=sha(target),
                         before_bytes=target.stat().st_size, after_sha256=movie['sha256'],
                         after_bytes=source.stat().st_size))
    backup.mkdir(parents=True, exist_ok=False)
    with (backup / 'receipt.json').open('x', encoding='utf-8') as receipt:
        json.dump({'codec': 'VP8', 'target_video_bps': TARGET, 'files': rows}, receipt, indent=2)
        receipt.write('\n')
    for row in rows:
        name = row['destination']
        stage = backup / 'staged' / name
        stage.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(run / 'assets' / name, stage)
        checked_file(stage, row['after_sha256'])
    game_closed()
    try:
        for row in rows:
            name = row['destination']
            target = targets(game, row)
            original = backup / 'before' / name
            original.parent.mkdir(parents=True, exist_ok=True)
            checked_file(target, row['before_sha256'])
            target.rename(original)
            (backup / 'staged' / name).rename(target)
            checked_file(target, row['after_sha256'])
    except BaseException:
        restore(game, backup, rows)
        raise
    print(f'{len(rows)} vidéos VP8 vérifiées dans le jeu, {sum(r["after_bytes"] for r in rows)} octets.')
    print(f'Sauvegarde : {backup}')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=('install', 'status', 'restore'))
    cli.add_argument('--run', type=Path, default=RUN)
    args = cli.parse_args()
    game = get_path('bg2ee_game_root', required=True).resolve()
    if not (game / 'chitin.key').is_file():
        raise ValueError(f'BG2EE introuvable : {game}')
    backup = game / 'iee-qa-backups' / args.run.name
    if args.action == 'install':
        install(game, backup, args.run)
        return
    rows = json.loads((backup / 'receipt.json').read_bytes())['files']
    if args.action == 'restore':
        restore(game, backup, rows)
        return
    active = 0
    for row in rows:
        target = targets(game, row)
        current = sha(target)
        if current == row['after_sha256']:
            checked_file(backup / 'before' / row['destination'], row['before_sha256'])
            active += 1
        elif current != row['before_sha256']:
            raise ValueError(f'Film divergent : {target}')
    print(f'{active}/{len(rows)} vidéos VP8 actives, contrôles SHA-256 OK.')


if __name__ == '__main__':
    main()
