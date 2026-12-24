"""Install the AR2300 right cascade on Steam dev, or undo it with --restore (FALL1 v2 pack and former FALL2.BAM)."""
import hashlib, json, shutil, struct, subprocess, sys
from pathlib import Path
RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from workspace_paths import get_path
GAME = get_path('bg2ee_game_root', required=True)
A = GAME / 'iee-assets'
ZONE, PACK, SAVE = A / 'areas/AR2300', A / 'area-animation-pack', A / f'before-{RUN.name}'
SRC = ROOT / 'build' / RUN.name
BAMS = ('FALL2.BAM', 'FALLA1.BAM', 'FALLA2.BAM')
OLD = {'FALL2.BAM': '4602BB8B'}           # fixed native BAM of 2026-12-08, saved and put back
ARCHIVE = ('AR2300.index', 'AR2300.grouped')
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()


def must(ok, text):
    if not ok:
        raise SystemExit(text)


def verify(folder):
    """Read the pack the way the DLL does: header, playback, durations, frame sizes."""
    d = (folder / 'AreaAnimations-X4.registry').read_bytes(); o, total = 24, 0
    magic, ver, scale, count, res = struct.unpack_from('<8s4I', d)
    must((magic, ver, scale, res) == (b'IEEAAX4\0', 4, 4, 0), 'registry header')
    for _ in range(count):
        ref, n, cycles, mode, nn, nd, tn, td, bound, x, y, var, s = struct.unpack_from('<8s12I', d, o); o += 56
        name = ref.rstrip(b'\0').decode() + (f'-v{var}' if var else '')
        dims = struct.unpack_from(f'<{2 * n}I', d, o); o += 8 * n
        for i in range(n):
            size = (folder / f'AAX4-{name}-frame{i:03d}.rgba').stat().st_size
            must(size == dims[2 * i] * dims[2 * i + 1] * s * s * 4, f'{name} {i}'); total += size
        for _ in range(cycles):
            a, = struct.unpack_from('<I', d, o); ia = struct.unpack_from(f'<{a}I', d, o + 4); o += 4 + 4 * a
            b, = struct.unpack_from('<I', d, o); ib = struct.unpack_from(f'<{b}I', d, o + 4); o += 4 + 4 * b
            must(max(ia + ib) < n and a * nd * tn == b * td * nn, name + ' timing')
    must(o == len(d) and total <= 512 << 20, 'registry size')
    return count, total


run = subprocess.run(['tasklist'], capture_output=True, text=True, errors='ignore').stdout.lower()
must('baldur.exe' not in run and 'infinityloader' not in run, 'Close the game first')
if '--restore' in sys.argv:
    must((SAVE / 'AR2300').is_dir(), 'no backup')
    shutil.rmtree(ZONE); shutil.move(SAVE / 'AR2300', ZONE)
    for n in ARCHIVE:
        if (SAVE / n).exists(): shutil.move(SAVE / n, PACK / n)
    for n in BAMS: (GAME / 'override' / n).unlink()
    for n in OLD: shutil.move(SAVE / n, GAME / 'override' / n)
    SAVE.rmdir(); print('restored'); raise SystemExit
built = json.loads((RUN / 'build.json').read_text(encoding='utf-8'))
must(not SAVE.exists() and not any((GAME / 'override' / n).exists() for n in BAMS if n not in OLD), 'already installed')
for n, h in OLD.items(): must(sha(GAME / 'override' / n).upper().startswith(h), n + ' is not the expected one')
must(sha(ZONE / 'AreaAnimations-X4.registry') == built['old_registry_sha256'], 'installed pack changed')
print('candidate', verify(SRC / 'pack'))
new = ZONE.with_name('AR2300.new')
shutil.copytree(SRC / 'pack', new)
SAVE.mkdir()
for n in ARCHIVE:
    if (PACK / n).exists(): shutil.move(PACK / n, SAVE / n)
for n in OLD: shutil.copyfile(GAME / 'override' / n, SAVE / n)
shutil.move(ZONE, SAVE / 'AR2300'); new.rename(ZONE)
for n in BAMS: shutil.copyfile(SRC / 'override' / n, GAME / 'override' / n)
print('installed', verify(ZONE))
for f in (SRC / 'pack').iterdir(): must(sha(f) == sha(ZONE / f.name), 'copy ' + f.name)
for n in BAMS: must(sha(GAME / 'override' / n) == built['bams'][n], n)
(RUN / 'installation.json').write_text(json.dumps(dict(
    state='installed-awaiting-ingame-test', area='AR2300', objects=['FALL2'], hidden=['FALLA1', 'FALLA2'],
    registry_sha256=built['registry_sha256'], bams=built['bams'],
    active_pack='config://bg2ee_game_root/iee-assets/areas/AR2300',
    backup=f'config://bg2ee_game_root/iee-assets/{SAVE.name}',
    restore=f'python -B {RUN.relative_to(ROOT).as_posix()}/install_dev.py --restore'), indent=2) + '\n', encoding='utf-8')
