"""Project the pinned game splash and its size and checksum contracts."""

import argparse
import json
from pathlib import Path
import struct
import zipfile

from build_volume_candidate import BUILD, CHECKS, MOD, RELEASE, ROOT, checksums, json_bytes, require, sha_bytes


SELECTION = 'interface-installation-release-candidate.json'
INTERFACE = f'{MOD}{SELECTION}'
RUNTIME = f'{MOD}runtime-compatibility.json'
OPTIMIZATION = f'{MOD}optimization-release.json'
SPLASH = 'bg2hd/startup/BG2HD-Startup.png'
LAUNCHER = 'bg2hd/startup/BG2HD-Splash.exe'


def project_game_startup(base, build, metadata):
    def member(name):
        return metadata[name] if name in metadata else base.read(name)

    candidate = json.loads((RELEASE / 'manifests' / SELECTION).read_bytes())
    game_startup = candidate['game_startup']
    reference = game_startup['reference_banner']
    png = (ROOT / reference['source']).read_bytes()
    require(game_startup['archive_path'] == SPLASH and game_startup['installed_path'] == 'BG2HD-Startup.png',
            'Unexpected game startup destination')
    require((len(png), sha_bytes(png)) == (reference['bytes'], reference['sha256']),
            'Game startup image differs from the release selection')
    require(png[:16] == b'\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR'
            and struct.unpack_from('>II', png, 16) == (reference['width'], reference['height']) == (1920, 1080),
            'Expected the 1920 × 1080 game startup PNG')
    runtime = json.loads(member(RUNTIME))
    runtime['startup_splash']['image'] = {key: reference[key] for key in ('bytes', 'sha256')}
    splash_bytes = runtime['startup_splash']['launcher']['bytes'] + len(png)
    optimization = json.loads(member(OPTIMIZATION))
    optimization['installed']['startup_splash_bytes'] = splash_bytes
    build['installed_payload']['startup_splash_bytes'] = splash_bytes

    interface = json.loads(member(INTERFACE)) if INTERFACE in metadata or INTERFACE in base.NameToInfo else candidate
    interface['game_startup'] = dict(game_startup, status='local-package-lifecycle-pending')
    metadata.update({SPLASH: png, RUNTIME: json_bytes(runtime), OPTIMIZATION: json_bytes(optimization),
                     INTERFACE: json_bytes(interface)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent', type=Path, help='Local ZIP after other release projections')
    parser.add_argument('--stage', type=Path, help='New directory for changed members. Omit for a plan.')
    args = parser.parse_args()
    with zipfile.ZipFile(args.parent) as base:
        expected = checksums(base)
        for name in (BUILD, INTERFACE, RUNTIME, OPTIMIZATION, SPLASH, LAUNCHER):
            require(sha_bytes(base.read(name)) == expected[name], f'Parent entry differs: {name}')
        build = json.loads(base.read(BUILD))
        require(build['package_kind'] == 'local-alpha-not-public', 'Expected a local candidate')
        metadata = {}
        project_game_startup(base, build, metadata)
        metadata[BUILD] = json_bytes(build)
    updated = {name: sha_bytes(data) for name, data in metadata.items()}
    print(json.dumps(updated, indent=2))
    if args.stage:
        expected.update(updated)
        metadata[CHECKS] = ''.join(f'{digest}  {name}\n' for name, digest in sorted(expected.items())).encode('ascii')
        args.stage.mkdir(parents=True, exist_ok=False)
        for name, data in metadata.items():
            path = args.stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)


if __name__ == '__main__':
    main()
