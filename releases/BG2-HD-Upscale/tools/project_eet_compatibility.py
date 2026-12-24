"""Project the compatibility with EET (Enhanced Edition Trilogy) onto a parent archive.

Every component accepts EET. On EET only: 16 images and the film shader of EET are kept, and the two
day/night films go under the names EET plays. The renderer script changes, so the GUI that pins it is rebuilt.
"""
import json
import re

import prepare_final_r2_area_x2 as r2
from build_volume_candidate import BUILD, MOD, ROOT, RELEASE, json_bytes, require, sha_bytes

CANDIDATE = RELEASE / 'manifests/eet-compatibility-20261224-v1.json'
TP2 = 'bg2hd/bg2hd.tp2'
RUNTIME = MOD + 'runtime-compatibility.json'
INTERFACE = MOD + 'interface-installation-release-candidate.json'


def project_tp2(text, candidate):
    before, after = 'REQUIRE_PREDICATE GAME_IS ~bg2ee~ @11\n', 'REQUIRE_PREDICATE GAME_IS ~bg2ee eet~ @11\n'
    require(text.count(before) == text.count('GAME_IS') == candidate['game_checks'], 'Unexpected game checks')
    text = text.replace(before, after)

    def copy_line(target):
        line, = re.findall(rf'(?m)^ *COPY_LARGE ~[^~]+~ ~{re.escape(target)}~\n', text)
        require(text.count(line) == 1, f'Unexpected copy: {target}')
        return line

    for target in candidate['kept_images']:
        line = copy_line(target)
        pad = line[:len(line) - len(line.lstrip())]
        text = text.replace(line, f'{pad}ACTION_IF NOT GAME_IS ~eet~ THEN BEGIN\n  {line}{pad}END\n')
    for target, renamed in candidate['renamed_movies'].items():
        line = copy_line(target)
        text = text.replace(line, '  ACTION_IF GAME_IS ~eet~ THEN BEGIN\n  ' + line.replace(f'~{target}~', f'~{renamed}~')
                            + f'  END ELSE BEGIN\n  {line}  END\n')
    return text


def project(parent, metadata):
    """Another lot may already have projected the TP2 or a manifest; none may change the installer scripts."""
    def current(member):
        return metadata[member] if member in metadata else parent.read(member)

    candidate = json.loads(CANDIDATE.read_bytes())
    metadata[TP2] = project_tp2(current(TP2).decode('utf-8'), candidate).encode('utf-8')

    # A pinned file absent on EET would make every later run reinstall its component, then fail.
    pinned = {name for row in json.loads(current(RUNTIME))['renderer']['startup_loading']['refresh_components']
              for name in row['files']}
    require(not pinned & {*candidate['kept_images'], *candidate['renamed_movies']}, 'A file kept from EET is pinned')

    base = ROOT / candidate['source']
    for member, digest in candidate['tools'].items():
        data = (base / 'package' / member).read_bytes()
        require(sha_bytes(data) == digest, f'Unexpected packaged tool: {member}')
        require(member not in metadata and sha_bytes(parent.read(member)) == candidate['parent_tools'][member],
                f'Unexpected parent tool: {member}')
        metadata[member] = data
    gui = (base / 'out/Install-BG2HD-GUI.exe').read_bytes()
    require(sha_bytes(gui) == candidate['gui'], 'Frozen GUI differs')
    lines = (base / 'scripts.sha256').read_text('ascii').split()
    require(len(lines) == 20, 'Unexpected GUI script list')
    for digest, name in zip(lines[::2], lines[1::2]):
        member = f'bg2hd/tools/{name}'
        require(sha_bytes(current(member)) == digest and digest.encode() in gui,
                f'GUI would refuse the packaged script: {member}')
    metadata[r2.GUI] = metadata[r2.UNINSTALL_GUI] = gui

    build = json.loads(current(BUILD))
    build.update(visual_installer=r2.row(gui), visual_uninstaller=r2.row(gui))
    metadata[BUILD] = json_bytes(build)
    interface, source = json.loads(current(INTERFACE)), candidate['source']
    interface['visual_installer'].update(builder=f'{source}/build.ps1', sources=[f'{source}/{name}' for name in
        ('Install-BG2HD-GUI.cs', 'BG2HDGuiBackend.cs', 'BG2HDLocalization.cs', 'AssemblyInfo.cs')], **r2.row(gui))
    interface['visual_uninstaller'].update(
        builder=f'{source}/build.ps1 (same binary, mode selected by file name)', **r2.row(gui))
    metadata[INTERFACE] = json_bytes(interface)
    return candidate
