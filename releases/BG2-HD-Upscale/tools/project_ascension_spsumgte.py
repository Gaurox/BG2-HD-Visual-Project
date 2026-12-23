"""Project the RLE/BAMC SPSUMGTE.bam onto a parent archive (component 4100).

Same pixels, storage accepted by Ascension. The effects manifest is a refresh pin of the installer:
its new hash makes an update from r3 reinstall component 4100, which delivers the file.
"""
import json

from build_volume_candidate import ROOT, RELEASE, json_bytes, require, sha_bytes

CANDIDATE = RELEASE / 'manifests/ascension-spsumgte-20261223-v1.json'
MANIFESTS = 'bg2hd/manifests/'
EFFECTS = 'bg2hd/payload/effects-spmagmis-spmindat-spfearef/manifest.json'
INSTALLED = 'iee-assets/effects/manifest.json'


def replace_hash(node, old, new):
    """Replace a hash wherever it is a value; return the number of replacements."""
    count = 0
    for key, value in node.items() if isinstance(node, dict) else enumerate(node):
        if isinstance(value, (dict, list)):
            count += replace_hash(value, old, new)
        elif value == old:
            node[key] = new
            count += 1
    return count


def project(parent, metadata):
    """Another lot may already have projected these manifests."""
    candidate = json.loads(CANDIDATE.read_bytes())
    old, new, member = candidate['parent'], candidate['replacement'], candidate['member']
    data = (ROOT / new['source']).read_bytes()
    require((len(data), sha_bytes(data)) == (new['bytes'], new['sha256']), 'Unexpected SPSUMGTE.bam')
    current = metadata.get(member) or parent.read(member)
    require((len(current), sha_bytes(current)) == (old['bytes'], old['sha256']), 'Unexpected parent SPSUMGTE.bam')
    load = lambda name: metadata.get(name) or parent.read(name)

    effects = load(EFFECTS)
    before = sha_bytes(effects)
    manifest = json.loads(effects)
    carrier, = [row for row in manifest['runtime_bam_carriers'] if row['asset'] == candidate['destination']]
    require((carrier['bytes'], carrier['sha256']) == (old['bytes'], old['sha256']), 'Unexpected effects manifest')
    for field in (f'"bytes": {old["bytes"]}', f'"sha256": "{old["sha256"]}"'):
        require(effects.count(field.encode()) == 1, f'Ambiguous effects manifest field: {field}')
    effects = (effects.replace(f'"bytes": {old["bytes"]}'.encode(), f'"bytes": {new["bytes"]}'.encode())
               .replace(old['sha256'].encode(), new['sha256'].encode()))
    after = sha_bytes(effects)

    content = json.loads(load(MANIFESTS + 'content.json'))
    entries = {row['destination']: row for row in content['entries'] if row['component_id'] == candidate['component_id']}
    row = entries[candidate['destination']]
    require(row['sha256'] == old['sha256'], 'Unexpected content entry')
    row.update(new)
    require(entries[INSTALLED]['sha256'] == before, 'Unexpected effects manifest entry')
    entries[INSTALLED].update(bytes=len(effects), sha256=after)

    candidates = json.loads(load(MANIFESTS + 'effect-release-candidates.json'))
    row, = [row for group in candidates['candidates'] for row in group.get('runtime_files', [])
            if row['destination'] == candidate['destination']]
    require(row['sha256'] == old['sha256'], 'Unexpected effect candidate')
    row.update(new)

    changed = {'content.json': content, 'effect-release-candidates.json': candidates}
    for name, expected in (('release-reconciliation.json', 1), ('runtime-compatibility.json', 2)):
        changed[name] = json.loads(load(MANIFESTS + name))
        require(replace_hash(changed[name], before, after) == expected, f'Unexpected effects pins in {name}')

    metadata[member], metadata[EFFECTS] = data, effects
    metadata.update({MANIFESTS + name: json_bytes(value) for name, value in changed.items()})
    return candidate
