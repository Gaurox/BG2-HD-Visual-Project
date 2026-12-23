"""Project the automatic EEex installation (official installer, repair, precise diagnosis) onto a parent archive.

Changed: Install-BG2HD.ps1, its translations, the GUI that pins both, and the `partial` policy of the EEex contract.
"""
import json

import prepare_final_r2_area_x2 as r2
from build_volume_candidate import BUILD, MOD, ROOT, RELEASE, json_bytes, require, sha_bytes

CANDIDATE = RELEASE / 'manifests/eeex-auto-install-20261223-v1.json'
CONTRACT = MOD + 'dependency-bootstrap.json'
INTERFACE = MOD + 'interface-installation-release-candidate.json'


def project(parent, metadata):
    """Another lot may already have projected a manifest; none may change the installer scripts."""
    def current(member):
        return metadata[member] if member in metadata else parent.read(member)

    candidate = json.loads(CANDIDATE.read_bytes())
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

    metadata[CONTRACT] = r2.replace(current(CONTRACT), candidate['partial_policy']['old'], candidate['partial_policy']['new'])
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
