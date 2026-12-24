"""Project the corrected removal of BG2 HD onto a parent archive: two installer scripts, and the GUI that pins them."""
import json

import prepare_final_r2_area_x2 as r2
from build_volume_candidate import BUILD, ROOT, RELEASE, json_bytes, require, sha_bytes
from project_eet_compatibility import INTERFACE

CANDIDATE = RELEASE / 'manifests/uninstall-later-mods-20261224-v1.json'


def project(parent, metadata, candidate=CANDIDATE):
    """Update metadata in place; no other lot may change the installer scripts or the GUI."""
    def current(member):
        return metadata[member] if member in metadata else parent.read(member)

    candidate = json.loads(candidate.read_bytes())
    source = candidate['source']
    base = ROOT / source
    for member, digest in candidate['tools'].items():
        data = (base / 'package' / member).read_bytes()
        require(sha_bytes(data) == digest, f'Unexpected packaged tool: {member}')
        require(member not in metadata and sha_bytes(parent.read(member)) == candidate['parent_tools'][member],
                f'Unexpected parent tool: {member}')
        metadata[member] = data
    require(not {r2.GUI, r2.UNINSTALL_GUI} & set(metadata), 'Another lot already changed the GUI')
    require(sha_bytes(parent.read(r2.GUI)) == candidate['parent_gui'], 'Unexpected parent GUI')
    gui = (base / 'out/Install-BG2HD-GUI.exe').read_bytes()
    require(sha_bytes(gui) == candidate['gui'], 'Frozen GUI differs')
    lines = (base / 'scripts.sha256').read_text('ascii').split()
    require(len(lines) == 20, 'Unexpected GUI script list')
    for digest, name in zip(lines[::2], lines[1::2]):
        require(sha_bytes(current(f'bg2hd/tools/{name}')) == digest and digest.encode() in gui,
                f'GUI would refuse the packaged script: {name}')
    metadata[r2.GUI] = metadata[r2.UNINSTALL_GUI] = gui

    build = json.loads(current(BUILD))
    build.update(visual_installer=r2.row(gui), visual_uninstaller=r2.row(gui))
    interface = json.loads(current(INTERFACE))
    interface['visual_installer'].update(builder=f'{source}/build.ps1', sources=[f'{source}/{name}' for name in
        ('Install-BG2HD-GUI.cs', 'BG2HDGuiBackend.cs', 'BG2HDLocalization.cs', 'AssemblyInfo.cs')], **r2.row(gui))
    interface['visual_uninstaller'].update(
        builder=f'{source}/build.ps1 (same binary, mode selected by file name)', **r2.row(gui))
    metadata.update({BUILD: json_bytes(build), INTERFACE: json_bytes(interface)})
    return candidate
