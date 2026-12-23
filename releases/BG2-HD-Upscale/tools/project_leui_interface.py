"""Project the LeUI detection of component 120 onto a parent archive.

The shared images are copied only without LeUI, and leave the refresh pins of the installer:
a pinned file owned by LeUI would make every later run reinstall component 120, then fail.
"""
import json
import re

from build_volume_candidate import ROOT, RELEASE, json_bytes, require, sha_bytes

CANDIDATE = RELEASE / 'manifests/leui-interface-20261223-v1.json'
TP2 = 'bg2hd/bg2hd.tp2'
RUNTIME = 'bg2hd/manifests/runtime-compatibility.json'


def project(parent, metadata):
    """Another lot may already have projected the TP2 or the runtime manifest."""
    candidate = json.loads(CANDIDATE.read_bytes())
    data = (ROOT / candidate['patch']['path']).read_bytes().replace(b'\r\n', b'\n')
    require((len(data), sha_bytes(data)) == (candidate['patch']['bytes'], candidate['patch']['sha256']),
            'Unexpected LeUI patch')
    require(candidate['member'] not in parent.namelist(), 'LeUI patch already packaged')

    tp2 = (metadata.get(TP2) or parent.read(TP2)).decode('utf-8')
    block, = re.findall(r'(?ms)^BEGIN @100120\n.*?(?=^BEGIN @)', tp2)
    shared = [line for line in block.splitlines(True)
              if (copy := re.fullmatch(r'  COPY_LARGE ~[^~]+~ ~(override/[^~]+)~\n', line)) and copy[1] in candidate['files']]
    require(len(shared) == len(candidate['files']) == len(set(shared)), 'Unexpected component 120 images')
    kept = ''.join(line for line in block.splitlines(True) if line not in shared)
    anchor = '  MKDIR ~override~\n'
    require(kept.count(anchor) == 1, 'Unexpected component 120 layout')
    guarded = (f'{anchor}  INCLUDE ~{candidate["member"]}~\n  ACTION_IF NOT bg2hd_leui_interface THEN BEGIN\n'
               + ''.join('  ' + line for line in shared) + '  END\n')

    runtime = json.loads(metadata.get(RUNTIME) or parent.read(RUNTIME))
    target, = [row for row in runtime['renderer']['startup_loading']['refresh_components'] if row['component_id'] == 120]
    pinned = [name for name in target['files'] if name in candidate['files']]
    require(sorted(pinned) == candidate['unpinned'] and len(pinned) < len(target['files']), 'Unexpected refresh pins')
    for name in pinned:
        del target['files'][name]

    metadata[candidate['member']] = data
    metadata[TP2] = tp2.replace(block, kept.replace(anchor, guarded)).encode('utf-8')
    metadata[RUNTIME] = json_bytes(runtime)
    return candidate
