import argparse
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path


REPO = next(parent for parent in Path(__file__).resolve().parents if (parent / '.git').exists())
RUN = REPO / 'maps/AR2806/runs/ar2806-vines-seedvr2-x4-20261201-v1'
PROBE = Path(__file__).with_name('probe-nv12.exe')
SPECS = {
    'VINE1': (3328, 3328, 124, (('VINE1', 124),)),
    'VINE3': (4992, 4992, 125, tuple((f'VINE3-{part}', 77) for part in ('LA', 'LB', 'RA', 'RB'))),
    'VINE4': (5248, 2304, 124, (('VINE4', 124),)),
}
PROFILE = ['-an', '-c:v', 'libx264', '-preset', 'slow', '-refs', '3', '-crf', '23',
           '-g', '24', '-sc_threshold', '0', '-bf', '0', '-threads', '6',
           '-pix_fmt', 'yuv420p', '-movflags', '+faststart']


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest().upper()


def probe(path, packets=False):
    options = ['-show_entries', 'stream=codec_name,pix_fmt,width,height,nb_frames,avg_frame_rate,'
               'has_b_frames,color_range,color_space,color_transfer,color_primaries,duration:'
               'packet=flags']
    if packets:
        options.append('-show_packets')
    return json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-of', 'json',
                                               '-show_streams', *options, str(path)]))


def master_size(asset, width, height):
    return (2816, 4992) if asset == 'VINE3' else (width, height)


def graph(edge_width=2176, overlap_width=640):
    selected = [round(index * 140 / 124) for index in range(125)]
    assert len(set(selected)) == 125 and selected[0] == 0 and selected[-1] == 140
    timeline = '+'.join(f'eq(n,{index})' for index in selected)
    tracks = ';'.join(f'[{i}:v]settb=1/24,setpts=N[{label}]'
                      for i, label in enumerate(('la', 'lb', 'ra', 'rb')))
    dissolve = 'xfade=transition=fade:duration=0.541666667:offset=2.666666667'
    return ';'.join((
        tracks,
        f'[la][lb]{dissolve},split=2[l_edge][l_seam]',
        f'[ra][rb]{dissolve},split=2[r_seam][r_edge]',
        f'[l_edge]crop={edge_width}:ih:0:0[lo]',
        f'[l_seam]crop={overlap_width}:ih:{edge_width}:0[lm]',
        f'[r_seam]crop={overlap_width}:ih:0:0[rm]',
        f'[r_edge]crop={edge_width}:ih:{overlap_width}:0[ro]',
        "[lm][rm]blend=all_expr='A+(B-A)*X/(W-1)'[mid]",
        f"[lo][mid][ro]hstack=inputs=3,select='{timeline}',setpts=N,format=yuv420p[out]",
    ))


def validate_output(video, width, height, count):
    info = probe(video, packets=True)
    stream, = info['streams']
    assert (stream['width'], stream['height'], int(stream['nb_frames'])) == (width, height, count)
    assert (stream['codec_name'], stream['pix_fmt']) == ('h264', 'yuv420p')
    assert stream['avg_frame_rate'] == '24/1' and stream['has_b_frames'] == 0
    assert abs(float(stream['duration']) - count / 24) < 0.000002
    actual_keys = [index for index, p in enumerate(info['packets']) if 'K' in p['flags']]
    assert len(info['packets']) == count and actual_keys == list(range(0, count, 24))
    with video.open('rb') as stream_file:
        header = stream_file.read(16 * 1024)
    assert 0 < header.index(b'moov') < header.index(b'mdat')
    codec_settings = re.search(rb'x264 - core [^\x00]+', header).group().decode('ascii')
    for pair in ('ref=3', 'bframes=0', 'keyint=24', 'scenecut=0', 'threads=6', 'rc=crf', 'crf=23.0'):
        assert pair in codec_settings.split(), codec_settings
    started = time.monotonic()
    result = subprocess.check_output([str(PROBE), str(video), str(width), str(height), str(count)],
                                     text=True, errors='replace').strip()
    print(f'{result} ({time.monotonic() - started:.2f} s)', flush=True)
    return {'size': [width, height], 'frames': count, 'fps': 24,
            'seconds': round(count / 24, 6), 'key_frames': actual_keys,
            'windows_decode': 'Media Foundation NV12 all frames and exact seeks',
            'bytes': video.stat().st_size, 'sha256': sha256(video)}


def prepare(asset, masters):
    width, height, count, clips = SPECS[asset]
    assert len(masters) == len(clips)
    master_records = []
    for path, (label, frames) in zip(masters, clips):
        stream, = probe(path)['streams']
        assert (stream['width'], stream['height'], int(stream['nb_frames'])) == (*master_size(asset, width, height), frames), stream
        assert stream['avg_frame_rate'] == '24/1' and stream['codec_name'] == 'prores', stream
        master_records.append({'label': label, 'filename': path.name, 'size': [stream['width'], stream['height']],
                               'frames': frames, 'sha256': sha256(path)})

    target = RUN / 'runtime' / asset / 'open.mp4'
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.is_file():
        partial = target.with_name('open.pending.mp4')
        command = ['ffmpeg', '-v', 'error', '-xerror', '-nostdin', '-n']
        for path in masters:
            command += ['-i', str(path)]
        if asset == 'VINE3':
            color = {key: value for key, value in stream.items() if key.startswith('color_')}
            command += ['-filter_complex_threads', '2', '-filter_complex', graph(), '-map', '[out]']
            options = {'color_range': '-color_range', 'color_space': '-colorspace',
                       'color_transfer': '-color_trc', 'color_primaries': '-color_primaries'}
            command += [item for key, value in color.items() if value != 'unknown'
                        for item in (options[key], value)]
        else:
            command += ['-map', '0:v:0']
        print(f'{asset}: encodage H.264', flush=True)
        subprocess.run([*command, *PROFILE, str(partial)], check=True)
        info = validate_output(partial, width, height, count)
        partial.rename(target)
    else:
        info = validate_output(target, width, height, count)

    info['path'] = target.relative_to(REPO).as_posix()
    info['masters'] = master_records
    (target.parent / 'video.json').write_text(json.dumps(info, indent=2) + '\n', encoding='utf-8')
    print(f'{asset}: {info["bytes"]:,} octets', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('asset', choices=SPECS)
    parser.add_argument('masters', nargs='+', type=Path)
    arguments = parser.parse_args()
    prepare(arguments.asset, arguments.masters)
