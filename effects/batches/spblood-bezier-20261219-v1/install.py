"""Install the verified SPBLOOD/explosion contour trial with an atomic directory swap."""
import argparse
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'pipeline/scripts'))
sys.path.insert(0,str(ROOT/'effects/batches/webentd-sdf-branches-20261206-v1'))
sys.path.insert(0,str(ROOT/'engine/InfinityEngine-Enhancer/source-patchee/tools'))
import stage
import install_renderer_candidate as tx


def fingerprints(path):
    assert {p.name for p in path.iterdir()}==set(stage.FILES), path
    return {name:stage.fingerprint(path/name) for name in stage.FILES}


def install(game,run):
    game=tx.validate_game_root(game)
    parent=(game/'iee-assets').resolve(strict=True)
    active=(parent/'effects').resolve(strict=True)
    staged=parent/'effects-stage-spblood-contours-20261219-v1'
    backup=parent/'effects-before-spblood-contours-20261219-v1'
    assert all(p.parent==parent for p in (active,staged,backup))
    assert not staged.exists() and not backup.exists()
    plan=json.loads((run/'staging.json').read_text(encoding='utf-8'))
    tx.ensure_game_stopped(tx.running_game_processes)
    assert fingerprints(active)==plan['before']
    candidate=run/'candidate'
    assert fingerprints(candidate)==plan['candidate']
    shutil.copytree(candidate,staged)
    assert fingerprints(staged)==plan['candidate']
    tx.ensure_game_stopped(tx.running_game_processes)
    assert fingerprints(active)==plan['before']
    try:
        active.rename(backup)
        staged.rename(active)
        assert fingerprints(active)==plan['candidate']
    except Exception:
        if backup.exists():
            if active.exists():
                active.rename(staged)
            backup.rename(active)
        raise
    receipt=dict(status='installed',active=str(active),backup=str(backup),
                 before=plan['before'],after=plan['candidate'],logical_frames=plan['logical_frames'])
    (run/'installation.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    print('Installed SPBLOOD and X33N31; previous pack preserved:',backup)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game',type=Path,required=True)
    parser.add_argument('--run',type=Path,required=True)
    args=parser.parse_args()
    install(args.game.resolve(strict=True),args.run.resolve(strict=True))
