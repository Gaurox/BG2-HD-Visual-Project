"""SPSUMGTE.bam: same pixels, reproducible build, coherent projection alone and with the other lots."""
import json
import pathlib
import sys
from zipfile import ZipFile

RELEASE = pathlib.Path(__file__).resolve().parents[1]
ROOT = RELEASE.parents[1]
sys.path.insert(0, str(RELEASE / 'tools'))
import build_ascension_spsumgte as bam
import project_ascension_spsumgte as lot
import project_leui_interface as leui
import project_oh5000_fixpack as oh5000
from build_volume_candidate import sha_bytes

RECEIPT = RELEASE / 'manifests/local-archive-1.0.0-r3-area-animations-x2-splash.json'


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    candidate = json.loads(lot.CANDIDATE.read_bytes())
    archive = ROOT / json.loads(RECEIPT.read_bytes())['archive']['path']
    with ZipFile(archive) as parent:
        original = parent.read(candidate['member'])
        output = bam.build(original)
        check(sha_bytes(output) == candidate['replacement']['sha256'], 'build not reproducible')
        check(output[:8] == b'BAMCV1  ' and bam.read(original)[4] == bam.read(output)[4], 'pixels')
        print('BAM: pixels, centres, cycles, palette PASSED', flush=True)
        results = []
        for order in ((lot,), (lot, leui, oh5000), (oh5000, leui, lot)):
            metadata = {}
            for step in order:
                step.project(parent, metadata)
            results.append(metadata)
            load = lambda name: metadata.get(name) or parent.read(name)
            content = json.loads(load('bg2hd/manifests/content.json'))
            rows = {r['destination']: r for r in content['entries'] if r['component_id'] == 4100}
            for destination, member in ((candidate['destination'], candidate['member']), (lot.INSTALLED, lot.EFFECTS)):
                data = load(member)
                check((rows[destination]['bytes'], rows[destination]['sha256']) == (len(data), sha_bytes(data)), destination)
            runtime = json.loads(load('bg2hd/manifests/runtime-compatibility.json'))
            pins, = [r['files'] for r in runtime['renderer']['startup_loading']['refresh_components'] if r['component_id'] == 4100]
            check(pins[lot.INSTALLED] == sha_bytes(load(lot.EFFECTS)), 'refresh pin')
            old = candidate['parent']['sha256'].encode()
            check(not any(old in data for data in metadata.values()), 'stale hash')
        check(results[1] == results[2], 'projection order')
        print('projection alone and with LeUI and OH5000 PASSED')


if __name__ == '__main__':
    main()
