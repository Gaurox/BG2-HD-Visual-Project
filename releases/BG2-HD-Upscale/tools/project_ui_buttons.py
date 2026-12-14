"""Prepare the validated UI button delta on a next-release parent ZIP."""

import argparse
import hashlib
import json
import re
import zlib
from pathlib import Path
from zipfile import ZipFile

from build_volume_candidate import BUILD, CHECKS, DLL, MOD, RELEASE, ROOT, TP2, checksums, installed_sizes, json_bytes

CANDIDATE = RELEASE / 'manifests/ui-buttons-20261214-release-candidate.json'
CONTENT = MOD + 'content.json'
RUNTIME = MOD + 'runtime-compatibility.json'
OPTIMIZATION = MOD + 'optimization-release.json'
REGISTRY = 'iee-assets/ui-review-atlases.txt'
CLOCK_PATCH = 'bg2hd/tools/PauseClock-Component.tpa'
GROUPS = {120: ('ui-gameplay-x4', 'ui-gameplay'), 125: ('ui-installed-atlases-x4', 'ui-installed-atlases-x4')}


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def verified(row, *, tool=False):
    data = (ROOT / row['source']).read_bytes()
    if tool:
        data = data.replace(b'\r\n', b'\n')
        if row['newline'] == 'crlf':
            data = data.replace(b'\n', b'\r\n')
    if len(data) != row['bytes'] or sha(data) != row['sha256']:
        raise ValueError(f"Candidate source differs: {row['source']}")
    return data


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ui_section(tp2, cid):
    sections = re.split(r'(?m)(?=^BEGIN )', tp2)
    indexes = [i for i, part in enumerate(sections) if re.search(rf'(?m)^  DESIGNATED {cid}\s*$', part)]
    require(len(indexes) == 1, f'Expected one TP2 component {cid}')
    return sections, indexes[0]


def add_copies(tp2, cid, new_rows):
    sections, idx = ui_section(tp2, cid)
    part = sections[idx]
    insert = part.rfind('\n  COPY_LARGE ')
    require(insert >= 0, f'No payload copy rules in component {cid}')
    insert = part.index('\n', insert + 1)
    actions = [f'  COPY_LARGE ~{row["archive_path"]}~ ~{row["destination"]}~' for row in new_rows]
    if cid == 120:
        actions.append(f'  INCLUDE ~{CLOCK_PATCH}~')
    sections[idx] = part[:insert] + '\n' + '\n'.join(actions) + part[insert:]
    return ''.join(sections)


def project(parent, build):
    """Return changed ZIP members and removed names for the existing repacker."""
    plan = json.loads(CANDIDATE.read_bytes())
    content = json.loads(parent.read(CONTENT))
    runtime = json.loads(parent.read(RUNTIME))
    optimization = json.loads(parent.read(OPTIMIZATION))
    tp2 = parent.read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    require(CLOCK_PATCH not in tp2, 'Clock buttons have already been projected')
    require(b'ui-review-atlases.txt' in parent.read(DLL), 'Parent renderer does not support dedicated UI pages')
    pattern = r'(?im)^\s*COPY(?:_LARGE)?\s+~([^~]+)~\s+~([^~]+)~'
    copies = [(dest.lower(), src) for src, dest in re.findall(pattern, tp2)]
    by_destination = {}
    for row in content['entries']:
        by_destination.setdefault(row['destination'].lower(), []).append(row)
    metadata = {}
    new_by_component = {cid: [] for cid in GROUPS}
    refresh = {item['component_id']: item for item in runtime['renderer']['startup_loading']['refresh_components']}
    for row in plan['files']:
        destination = row['destination']
        data = verified(row)
        cid = row['component_id']
        label, group = GROUPS[cid]
        baseline = plan['replacements'].get(destination)
        previous = by_destination.get(destination.lower(), [])
        previous_rules = [member for dest, member in copies if dest == destination.lower()]
        if baseline:
            require(len(previous) == len(previous_rules) == 1 and previous[0]['component_id'] == cid,
                    f'Wrong owner or copy rule for {destination}')
            member = previous_rules[0]
            old = parent.read(member)
            require(sha(old) == baseline and previous[0]['sha256'].upper() == baseline,
                    f'Parent UI asset differs: {destination}')
            if destination == REGISTRY:
                require(data.startswith(old), 'New registry does not preserve the parent entries')
            entry = previous[0]
        else:
            member = f'bg2hd/payload/{group}/{Path(destination).name}'
            require(not previous and not previous_rules and member not in parent.NameToInfo,
                    f'Collision in UI projection: {destination}')
            entry = {}
            content['entries'].append(entry)
            new_by_component[cid].append(dict(row, archive_path=member))
        require(member not in metadata, f'Duplicate archive member {member}')
        metadata[member] = data
        entry.update(component_id=cid, component_label=label, payload_group=group, kind='ui', area='UI',
                     source=row['source'], source_run='releases/BG2-HD-Upscale/release-inputs/ui/buttons-20261214-v1',
                     destination=destination, bytes=len(data), sha256=row['sha256'], qa_status='validated',
                     scale=4, model=row['model'], install_order=cid)
        if cid not in refresh:
            refresh[cid] = {'component_id': cid, 'files': {}}
            runtime['renderer']['startup_loading']['refresh_components'].append(refresh[cid])
        refresh[cid]['files'][destination] = row['sha256']

    for cid, rows in new_by_component.items():
        tp2 = add_copies(tp2, cid, rows)
    for tool in plan['tools']:
        member = tool['archive_path']
        require(member not in metadata and member not in parent.NameToInfo, f'Duplicate tool {member}')
        metadata[member] = verified(tool, tool=True)
    # UI.MENU is patched in place by WeiDU, so it remains outside content hashes.
    dest_count, kinds = installed_sizes(content['entries'])
    sizes = dict(destinations=dest_count, by_kind=kinds, content_bytes=sum(kinds.values()))
    build['installed_payload'].update(sizes)
    optimization['installed'].update(sizes)
    build['content_entries'] = len(content['entries'])
    build['archive_payload_files'] += sum(member.startswith('bg2hd/payload/') and member not in parent.NameToInfo
                                         for member in metadata)
    build['additional_ui_atlases'] += len(new_by_component[125])
    build['validated_in_game'] = False
    metadata.update({CONTENT: json_bytes(content), RUNTIME: json_bytes(runtime), TP2: tp2.encode('utf-8'),
                     OPTIMIZATION: json_bytes(optimization)})
    build['content_manifest_sha256'] = sha(metadata[CONTENT])
    return metadata, set()


def size_report(parent, changes, plan):
    def compressed(data):
        codec = zlib.compressobj(6, zlib.DEFLATED, -15)
        return len(codec.compress(data) + codec.flush())

    stored = {name: parent.getinfo(name).compress_size for name in changes if name in parent.NameToInfo}
    overhead = sum(76 + 2 * len(name.encode('utf-8')) + 12 for name in changes if name not in parent.NameToInfo)
    members = [name for name in changes if name.startswith('bg2hd/payload/')]
    new_bytes = sum(len(changes[name]) for name in members)
    replaced_bytes = sum(parent.getinfo(name).file_size for name in members if name in parent.NameToInfo)
    return dict(
        payload_files=len(members), payload_bytes=new_bytes, replaced_payload_bytes=replaced_bytes,
        net_installed_payload_bytes=new_bytes - replaced_bytes,
        ui_menu_patch_growth_bytes=plan['weidu_verification']['stock_menu_growth_bytes'],
        zip_level=6, zip_estimated_net_bytes=sum(compressed(data) for data in changes.values()) - sum(stored.values()) + overhead,
        zip_additions_header_estimate_bytes=overhead,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent_zip', type=Path)
    parser.add_argument('--stage', type=Path)
    options = parser.parse_args()
    plan = json.loads(CANDIDATE.read_bytes())
    with ZipFile(options.parent_zip) as parent:
        build = json.loads(parent.read(BUILD))
        changes, removed = project(parent, build)
        assert not removed
        changes[BUILD] = json_bytes(build)
        expected = checksums(parent)
        expected.update({name: sha(data) for name, data in changes.items()})
        changes[CHECKS] = ''.join(f'{digest}  {name}\n' for name, digest in sorted(expected.items())).encode('ascii')
        report = size_report(parent, changes, plan)
        report.update(parent_zip=options.parent_zip.name, changed_members=len(changes))
    if options.stage:
        options.stage.mkdir(parents=True, exist_ok=False)
        for name, data in changes.items():
            path = options.stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (options.stage / 'ui-buttons-size.json').write_bytes(json_bytes(report))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
