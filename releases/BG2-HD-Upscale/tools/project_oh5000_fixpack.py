"""Project the OH5000 / EE Fixpack correction onto a parent archive (component 2340)."""
import json

from build_volume_candidate import ROOT, RELEASE, require, sha_bytes

CANDIDATE = RELEASE / 'manifests/oh5000-fixpack-20261223-v1.json'
TP2 = 'bg2hd/bg2hd.tp2'


def project(parent, metadata):
    """Add the patch and its INCLUDE. Another lot may already have projected the TP2."""
    candidate = json.loads(CANDIDATE.read_bytes())
    data = (ROOT / candidate['patch']['path']).read_bytes().replace(b'\r\n', b'\n')
    require((len(data), sha_bytes(data)) == (candidate['patch']['bytes'], candidate['patch']['sha256']),
            'Unexpected OH5000 patch')
    require(candidate['member'] not in parent.namelist(), 'OH5000 patch already packaged')
    tp2 = metadata.get(TP2) or parent.read(TP2)
    anchor, include = candidate['insert_after'].encode(), candidate['include'].encode()
    require(tp2.count(anchor) == 1 and include not in tp2, 'Unexpected OH5000 component')
    for line in data.decode().splitlines():
        if line.lstrip().startswith('COPY_LARGE'):
            require(line.split('~')[1] in parent.namelist(), f'Missing payload: {line}')
    metadata[candidate['member']] = data
    metadata[TP2] = tp2.replace(anchor, anchor + include)
    return candidate
