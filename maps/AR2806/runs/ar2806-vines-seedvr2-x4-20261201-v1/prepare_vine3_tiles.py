import json
import subprocess
from pathlib import Path

from prepare_runtime import REPO


HERE = Path(__file__).parent
SOURCE = REPO / 'maps/AR2806/animations/VINE3/sources/VINE3/VINE3.mp4'
TEMPLATE = REPO / 'maps/AR2806/recipes/vine2-seedvr2-video-x4.api.json'
FFMPEG = ['ffmpeg', '-v', 'error', '-xerror', '-nostdin', '-n']


def frame_digest(input_file, filters):
    command = [*FFMPEG, '-i', str(input_file), '-map', '0:v:0', '-an']
    if filters:
        command += ['-vf', filters]
    return subprocess.check_output([*command, '-pix_fmt', 'yuv420p', '-f', 'hash', '-hash', 'SHA256', '-'])


def prepare(part, x, start, end):
    name = f'AR2806-VINE3-X4-{part}-{start:03d}-{end:03d}.mp4'
    output = HERE / name
    filters = f'trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS,crop=704:1248:{x}:0'
    if not output.is_file():
        subprocess.run([*FFMPEG, '-i', str(SOURCE), '-map', '0:v:0', '-an', '-vf', filters,
                        '-c:v', 'libx264', '-qp', '0', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p',
                        '-bf', '0', '-g', '24', '-movflags', '+faststart', str(output)], check=True)
    if frame_digest(SOURCE, filters) != frame_digest(output, None):
        raise RuntimeError(f'Les pixels source divergent dans {output}')
    workflow = json.loads(TEMPLATE.read_bytes())
    workflow['10']['inputs'].update(resolution=2816, max_resolution=4992, batch_size=5, temporal_overlap=1)
    workflow['21']['inputs']['file'] = name
    workflow['23']['inputs']['filename_prefix'] = (
        f'BG2_video_upscale/ar2806-vines-seedvr2-x4-20261201-v1/VINE3-{part}-master'
    )
    (HERE / f'VINE3-{part}.api.json').write_text(json.dumps(workflow, indent=2) + '\n', encoding='utf-8')
    print(output.name, flush=True)


if __name__ == '__main__':
    for zone, x in (('L', 0), ('R', 544)):
        prepare(zone + 'A', x, 0, 77)
        prepare(zone + 'B', x, 64, 141)
