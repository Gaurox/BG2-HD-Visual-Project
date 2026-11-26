"""Encode the 37 alpha.15 movies from their selected masters in VP9 CRF 38."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[3]
TOOLS = ROOT / 'releases/BG2-HD-Upscale/tools'
sys.path.insert(0, str(TOOLS))
from encode_release_movies import probe, sha, stream_hash

SELECTION = TOOLS.parent / 'manifests/movie-release-candidate.json'
RUN = ROOT / 'video/.work/vp9-crf38-20261123-v1'


def encode(row, output, threads):
    dest = Path(row['destination'])
    target = output / 'assets' / dest
    target.parent.mkdir(parents=True, exist_ok=True)
    tag = row['asset_key'].replace(':', '-')
    receipt = output / (tag + '.json')
    if receipt.is_file() and target.is_file():
        result = json.loads(receipt.read_bytes())
        if sha(target) != result['sha256']:
            raise ValueError(f'Encoded movie changed: {target}')
        return result
    stage = target.with_suffix('.partial.wbm')
    if stage.exists() or target.exists():
        raise FileExistsError(f'Incomplete output for {tag}: {stage}')
    video = ROOT / row['video_master']
    audio = ROOT / row['audio_source']
    has_audio = row['audio_present']
    maps = ['-i', str(audio), '-map', '0:v:0', '-map', '1:a:0', '-c:a', 'copy'] if has_audio else ['-map', '0:v:0', '-an']
    command = ['ffmpeg', '-hide_banner', '-v', 'error', '-nostdin', '-n', '-copyts', '-threads', '2',
               '-i', str(video), *maps, '-c:v', 'libvpx-vp9', '-b:v', '0', '-crf', '38',
               '-cpu-used', '4', '-row-mt', '1', '-threads:v', str(threads), '-pix_fmt', 'yuv420p',
               '-fps_mode', 'passthrough', '-enc_time_base', '1:1000', '-avoid_negative_ts', 'disabled',
               '-f', 'webm', str(stage)]
    try:
        with (output / (tag + '.log')).open('wb') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
        before, after = probe(video), probe(stage, full=True)
        old_v = next(s for s in before['streams'] if s['codec_type'] == 'video')
        new_v = next(s for s in after['streams'] if s['codec_type'] == 'video')
        if ((new_v['codec_name'], new_v['width'], new_v['height'], int(new_v['nb_read_frames']))
            != ('vp9', old_v['width'], old_v['height'], row['frames'])
            or abs(float(old_v['start_time']) - float(new_v['start_time'])) > .002):
            raise ValueError(f'Video resolution, timing or frame count differs: {tag}')
        duration = float(after['format']['duration'])
        if abs(duration - row['duration_s']) > .25:
            raise ValueError(f'Duration differs: {tag}')
        audio_streams = [s for s in after['streams'] if s['codec_type'] == 'audio']
        if len(audio_streams) != int(has_audio):
            raise ValueError(f'Audio stream count differs: {tag}')
        audio_hash = None
        if has_audio:
            audio_hash = stream_hash(stage)
            audio_src = next(s for s in probe(audio)['streams'] if s['codec_type'] == 'audio')
            if (audio_streams[0]['codec_name'] != 'vorbis' or audio_hash != row['audio_unchanged']
                or abs(float(audio_src['start_time']) - float(audio_streams[0]['start_time'])) > .002):
                raise ValueError(f'Original audio bytes or timing differs: {tag}')
        result = dict(asset_key=row['asset_key'], destination=row['destination'],
                      source=target.relative_to(ROOT).as_posix(), sha256=sha(stage), bytes=stage.stat().st_size,
                      frames=int(new_v['nb_read_frames']), duration_s=duration, audio_sha256=audio_hash)
        stage.rename(target)
        with receipt.open('x', encoding='utf-8') as file:
            json.dump(result, file, indent=2)
        return result
    finally:
        stage.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=RUN)
    parser.add_argument('--jobs', type=int, default=5)
    parser.add_argument('--threads', type=int, default=4)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    movies = json.loads(SELECTION.read_bytes())['movies']
    if len(movies) != 37 or len({r['destination'].casefold() for r in movies}) != 37:
        raise ValueError('Unexpected alpha.15 movie selection')
    started = perf_counter()
    results = []
    failures = []
    for row in movies:
        (output / 'assets' / row['destination']).parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        order = sorted(movies, key=lambda row: row['frames'], reverse=True)
        jobs = {pool.submit(encode, row, output, args.threads): row['asset_key'] for row in order}
        for future in as_completed(jobs):
            try:
                row = future.result()
            except Exception as error:
                failures.append(jobs[future])
                print(f'{jobs[future]}: {error}', file=sys.stderr, flush=True)
                continue
            results.append(row)
            print(f"{len(results)}/37 {row['asset_key']} | {row['bytes']/1e6:.2f} MB | {perf_counter()-started:.0f} s",
                  flush=True)
    if failures:
        raise RuntimeError(f'{len(failures)} encodages à reprendre : {", ".join(failures)}')
    report = dict(codec='VP9', crf=38, movies=sorted(results, key=lambda row: row['destination']),
                  total_bytes=sum(row['bytes'] for row in results),
                  vp8_alpha15_bytes=sum(row['bytes'] for row in movies))
    with (output / 'verification.json').open('x', encoding='utf-8') as file:
        json.dump(report, file, indent=2)
        file.write('\n')
    print(f"{len(results)} movies, {report['total_bytes']} bytes verified", flush=True)


if __name__ == '__main__':
    main()
