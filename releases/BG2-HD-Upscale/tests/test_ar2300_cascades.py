"""AR2300 cascades: pins, installer route and refresh pins projected on the latest ZIP, no other payload touched."""
import json
from pathlib import Path
import struct
import sys
from zipfile import ZipFile
import zlib

RELEASE = Path(__file__).resolve().parents[1]
ROOT = RELEASE.parents[1]
sys.path.insert(0, str(RELEASE / 'tools'))
import project_ar2300_cascades as lot
from build_volume_candidate import sha_bytes

RECEIPT = RELEASE / 'manifests/local-archive-1.0.0-r6-area-animations-x2-splash.json'


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    candidate = json.loads(lot.CANDIDATE.read_bytes())
    data = {d: (ROOT / f['path']).read_bytes() for d, f in candidate['files'].items()}
    grouped = data['iee-assets/area-animation-pack/AR2300.grouped']
    registry = data['iee-assets/areas/AR2300/AreaAnimations-X4.registry']
    magic, size, crc, count = struct.unpack_from('<8sQII', grouped)
    check((magic, size, crc, count) == (b'AAX4GRP1', len(grouped), zlib.crc32(registry), candidate['runtime']['frames'])
          and size <= candidate['runtime']['grouped_limit_bytes'], 'grouped header')
    with ZipFile(ROOT / json.loads(RECEIPT.read_bytes())['archive']['path']) as parent:
        metadata, names = {}, set(parent.namelist())
        files = lot.project(parent, metadata)
        load = lambda name: metadata.get(name) or parent.read(name)
        content = json.loads(load('bg2hd/manifests/content.json'))
        rows = {r['destination']: r for r in content['entries'] if r['component_id'] == 3039}
        runtime = json.loads(load('bg2hd/manifests/runtime-compatibility.json'))
        pins, = [r['files'] for r in runtime['renderer']['startup_loading']['refresh_components'] if r['component_id'] == 3039]
        tp2 = load('bg2hd/bg2hd.tp2').decode()
        for destination, raw in data.items():
            member = 'bg2hd/payload/animation-ar2300/' + destination.rsplit('/', 1)[1]
            check(files[member][1] == sha_bytes(raw) == rows[destination]['sha256'] == pins[destination], destination)
            check(tp2.count(f'COPY_LARGE ~{member}~ ~{destination}~') == 1, f'TP2 route: {destination}')
        check(len(files) == len(data), 'unexpected payload')
        added = sorted(set(files) - names)
        check([n.rsplit('/', 1)[1] for n in added] == ['FALL1A.BAM', 'FALL1B.BAM', 'FALLA1.BAM', 'FALLA2.BAM'], added)
        old = parent.read('bg2hd/bg2hd.tp2').decode().replace('\r\n', '\n').splitlines()
        check(len(tp2.splitlines()) - len(old) == 4, 'TP2 changed elsewhere')
        print('changed metadata:', *sorted(metadata))
    print('AR2300 cascades projection PASSED')


if __name__ == '__main__':
    main()
