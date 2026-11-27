"""Project accepted map-opening data onto the verified local startup archive."""

import argparse
import csv
import json
from pathlib import Path
import re
import struct
import sys
import zipfile

from build_volume_candidate import MOD, RELEASE, ROOT, TP2, json_bytes, require, sha_bytes
from repack_local_candidate import repack

sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from build_map_opening import (
    AREA_VARIANT, CELL, LUA, MARKER, PVRZ, SCRIPT, TILE, TIS, WED, KeyIndex, page_name,
)


VERSION = '0.1.0-alpha.18'
PARENT = '0.1.0-alpha.17'
MANIFEST = 'map-opening-release-candidate.json'
PLAN = 'map-opening-install.json'
INVENTORY = 'map-opening-release-variants.csv'
COMPONENT_FILE = RELEASE / 'tools/MapOpening-Component.tpa'
COMPONENT = dict(id=6000, label='map-opening', name='Faster local map opening',
                 status='validated', depends_on=[0], payload_groups=['map-opening'])
TOOLS = ('bg2hd-map-opening.ps1', 'BG2HDMapOpening.cs', 'map_opening.lua')


def install_content(base):
    entries = json.loads(base.read(f'{MOD}content.json'))['entries']
    return {entry['destination'].upper(): entry
            for entry in sorted(entries, key=lambda entry: entry['install_order'])}


def payload_member(entry):
    return f"bg2hd/payload/{entry['payload_group']}/{Path(entry['source']).name}"


def make_plan(base, vanilla, reference, candidate, variants):
    def reference_bytes(name, digest):
        data = (reference / name).read_bytes()
        require(sha_bytes(data) == digest, f'Accepted map output differs: {name}')
        return data

    evidence = next(row for row in candidate['portable_qa']['local_evidence']
                    if row['path'].endswith('/bundle/map-opening.json'))
    require(sha_bytes((reference / 'map-opening.json').read_bytes().replace(b'\r\n', b'\n'))
            == evidence['sha256_lf'], 'Accepted map receipt differs')
    pins = candidate['release_inputs']['generated_runtime_reference']
    callback = reference_bytes(SCRIPT, pins[SCRIPT.as_posix()])
    index_name = candidate['runtime']['detached_terrain_index']
    detached = reference_bytes(index_name, pins[index_name]).decode('ascii').splitlines()[1:]
    approved_native = reference_bytes('chitin.key', pins['chitin.key'])
    source = KeyIndex(vanilla)
    lua_prefix, suffix = callback.split(b'\n\n' + MARKER + b'\ndo\nlocal terrain = {\n')
    lua, end = suffix.split(b'\n}\n', 1)
    require(lua_prefix and end == LUA.read_bytes() + b'\nend\n', 'Accepted Lua body differs')
    lua_rows = dict((line.split('=', 1)[0], line)
                    for line in lua.decode('ascii').split(',\n'))
    detached_rows = {line.split()[0]: line for line in detached}
    checks = install_content(base)
    runtime = json.loads(base.read(f'{MOD}runtime-compatibility.json'))
    startup = json.loads(base.read(f'{MOD}startup-release-candidate.json'))
    renderer = runtime['renderer']['map_water_runtime']
    dll = next(row for row in startup['renderer']['files'] if row['path'] == 'InfinityEngine-Enhancer.dll')
    require(renderer['build_contract'] == candidate['release_inputs']['renderer']['build_contract'],
            'Startup renderer does not inherit the accepted map water contract')
    require(sha_bytes(base.read('bg2hd/renderer/InfinityEngine-Enhancer.dll')) == renderer['dll_sha256'] == dll['sha256'],
            'Startup renderer bytes differ')
    require(not any(name.lower().endswith('.grouped') for name in base.namelist()),
            'Development-only grouped decoration sidecars in parent archive')
    for shader in candidate['release_inputs']['water_shaders']:
        member = 'bg2hd/renderer/override/' + Path(shader['path']).name
        require(sha_bytes(base.read(member)) == shader['sha256'], f'Water shader differs: {member}')
    require(sha_bytes((vanilla / 'Baldur.exe').read_bytes()) == candidate['target']['BaldurReal.exe_sha256'].upper(),
            'Unexpected vanilla game build')

    plan = []
    aliases = {}
    for row in variants:
        wed, hd, alias = (row[key] for key in ('wed', 'hd_tis', 'alias_tis'))
        require(all(AREA_VARIANT.fullmatch(name) for name in (wed, hd))
                and re.fullmatch(r'(ZV|XV)\d{4}N?', alias), f'Invalid names: {wed}')
        require(checks[f'OVERRIDE/{hd}.TIS']['sha256'] == row['hd_tis_sha256'],
                f'Packaged HD tileset differs: {hd}')
        wed_entry = checks.get(f'OVERRIDE/{wed}.WED')
        original_wed = base.read(payload_member(wed_entry)) if wed_entry else source.resolve(source.by_key[wed, WED])
        require(sha_bytes(original_wed) == row['source_wed_sha256'], f'Packaged WED differs: {wed}')
        repairs = []
        if row['slot']:
            patched = reference_bytes(f'override/{wed}.WED', row['generated_wed_sha256'])
            headers, = struct.unpack_from('<I', original_wed, 16)
            tilemap, = struct.unpack_from('<I', original_wed, headers + 16)
            width, height = struct.unpack_from('<HH', original_wed, headers)
            for cell in range(width * height):
                offset = tilemap + cell * CELL.size + 4
                if original_wed[offset:offset + 2] != patched[offset:offset + 2]:
                    require(patched[offset:offset + 2] == b'\xff\xff', f'Unexpected repair: {wed}')
                    repairs.append(offset)
        require(len(repairs) == int(row['secondary_refs_cleared']), f'Wrong repair count: {wed}')
        stock, count, stride = source.resolve_tileset(source.by_key[hd, TIS])
        stock_tis = b'TIS V1  ' + struct.pack('<4I', count, stride, 24, 64) + stock
        require(sha_bytes(stock_tis) == row['alias_tis_sha256'], f'Stock tileset differs: {hd}')
        pages = []
        for page in sorted({page for page, _, _ in TILE.iter_unpack(stock) if page >= 0}):
            name, new = page_name(hd, page), page_name(alias, page)
            resource = source.by_key[name, PVRZ]
            require(new not in aliases, f'Duplicate alias: {new}')
            aliases[new] = resource.locator
            pages.append(dict(name=name, alias=new, hash=sha_bytes(source.resolve(resource))))
        lua_row = lua_rows[wed]
        groups = lua_row.split('groups=', 1)[1].split(',grid=', 1)[0]
        hd_pages = [page_name(hd, page) for page in sorted({int(x) for x in re.findall(r'\d+', groups)})]
        require(all(f'OVERRIDE/{page}.PVRZ' in checks for page in hd_pages), f'Missing packaged PVRZ: {wed}')
        plan.append(dict(wed=wed, hd=hd, alias=alias, wedHash=row['source_wed_sha256'],
                         hdHash=row['hd_tis_sha256'], stockHash=row['alias_tis_sha256'],
                         patchedHash=row['generated_wed_sha256'], slot=int(row['slot'] or '-1'),
                         repairOffsets=repairs, index=detached_rows.get(wed), lua=lua_row,
                         hdPages=hd_pages, stockPages=pages))

    _, count, _, offset = struct.unpack_from('<4I', approved_native, 8)
    accepted_aliases = {raw.rstrip(b'\0').decode('ascii', errors='replace'): locator
                        for raw, kind, locator in struct.iter_unpack('<8sHI', approved_native[offset:offset + count * 14])
                        if kind == PVRZ and raw.rstrip(b'\0').decode('ascii', errors='replace') in aliases}
    require(aliases == accepted_aliases and len(aliases) == candidate['portable_qa']['bif_aliases'],
            'Stock atlas aliases differ from accepted reference')
    require(len(plan) == candidate['accepted_variant_inventory']['count'] == len(lua_rows)
            and len(detached_rows) == candidate['portable_qa']['detached_route2_variants'],
            'Accepted map variant counts differ')
    require(all((row['index'] is None) == (row['slot'] >= 0) for row in plan),
            'Detached terrain index and WED overlays overlap')
    return dict(version=1, rendererHash=renderer['dll_sha256'], variants=plan)


def project(base, build, candidate, inventory, plan, parent_sha):
    release = json.loads(base.read(f'{MOD}release.json'))
    components = json.loads(base.read(f'{MOD}components.json'))
    require(release['version'] == build['version'] == PARENT, 'Wrong map-opening parent')
    require(build['renderer_dll_sha256'] == plan['rendererHash'], 'Map opening requires the pinned startup renderer')
    require(release['release_status'] == 'blocked', 'Expected a local candidate')
    require(all(row['id'] < COMPONENT['id'] for row in components['components']),
            'Map opening component must follow all map components')
    components['components'].append(COMPONENT)
    release['version'] = VERSION
    release['manifest_files'] += [f'manifests/{name}' for name in (MANIFEST, INVENTORY, PLAN)]
    release['content_scope']['map_opening'] = (
        '400 eligible HD WED variants with local map zoom, including 61 rain variants. WeiDU component 6000 '
        'uses the selected HD maps and creates aliases from the installed Steam game and official EEex. '
        'The BG2 HD launcher refreshes this component after map selection changes. With direct WeiDU use, '
        'remove and then install component 6000 again if more HD maps are added later.'
    )
    release['blocking_conditions'].append('map-opening-packaged-ingame-validation-pending')
    tp2, count = re.subn(rb'(?m)^VERSION ~' + re.escape(PARENT.encode()) + rb'~$',
                         f'VERSION ~{VERSION}~'.encode(), base.read(TP2))
    require(count == 1, 'Unexpected parent TP2 version')
    tp2 = tp2.rstrip() + b'\n\n' + COMPONENT_FILE.read_bytes().replace(b'\r\n', b'\n')
    change = base.read('CHANGELOG.md').decode('utf-8-sig').split('\n', 1)
    changelog = (change[0].rstrip() + f'\n\n## {VERSION} — candidat local\n\n'
                 '- Accélère l’ouverture de la carte locale avec zoom sur 400 variantes HD, dont 61 sous la pluie.\n'
                 '- Conserve les optimisations de démarrage et le splash Athkatla de l’alpha.17.\n\n'
                 + change[1].lstrip())
    candidate = dict(candidate, integration_status='packaged-local')
    candidate.pop('pending_integration', None)
    candidate['package'] = dict(version=VERSION, component=COMPONENT['id'], parent_version=PARENT,
                                renderer_sha256=plan['rendererHash'], install_plan=f'manifests/{PLAN}',
                                install_plan_sha256=sha_bytes(json_bytes(plan)),
                                generated_during_install=['chitin.key', 'IEE-map-terrain.index',
                                                          SCRIPT.as_posix(), 'override/*.WED', 'override/*.TIS'])
    build.update(version=VERSION, source_archive_sha256=parent_sha, validated_in_game=False,
                 map_opening=dict(component=COMPONENT['id'], variants=len(plan['variants']),
                                  rain_variants=candidate['portable_qa']['rain_pass']))
    metadata = {f'bg2hd/tools/{name}': (RELEASE / 'bg2hd/tools' / name).read_bytes()
                for name in TOOLS[:2]}
    metadata[f'bg2hd/tools/{TOOLS[-1]}'] = LUA.read_bytes()
    metadata['bg2hd/tools/Install-BG2HD.ps1'] = (RELEASE / 'bg2hd/tools/Install-BG2HD.ps1').read_bytes()
    metadata.update({
        f'{MOD}release.json': json_bytes(release),
        f'{MOD}components.json': json_bytes(components),
        f'{MOD}{MANIFEST}': json_bytes(candidate),
        f'{MOD}{INVENTORY}': inventory,
        f'{MOD}{PLAN}': json_bytes(plan),
        TP2: tp2,
        'CHANGELOG.md': changelog.encode(),
        'BUILD-STATUS.txt': f'BG2 HD Visual Project {VERSION}\nLOCAL CANDIDATE. Game lifecycle pending.\n'.encode(),
    })
    return metadata, set()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--vanilla', type=Path, help='Recreate the install plan from the supported stock game')
    parser.add_argument('--reference', type=Path, help='Accepted QA bundle used to recreate the plan')
    parser.add_argument('--stage', type=Path)
    parser.add_argument('--plan', action='store_true')
    args = parser.parse_args()
    if (args.vanilla is None) != (args.reference is None):
        parser.error('--vanilla and --reference must be supplied together')
    manifests = RELEASE / 'manifests'
    candidate = json.loads((manifests / MANIFEST).read_text(encoding='utf-8-sig'))
    inventory = (manifests / INVENTORY).read_bytes().replace(b'\r\n', b'\n')
    require(sha_bytes(inventory) == candidate['accepted_variant_inventory']['sha256_lf'],
            'Accepted variant inventory differs')
    if args.vanilla is None:
        sealed_plan = (manifests / PLAN).read_bytes().replace(b'\r\n', b'\n')
        require(sha_bytes(sealed_plan) == candidate['package']['install_plan_sha256'],
                'Sealed map-opening install plan differs')
        plan = json.loads(sealed_plan)
    else:
        variants = list(csv.DictReader(inventory.decode('utf-8-sig').splitlines()))
        with zipfile.ZipFile(args.source) as base:
            plan = make_plan(base, args.vanilla, args.reference, candidate, variants)
    parent_sha = args.source.with_suffix('.zip.sha256').read_text(encoding='ascii').split()[0].upper()

    def projection(base, build):
        metadata, removed = project(base, build, candidate, inventory, plan, parent_sha)
        if args.stage:
            for name, data in metadata.items():
                target = args.stage / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        return metadata, removed

    def retain_renderer(_base, _build, _metadata):
        # The verified parent already contains the accepted startup renderer.
        return None

    repack(args.source, args.output, eeex_fps_default=True, project=projection,
           renderer_update=retain_renderer, plan=args.plan)


if __name__ == '__main__':
    main()
