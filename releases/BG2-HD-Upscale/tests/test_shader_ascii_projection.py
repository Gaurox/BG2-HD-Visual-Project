"""ASCII shader pair projected on the r6 ZIP: every pin follows, code unchanged, a non-ASCII shader is refused."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

RELEASE = Path(__file__).resolve().parents[1]
ROOT = RELEASE.parents[1]
sys.path.insert(0, str(RELEASE / 'tools'))
import prepare_final_r7_area_x2 as r7
import project_shader_ascii as lot
from build_volume_candidate import BUILD, sha_bytes
from prepare_beta2_r6 import OPTIMIZATION, RUNTIME


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    receipt, source = r7.parent_inputs()
    with ZipFile(source) as parent:
        alone = {}
        candidate = lot.project(parent, alone)
        shaders = {f'bg2hd/renderer/{path}' for path in candidate['shaders']}
        check(set(alone) == shaders | {lot.BUNDLE, lot.RECONCILIATION, lot.OPENING, BUILD, OPTIMIZATION, RUNTIME},
              'unexpected members')

        _, expected, metadata, files = r7.projection(parent, receipt['archive']['sha256'])
        read = lambda member: metadata[member] if member in metadata else parent.read(member)
        load = lambda member: json.loads(read(member))
        rows = load(lot.BUNDLE)['files']
        for row in rows:
            data = read('bg2hd/renderer/' + row['path'])
            check((len(data), sha_bytes(data)) == (row['bytes'], row['sha256']), f"bundle pin: {row['path']}")
        total = sum(row['bytes'] for row in rows)
        check(load(BUILD)['installed_payload']['renderer_manifest_bytes'] == total
              == load(OPTIMIZATION)['installed']['renderer_manifest_bytes'], 'renderer size')
        evidence = load(RUNTIME)['renderer']['map_water_runtime']['evidence']
        check((evidence['bytes'], evidence['sha256']) == (len(read(lot.RECONCILIATION)), sha_bytes(read(lot.RECONCILIATION))),
              'reconciliation pin')
        for path in candidate['shaders']:
            old = sha_bytes(parent.read('bg2hd/renderer/' + path)).encode()
            stale = [member for member in metadata if old in metadata[member].upper()]
            check(not stale, f'old pin left: {stale}')

        lot.require_ascii(read, set(expected) - set(files))
        try:
            lot.require_ascii(parent.read, parent.namelist())
        except Exception as error:
            check(all(path.rsplit('/', 1)[1] in str(error) for path in candidate['shaders']), error)
        else:
            raise AssertionError('the r6 pair must be refused')
    print('ASCII shader projection PASSED')


if __name__ == '__main__':
    main()
