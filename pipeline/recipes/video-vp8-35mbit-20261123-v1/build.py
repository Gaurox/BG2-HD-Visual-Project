"""Encode and verify the alpha.15 cinematic selection in VP8 at 3.5 Mbit/s."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import shutil
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'releases/BG2-HD-Upscale/tools'))
import encode_release_movies as encoder

SELECTION = encoder.RELEASE / 'manifests/movie-release-candidate.json'
RUN = ROOT / 'video/.work/vp8-35mbit-all-20261123-v1'
TARGET = 3_500_000


def audio_timestamps(path):
    return subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'a:0',
                                    '-show_entries', 'packet=pts_time,duration_time', '-of', 'csv=p=0', str(path)])


def reuse_accepted(row):
    key = row['asset_key']
    if key not in ('movie:default:INTRO', 'movie:default:OUTRO'):
        return
    name = row['destination']
    test = RUN.parent / f'vp8-35mbit-{Path(name).stem}-20261123-v1' / 'verification.json'
    candidate = encoder.json_file(test)
    source = ROOT / candidate['source']
    if encoder.sha(source) != candidate['sha256'] or candidate['target_video_bps'] != TARGET:
        raise ValueError(f'Accepted movie differs: {name}')
    target = RUN / 'assets' / name
    receipt = encoder.RUN / (key.replace(':', '-') + '.json')
    if not target.exists() and not receipt.exists():
        shutil.copyfile(source, target)
        candidate['source'] = target.relative_to(ROOT).as_posix()
        with receipt.open('x', encoding='utf-8') as file:
            json.dump(candidate, file, indent=2)


def convert(old):
    key, name = old['asset_key'], old['destination']
    result = encoder.encode((key, ROOT / old['video_master'], ROOT / old['audio_source'], Path(name)))
    if (result['frames'], result['audio_present'], result['audio_unchanged']) != (
            old['frames'], old['audio_present'], old['audio_unchanged']):
        raise ValueError(f'Frames or audio differ: {key}')
    if abs(result['duration_s'] - old['duration_s']) > .002:
        raise ValueError(f'Duration differs: {key}')
    if old['audio_present'] and audio_timestamps(ROOT / result['source']) != audio_timestamps(ROOT / old['source']):
        raise ValueError(f'Audio timing differs from alpha.15: {key}')
    return result


def main():
    started = perf_counter()
    encoder.DIST = RUN
    encoder.RUN = RUN / 'encode'
    encoder.TARGET = TARGET
    encoder.RUN.mkdir(parents=True, exist_ok=True)
    selection = encoder.json_file(SELECTION)['movies']
    if len(selection) != 37 or len({row['destination'].casefold() for row in selection}) != 37:
        raise ValueError('Unexpected cinematic selection')
    for row in selection:
        (RUN / 'assets' / row['destination']).parent.mkdir(parents=True, exist_ok=True)
        reuse_accepted(row)
    results = []
    failures = []
    order = sorted(selection, key=lambda row: row['frames'], reverse=True)
    with ThreadPoolExecutor(max_workers=encoder.WORKERS) as pool:
        jobs = {pool.submit(convert, row): row['asset_key'] for row in order}
        for future in as_completed(jobs):
            try:
                result = future.result()
            except Exception as error:
                failures.append(jobs[future])
                print(f'{jobs[future]}: {error}', file=sys.stderr, flush=True)
                continue
            results.append(result)
            print(f'Verified {len(results)}/37 ({perf_counter() - started:.0f} s)', flush=True)
    if failures:
        raise RuntimeError(f'Failed to verify {len(failures)} movies: {", ".join(failures)}')
    report = dict(codec='VP8', target_video_bps=TARGET,
                  movies=sorted(results, key=lambda row: row['destination']),
                  total_bytes=sum(row['bytes'] for row in results),
                  vp8_alpha15_bytes=sum(row['bytes'] for row in selection))
    with (RUN / 'verification.json').open('x', encoding='utf-8') as file:
        json.dump(report, file, indent=2)
        file.write('\n')
    print(f'{len(results)} movies, {report["total_bytes"]} bytes verified', flush=True)


if __name__ == '__main__':
    main()
