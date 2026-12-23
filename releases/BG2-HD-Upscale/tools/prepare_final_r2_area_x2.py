"""Build 1.0.0 r2 from the r1 ZIP: antivirus-clean launchers, splash, options DLL and WeiDU engine.

The game payload, renderer, TP2 and component list of r1 are carried over byte for byte.
"""

import argparse
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

from build_volume_candidate import BUILD, CHECKS, DLL, MOD, ROOT, RELEASE, TP2, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import RUNTIME, write_archive
from project_nexus_final_r1 import SOURCE_INVENTORY, SOURCE_ROOT as OLD_SOURCE_ROOT


VERSION, PARENT, REVISION = '1.0.0', 'r1', 'r2'
KIND = 'local-final-not-public'
NAME = 'BG2HD-{}-windows-local-{}-area-animations-x2-splash'
OUTPUT = RELEASE / f'dist-local/{VERSION}/{NAME.format(VERSION, REVISION)}.zip'
RECEIPT = RELEASE / f'manifests/local-archive-{VERSION}-{REVISION}-area-animations-x2-splash.json'
PARENT_RECEIPT = RELEASE / f'manifests/local-archive-{VERSION}-{PARENT}-area-animations-x2-splash.json'

CANDIDATES = RELEASE / 'release-inputs/antivirus-candidates-20261223'
WEIDU = RELEASE / 'release-inputs/weidu-251'
WEIDU_INVENTORY = WEIDU / 'weidu-source-inventory-251.json'
SOURCE_ROOT = 'sources/weidu-251.00/'
SETUP = 'setup-bg2hd.exe'
SETUP_SHA = '204EA856CE4C830D0C67988F9EBAAC1C5171C8C8C2715E999E05D638B326BE3F'
GUI, UNINSTALL_GUI = 'Install-BG2HD-GUI.exe', 'Uninstall-BG2HD-GUI.exe'
LAUNCHERS = {'Install-BG2HD.exe': 'Install-BG2HD.cmd', 'Uninstall-BG2HD.exe': 'Uninstall-BG2HD.cmd'}
SPLASH = 'bg2hd/startup/BG2HD-Splash.exe'
STARTUP = 'bg2hd/startup/BG2HD-Startup.png'
OPTIONS = 'bg2hd/options/'
BANNER = ROOT / ('visuels/bannieres/sans-titre-ni-logo/athkatla-reconstitution-carte-hd-temple-'
                 'gouvernement-architecture-v3-1080p-REF.png')

# Package member -> frozen input, exact SHA-256.
INPUTS = {
    GUI: (CANDIDATES / 'gui/out' / GUI, '93029AFB56CD2B4AC24622FBB10C6A8BAFDCD292D3BB14CBF6ABC6FC21F4D1FB'),
    UNINSTALL_GUI: (CANDIDATES / 'gui/out' / UNINSTALL_GUI, '93029AFB56CD2B4AC24622FBB10C6A8BAFDCD292D3BB14CBF6ABC6FC21F4D1FB'),
    'Install-BG2HD.cmd': (CANDIDATES / 'gui/out/Install-BG2HD.cmd', '5EA42D34B5FA365675C493637B77947CAD2FC0E05EADACCCFF4CD935200309FD'),
    'Uninstall-BG2HD.cmd': (CANDIDATES / 'gui/out/Uninstall-BG2HD.cmd', 'BAAE2ED55B9F3D235EF36B22A9CB1DBA8203E35966640D0C133D186C4B9BABEC'),
    SETUP: (WEIDU / SETUP, SETUP_SHA),
    SPLASH: (CANDIDATES / 'splash/out/BG2HD-Splash.exe', '64213A26633023A661F73C147FB353A5A2376A4230C2735F4061E0BFFE398DC5'),
    OPTIONS + 'BG2HDOptions.dll': (CANDIDATES / 'options/BG2HDOptions.dll', '55268799B5ACCE21185D36E8A8C0C5D8A3F64296358459A5067E448F046B4B1F'),
    OPTIONS + 'BG2HDOPT.menu': (CANDIDATES / 'options/BG2HDOPT.menu', 'D53D376FA8590E8F52F145D8B38D6CC45C89AE6E66E967D2E3F456DFCDFC780B'),
    OPTIONS + 'M_BG2HDO.lua': (CANDIDATES / 'options/M_BG2HDO.lua', '8369A36C9589E91AB7C8E91A3EE9C64633EE7A287CA1B1E955F7EDC83B61C85D'),
    'bg2hd/startup/BG2HD.ico': (RELEASE / 'bootstrap/BG2HD.ico', '4C747CD869703407F58FDE6AA3EB931BC41268F2E20583BA1C0CFBD8589BB6BC'),
    'bg2hd/startup/BG2HD-Installer.png': (BANNER, 'EF1F26766BAC501FF83304BB0D6B01139A5EBC4E251DAD1ECE82FD197B3F41C6'),
}
# Core pins of runtime-compatibility.json: installed path -> package member.
CORE = {'Baldur.exe': SPLASH, 'BG2HDOptions.dll': OPTIONS + 'BG2HDOptions.dll',
        'override/M_BG2HDO.lua': OPTIONS + 'M_BG2HDO.lua', 'override/BG2HDOPT.menu': OPTIONS + 'BG2HDOPT.menu'}
# The GUI refuses to start unless these packaged scripts match its embedded list.
GUI_SCRIPTS = CANDIDATES / 'gui/scripts.sha256'
CHANGED_TOOLS = {'bg2hd/tools/Install-BG2HD.ps1', 'bg2hd/tools/Invoke-BG2HDGui.ps1'}
# Shipped documents naming the console launchers. Changelog history stays as written.
LAUNCHER_DOCS = ('README_FR.md', 'README_EN.md', 'KNOWN_ISSUES.md', 'docs/ARCHITECTURE.md', 'docs/DEPENDENCY_BOOTSTRAP.md',
                 'docs/INTERFACE_INSTALLATION_RELEASE.md', 'docs/RECOVERY.md', 'docs/STEAM_INTEGRATION.md', 'docs/TESTING.md')
WEIDU_LABEL = 'WeiDU 251.00 (local non-UPX rebuild + registry API correction)'


def replace(data, old, new, count=1):
    old, new = old.encode('utf-8'), new.encode('utf-8')
    require(data.count(old) == count, f'Expected {count} occurrence(s) of {old!r}, found {data.count(old)}')
    return data.replace(old, new)


def row(data):
    return dict(bytes=len(data), sha256=sha_bytes(data))


def project_binaries(parent, metadata):
    for member, (path, digest) in INPUTS.items():
        data = path.read_bytes()
        require(sha_bytes(data) == digest, f'Frozen input differs: {path}')
        metadata[member] = data
    tools = CANDIDATES / 'gui/package/bg2hd/tools'
    changed = set()
    for path in sorted(tools.iterdir()):
        member, data = f'bg2hd/tools/{path.name}', path.read_bytes()
        if member not in parent.NameToInfo or parent.read(member) != data:
            metadata[member] = data
            changed.add(member)
    require(changed == CHANGED_TOOLS, f'Unexpected packaged tool changes: {changed ^ CHANGED_TOOLS}')
    embedded = GUI_SCRIPTS.read_bytes().strip()
    lines = embedded.decode('ascii').split()
    pins = {name.lstrip('*'): digest.upper() for digest, name in zip(lines[::2], lines[1::2])}
    require(embedded.splitlines()[0] in metadata[GUI] and pins, 'GUI does not embed the frozen script list')
    for name, digest in pins.items():
        member = 'bg2hd/tools/' + name.replace('\\', '/').rsplit('/', 1)[-1]
        data = metadata[member] if member in metadata else parent.read(member)
        require(sha_bytes(data) == digest, f'GUI would refuse the packaged script: {member}')


def project_weidu(parent, metadata):
    inventory = json.loads(WEIDU_INVENTORY.read_bytes())
    require(inventory['engine_sha256'] == SETUP_SHA and len(inventory['files']) == 291, 'Unexpected WeiDU 251 inventory')
    source, entries = WEIDU / 'source', []
    require({p.relative_to(source).as_posix() for p in source.rglob('*') if p.is_file()} ==
            {entry['path'] for entry in inventory['files']}, 'WeiDU source tree differs from its inventory')
    for entry in inventory['files']:
        data = (source / entry['path']).read_bytes()
        require(row(data) == dict(bytes=entry['bytes'], sha256=entry['sha256']), f"WeiDU source differs: {entry['path']}")
        member = SOURCE_ROOT + entry['path']
        metadata[member] = data
        entries.append(dict(path=member, **row(data)))
    metadata[SOURCE_INVENTORY] = json_bytes(dict(schema='weidu-corresponding-source-v1',
        engine=inventory['engine'], engine_sha256=SETUP_SHA, upstream=inventory['upstream'],
        upstream_commit=inventory['upstream_commit'], source_directory=SOURCE_ROOT,
        files=sorted(entries, key=lambda e: e['path'])))

    member = MOD + 'licenses-and-exclusions.json'
    licenses = json.loads(parent.read(member))
    record, = [entry for entry in licenses['licenses'] if entry['component'].startswith('WeiDU 249.00')]
    record.update(component=f'{WEIDU_LABEL}, separate executable', binary_sha256=SETUP_SHA.lower(),
                  source_archive=dict(url=inventory['upstream'], upstream_commit=inventory['upstream_commit'],
                                      build_instructions=SOURCE_ROOT + 'BUILD.md; licenses/WEIDU-SOURCE.md',
                                      package_directory=SOURCE_ROOT, inventory=SOURCE_INVENTORY))
    metadata[member] = json_bytes(licenses)

    metadata['licenses/WEIDU-SOURCE.md'] = f'''# WeiDU 251.00 — binary and corresponding source

| Item | Value |
|---|---|
| Binary | `setup-bg2hd.exe`: local rebuild, not an official WeiDU release, not UPX-compressed, unsigned |
| Binary SHA-256 | `{SETUP_SHA.lower()}` |
| Upstream | <{inventory['upstream']}>, commit `{inventory['upstream_commit']}` |
| Modification | `{SOURCE_ROOT}registry-api-correctness.patch` (Windows registry API correction), already applied in the source tree |
| License | [Upstream GPL-2.0 COPYING](GPL-2.0.txt) |
| Corresponding source | `{SOURCE_ROOT}`, 291 files, inventory `{SOURCE_INVENTORY}` |
| Build instructions | `{SOURCE_ROOT}BUILD.md`, `{SOURCE_ROOT}weidu-251.00/README.md` |

The package includes the complete corresponding source tree beside the separate WeiDU executable
(GPL v2 section 3(a)). A bare upstream link is not used as a substitute for accompanying source.
No personal written-source offer is made. The package builder checks the binary and every source file
against the inventory. Packages up to 1.0.0 r1 contain the official WeiDU 249.00 binary and its source.
'''.encode('utf-8')

    text = parent.read('docs/LICENCES.md')
    text = replace(text, 'WeiDU 249.00 executable', f'{WEIDU_LABEL} executable')
    metadata['docs/LICENCES.md'] = replace(text, OLD_SOURCE_ROOT, SOURCE_ROOT, 2)
    metadata['THIRD_PARTY_NOTICES.md'] = replace(parent.read('THIRD_PARTY_NOTICES.md'),
        '[WeiDU 249.00](https://github.com/WeiDUorg/weidu/tree/v249.00)', f'[{WEIDU_LABEL}]({inventory["upstream"]})')
    metadata['licenses/README.md'] = replace(parent.read('licenses/README.md'), 'weidu/v249.00/COPYING', 'weidu/v251.00/COPYING')
    return {name for name in parent.NameToInfo if name.startswith(OLD_SOURCE_ROOT)}


def project_manifests(parent, metadata, parent_digest):
    build = json.loads(parent.read(BUILD))
    require((build['version'], build['revision'], build['package_kind']) == (VERSION, PARENT, KIND), 'Unexpected parent')
    build.update(revision=REVISION, source_archive_sha256=parent_digest, validated_in_game=False,
                 bootstrap_launcher='Install-BG2HD.cmd', uninstall_launcher='Uninstall-BG2HD.cmd',
                 bootstrap_launcher_sha256=sha_bytes(metadata['Install-BG2HD.cmd']),
                 uninstall_launcher_sha256=sha_bytes(metadata['Uninstall-BG2HD.cmd']),
                 visual_installer=row(metadata[GUI]), visual_uninstaller=row(metadata[UNINSTALL_GUI]),
                 weidu_engine=dict(row(metadata[SETUP]), version='251.00', source_inventory=SOURCE_INVENTORY))
    for pin in build['game_options']:
        if pin['path'] in metadata:
            pin.update(row(metadata[pin['path']]))

    runtime = json.loads(parent.read(RUNTIME))
    launcher = runtime['startup_splash']['launcher']
    for installed, member in CORE.items():
        require(runtime['core_integrity']['core_files'][installed] == sha_bytes(parent.read(member)), f'Parent pin differs: {installed}')
        runtime['core_integrity']['core_files'][installed] = sha_bytes(metadata[member])
    launcher.update(row(metadata[SPLASH]))
    runtime['renderer']['reproducible_source_build']['build_status'] = f'{VERSION} {REVISION}, Steam lifecycle pending.'
    metadata[RUNTIME] = json_bytes(runtime)
    build['installed_payload']['startup_splash_bytes'] = launcher['bytes'] + runtime['startup_splash']['image']['bytes']

    member = MOD + 'map-opening-release-candidate.json'
    opening = json.loads(parent.read(member))
    opening['package'].update(revision=REVISION)
    metadata[member] = json_bytes(opening)

    member = MOD + 'dependency-bootstrap.json'
    metadata[member] = replace(parent.read(member), 'Install-BG2HD.exe', 'Install-BG2HD.cmd')

    member = MOD + 'interface-installation-release-candidate.json'
    interface = json.loads(parent.read(member))
    base = CANDIDATES.relative_to(ROOT).as_posix()
    for entry in interface['game_options']['files']:
        packaged = entry['package']['path']
        if packaged in metadata:
            source = CANDIDATES / 'options' / Path(entry['source']).name
            entry.update(source=f'{base}/options/{source.name}',
                         source_sha256_lf=sha_bytes(source.read_bytes().replace(b'\r\n', b'\n')))
            entry['package'].update(row(metadata[packaged]))
            if 'build' in entry:
                entry['build'] = dict(script=f'{base}/options/build.cmd', exports=entry['build']['exports'])
    del interface['game_options']['beta_reporting']
    gui = interface['visual_installer']
    gui.update(builder=f'{base}/gui/build.ps1', sources=[f'{base}/gui/{name}' for name in
               ('Install-BG2HD-GUI.cs', 'BG2HDGuiBackend.cs', 'BG2HDLocalization.cs', 'AssemblyInfo.cs')],
               package_resources={'banner': 'bg2hd/startup/BG2HD-Installer.png', 'icon': 'bg2hd/startup/BG2HD.ico',
                                  'backend': 'bg2hd/tools/Invoke-BG2HDGui.ps1'},
               other_launchers=['Install-BG2HD.cmd', 'Uninstall-BG2HD.cmd', SETUP], **row(metadata[GUI]))
    del gui['embedded_resources']
    interface['visual_uninstaller'].update(builder=f'{base}/gui/build.ps1 (same binary, mode selected by file name)',
                                           **row(metadata[UNINSTALL_GUI]))
    metadata[member] = json_bytes(interface)
    return build


def project_documents(parent, metadata):
    for member in LAUNCHER_DOCS:
        data = parent.read(member)
        for old, new in LAUNCHERS.items():
            data = data.replace(old.encode(), new.encode())
        metadata[member] = data
    for member, old in (('README_FR.md', 'version 1.0.0 r1 est'), ('README_EN.md', 'Version 1.0.0 r1 is'),
                        ('KNOWN_ISSUES.md', 'BG2 HD 1.0.0 r1')):
        metadata[member] = replace(metadata[member], old, old.replace('r1', 'r2'))
    metadata['BUILD-STATUS.txt'] = replace(parent.read('BUILD-STATUS.txt'), '1.0.0 r1', '1.0.0 r2')
    metadata['CHANGELOG.md'] = replace(parent.read('CHANGELOG.md'), '# Changelog\n', '''# Changelog

## 1.0.0 r2 (animations de décor x2, splash)

- Contenu du jeu identique à la r1 : cartes, sprites, animations, effets, interface, cinématiques et moteur de rendu inchangés.
- Réduction des faux positifs antivirus : installateur et désinstalleur graphiques, lanceur splash et DLL du menu d’options recompilés.
- `Install-BG2HD.cmd` et `Uninstall-BG2HD.cmd` remplacent les deux EXE en mode texte, avec le même script PowerShell.
- `setup-bg2hd.exe` : WeiDU 251.00 recompilé sans compression UPX, sources complètes incluses.
- Icône du fichier `Baldur.exe` : icône du projet BG2 HD. L’icône de la fenêtre du jeu ne change pas.
''')


def projection(parent, parent_digest):
    metadata = {}
    expected = checksums(parent)
    project_binaries(parent, metadata)
    removed = project_weidu(parent, metadata) | set(LAUNCHERS)
    build = project_manifests(parent, metadata, parent_digest)
    project_documents(parent, metadata)
    metadata[BUILD] = json_bytes(build)
    require(removed <= set(expected), 'Missing removed members in parent')
    for member in removed:
        del expected[member]
    expected.update({member: sha_bytes(data) for member, data in metadata.items()})
    require(not any(name.startswith(('bg2hd/payload/', 'bg2hd/renderer/')) for name in metadata) and
            not {TP2, MOD + 'content.json', DLL} & set(metadata), 'r2 must not touch the game payload')
    return build, expected, metadata, removed


def parent_inputs():
    receipt = json.loads(PARENT_RECEIPT.read_bytes())
    source = ROOT / receipt['archive']['path']
    require(source.stat().st_size == receipt['archive']['bytes'], 'Parent r1 size differs')
    return receipt, source


def verify(path):
    receipt, source = parent_inputs()
    with ZipFile(source) as parent, ZipFile(path) as output:
        _, expected, metadata, _ = projection(parent, receipt['archive']['sha256'])
        require(checksums(output) == expected, 'Final archive checksums differ from the projection')
        require(sorted(output.namelist()) == sorted(set(expected) | {CHECKS}), 'Final archive member inventory differs')
        for member, data in metadata.items():
            require(output.read(member) == data, f'Final member differs: {member}')
    print('FINAL_R2_AREA_X2_SPLASH=PASSED', flush=True)


def plan():
    receipt, source = parent_inputs()
    with ZipFile(source) as parent:
        _, expected, metadata, removed = projection(parent, receipt['archive']['sha256'])
        for member in sorted(metadata):
            if not member.startswith(SOURCE_ROOT):
                state = 'A' if member not in parent.NameToInfo else '=' if parent.read(member) == metadata[member] else 'M'
                print(state, member, len(metadata[member]))
        print(f'{sum(m.startswith(SOURCE_ROOT) for m in metadata)} WeiDU source files added; {len(removed)} members removed; '
              f'{len(expected) + 1} final members')


def package():
    receipt, source = parent_inputs()
    partial, sidecar = OUTPUT.with_suffix('.partial.zip'), OUTPUT.with_suffix('.zip.sha256')
    require(not any(path.exists() for path in (OUTPUT, partial, sidecar, RECEIPT)), 'Preserve existing r2 artifacts')
    print('Verification SHA-256 du parent r1', flush=True)
    require(sha(source) == receipt['archive']['sha256'], 'Parent r1 SHA-256 differs')
    with ZipFile(source) as parent:
        build, expected, metadata, removed = projection(parent, receipt['archive']['sha256'])
        print(f'{len(metadata)} membres projetes ; {len(expected) + 1} membres finaux', flush=True)
        write_archive(parent, partial, expected, metadata, {})
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    print('Calcul du SHA-256 r2', flush=True)
    digest = sha(partial)
    packaging = dict(receipt['nexus_packaging'], extracted_weidu_source_files=291,
                     inventory_sha256=dict(receipt['nexus_packaging']['inventory_sha256'],
                                           **{'weidu-source-inventory.json': sha_bytes(metadata[SOURCE_INVENTORY])}))
    del packaging['defender']
    record = dict(receipt, version=VERSION, revision=REVISION, package_kind=KIND,
                  parent=dict(version=VERSION, revision=PARENT, sha256=receipt['archive']['sha256']),
                  parent_archive_sha256=receipt['archive']['sha256'], builder='tools/prepare_final_r2_area_x2.py',
                  candidate=(CANDIDATES / 'README.md').relative_to(RELEASE).as_posix(),
                  installer_gui=build['visual_installer'],
                  uninstaller_gui=dict(build['visual_uninstaller'], locales=receipt['uninstaller_gui']['locales']),
                  weidu_engine=build['weidu_engine'],
                  uninstaller_console_sha256=build['uninstall_launcher_sha256'],
                  startup_launcher=dict(path=SPLASH, sha256=INPUTS[SPLASH][1], source=INPUTS[SPLASH][0].relative_to(ROOT).as_posix()),
                  nexus_packaging=packaging,
                  replaced_inputs={member: digest for member, (_, digest) in INPUTS.items()},
                  fix='Antivirus-clean GUI, console launchers, splash, options DLL and WeiDU 251 engine over r1; game payload unchanged',
                  qualification=dict(packaged_payload='Phase 6B verified', packaged_steam_lifecycle='pending',
                                     public_distribution='blocked'),
                  archive=dict(path=OUTPUT.relative_to(ROOT).as_posix(), bytes=partial.stat().st_size,
                               sha256=digest, members=len(expected) + 1, content_entries=build['content_entries']))
    partial.rename(OUTPUT)
    with sidecar.open('x', encoding='ascii') as stream:
        stream.write(f'{digest}  {OUTPUT.name}\n')
    with RECEIPT.open('xb') as stream:
        stream.write(json_bytes(record))
    print(f'{OUTPUT} - {digest}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--plan', action='store_true')
    mode.add_argument('--build', action='store_true')
    mode.add_argument('--verify', type=Path)
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    elif args.plan:
        plan()
    else:
        package()
