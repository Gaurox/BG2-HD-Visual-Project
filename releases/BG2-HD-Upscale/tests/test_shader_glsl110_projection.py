"""GLSL 1.10 shaders projected on the r6 ZIP: only their members move, every renderer pin and size follows."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

RELEASE = Path(__file__).resolve().parents[1]
ROOT = RELEASE.parents[1]
sys.path[:0] = [str(RELEASE / 'tools'), str(ROOT)]
import prepare_final_r7_area_x2 as r7
import project_shader_glsl110 as lot
from build_volume_candidate import BUILD, sha_bytes
from pipeline.tests.test_shader_glsl110 import faults
from prepare_beta2_r6 import OPTIMIZATION


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    receipt, source = r7.parent_inputs()
    with ZipFile(source) as parent:
        alone = {}
        candidate = lot.project(parent, alone)
        shaders = {f'bg2hd/renderer/{path}' for path in candidate['shaders']}
        check(set(alone) == shaders | {lot.BUNDLE, BUILD, OPTIMIZATION}, 'unexpected members')
        check(all(faults(parent.read(member).decode()) == ['array parameter'] for member in shaders), 'r6 defect not seen')

        _, expected, metadata, files = r7.projection(parent, receipt['archive']['sha256'])
        read = lambda member: metadata[member] if member in metadata else parent.read(member)
        rows = json.loads(read(lot.BUNDLE))['files']
        for row in rows:
            data = read('bg2hd/renderer/' + row['path'])
            check((len(data), sha_bytes(data)) == (row['bytes'], row['sha256']), f"bundle pin: {row['path']}")
        total = sum(row['bytes'] for row in rows)
        check(json.loads(read(BUILD))['installed_payload']['renderer_manifest_bytes'] == total
              == json.loads(read(OPTIMIZATION))['installed']['renderer_manifest_bytes'], 'renderer size')
        for member in sorted(set(expected) - set(files)):
            if member.startswith('bg2hd/') and member.lower().endswith('.glsl'):
                check(not faults(read(member).decode()), f'GLSL 1.20 left: {member}')
    print('GLSL 1.10 shader projection PASSED')


if __name__ == '__main__':
    main()
