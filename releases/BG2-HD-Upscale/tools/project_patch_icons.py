"""Include the official icon in both Windows binaries and the desktop shortcut."""

import json
import struct

from build_volume_candidate import MOD, RELEASE, ROOT, json_bytes, require, sha_bytes


GUI = 'Install-BG2HD-GUI.exe'
LAUNCHER = 'bg2hd/startup/BG2HD-Splash.exe'
ICON = 'bg2hd/tools/BG2HD.ico'
STEAM = 'bg2hd/tools/bg2hd-steam.ps1'
RUNTIME = f'{MOD}runtime-compatibility.json'
OPTIMIZATION = f'{MOD}optimization-release.json'
INTERFACE = f'{MOD}interface-installation-release-candidate.json'


def pin(data):
    return dict(bytes=len(data), sha256=sha_bytes(data))


def icon_frames(icon):
    reserved, kind, count = struct.unpack_from('<HHH', icon)
    require((reserved, kind) == (0, 1) and count, 'Expected a Windows icon')
    images = []
    for index in range(count):
        size, offset = struct.unpack_from('<II', icon, 14 + index * 16)
        require(size and offset >= 6 + count * 16 and offset + size <= len(icon),
                'Invalid frame in the official Windows icon')
        images.append(icon[offset:offset + size])
    return images


def project_patch_icons(base, build, metadata, launcher, gui, *, include_icon_file=True, launcher_icon=None):
    def member(name):
        return metadata[name] if name in metadata else base.read(name)

    icon = (RELEASE / 'bootstrap/BG2HD.ico').read_bytes()
    for name, executable, images in (
        (LAUNCHER, launcher, icon_frames(launcher_icon or icon)), (GUI, gui, icon_frames(icon)),
    ):
        require(executable.startswith(b'MZ') and all(image in executable for image in images),
                f'{name} lacks the official Windows icon frames')
    require(icon in gui, 'The installer window lacks the official icon')
    require(GUI not in metadata or metadata[GUI] == gui, 'Conflicting GUI builds in the package')
    for name in ('bg2hd/tools/Install-BG2HD.ps1', 'bg2hd/tools/bg2hd-install-selection.ps1',
                 f'{MOD}install-options.json'):
        require(member(name) in gui, f'GUI and package files differ: {name}')

    runtime = json.loads(member(RUNTIME))
    runtime['startup_splash']['launcher'] = pin(launcher)
    splash_bytes = len(launcher) + runtime['startup_splash']['image']['bytes']
    optimization = json.loads(member(OPTIMIZATION))
    optimization['installed']['startup_splash_bytes'] = splash_bytes
    build['installed_payload']['startup_splash_bytes'] = splash_bytes
    build['visual_installer'] = pin(gui)

    if INTERFACE in metadata or INTERFACE in base.NameToInfo:
        interface = json.loads(member(INTERFACE))
        visual_installer = interface['visual_installer']
        banners = list((ROOT / 'visuels/bannieres/sans-titre-ni-logo').glob('*-1080p-REF.png'))
        require(len(banners) == 1, 'Expected one approved installer panorama')
        banner, = banners
        panorama = banner.read_bytes()
        require(panorama in gui, 'The GUI lacks the approved installer panorama')
        visual_installer['reference_banner'].update(source=banner.relative_to(ROOT).as_posix(), **pin(panorama))
        visual_installer['embedded_resources']['BG2HD.ico'] = 'bootstrap/BG2HD.ico'
        metadata[INTERFACE] = json_bytes(interface)

    metadata.update({GUI: gui, LAUNCHER: launcher,
                     STEAM: (RELEASE / STEAM).read_bytes(),
                     RUNTIME: json_bytes(runtime), OPTIMIZATION: json_bytes(optimization)})
    if include_icon_file:
        metadata[ICON] = icon
