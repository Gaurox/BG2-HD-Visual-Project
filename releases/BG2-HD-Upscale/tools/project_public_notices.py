"""Project the public notices onto a parent archive and return the working documents to leave out."""
import json

from build_volume_candidate import RELEASE, ROOT, require, sha_bytes

CANDIDATE = RELEASE / 'manifests/public-notices-20261226-v1.json'


def project(parent, metadata):
    candidate = json.loads(CANDIDATE.read_bytes())
    names = set(parent.namelist())
    for member, row in candidate['files'].items():
        data = (ROOT / row['path']).read_bytes()
        require((sha_bytes(data), len(data)) == (row['sha256'], row['bytes']), f'Unexpected notice: {member}')
        require(member in names and member not in metadata, f'Unexpected notice member: {member}')
        metadata[member] = data
    removed = candidate['removed']
    require(set(removed) <= names, 'A working document is already absent')
    for member, row in candidate['files'].items():
        require(not any(path.rsplit('/', 1)[1] in metadata[member].decode() for path in removed),
                f'{member} still cites a removed document')
    return removed
