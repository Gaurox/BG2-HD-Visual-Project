"""python install.py install | restore : swap GUIBG in the Steam game; the replaced files are kept in the backup folder."""
from pathlib import Path
import hashlib, json, os, shutil, subprocess, sys

HERE = Path(__file__).resolve().parent
GAME = Path("G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition")
BACKUP = HERE.parents[2] / 'backups/bg2ee-installations/2026-12-24-guibg-avant-fond-classique'
FILES = [f'override/MOS{n}.PVRZ' for n in range(9080, 9086)] + [f'iee-assets/UIREVIEW-MOS{n}-x{s}.dxt5' for n in range(9080, 9086) for s in (2, 4)]
REGISTRY = 'iee-assets/ui-review-atlases.txt'
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()

running = subprocess.run(['tasklist'], capture_output=True, text=True, errors='replace').stdout.lower()
assert 'baldur' not in running and 'infinityloader' not in running, 'close the game first'
rows = json.loads((HERE / 'registry.json').read_text())
old, new = (rows['previous'], rows['new']) if sys.argv[1] == 'install' else (rows['new'], rows['previous'])
registry = (GAME / REGISTRY).read_bytes()
for row in old:
    assert registry.count(row.encode()) == 1, f'unexpected registry: {row}'
if sys.argv[1] == 'install':
    assert (GAME / 'override/GUIBG.MOS').read_bytes() == (HERE / 'runtime/override/GUIBG.MOS').read_bytes()
    BACKUP.mkdir(parents=True)
    for name in FILES + [REGISTRY]:
        (BACKUP / name).parent.mkdir(exist_ok=True)
        shutil.copy2(GAME / name, BACKUP / name)
        assert sha(BACKUP / name) == sha(GAME / name)
source = HERE / 'runtime' if sys.argv[1] == 'install' else BACKUP
for name in FILES:
    new_file = GAME / (name + '.new')               # a new file, never a write into one shared with a test copy (hard links)
    shutil.copyfile(source / name, new_file)
    os.replace(new_file, GAME / name)
    assert sha(source / name) == sha(GAME / name), name
for before, after in zip(old, new):
    registry = registry.replace(before.encode(), after.encode())
(GAME / REGISTRY).write_bytes(registry)
print(sys.argv[1], 'done:', len(FILES), 'files and 6 registry rows; backup', BACKUP)
