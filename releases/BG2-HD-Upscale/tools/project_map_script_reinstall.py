"""Project the tested map script reinstall fix without rewriting historical candidates."""
import json

from build_volume_candidate import ROOT, RELEASE, json_bytes, require, sha_bytes

CANDIDATE = RELEASE / 'manifests/map-script-reinstall-20261222-v1.json'


def project(parent, metadata):
    candidate = json.loads(CANDIDATE.read_bytes())
    for item in candidate['components']:
        member = item['member']
        previous = item['previous']
        replacement = item['replacement']
        parent_data = parent.read(member)
        require((len(parent_data), sha_bytes(parent_data)) ==
                (previous['bytes'], previous['sha256']), f'Unexpected parent patch: {member}')
        data = (ROOT / replacement['path']).read_bytes().replace(b'\r\n', b'\n')
        require((len(data), sha_bytes(data)) ==
                (replacement['bytes'], replacement['sha256']), f'Unexpected corrected patch: {member}')
        event_member = item['event_manifest']
        event = json.loads(parent.read(event_member))
        require(event['game_patch']['patch'] == previous, f'Unexpected parent event pin: {event_member}')
        require(event['game_patch']['stock_sha256'] == item['stock_sha256'] and
                event['game_patch']['expected_vanilla_result_sha256'] ==
                item['expected_vanilla_result_sha256'], f'Unexpected event script contract: {event_member}')
        event['game_patch']['patch'] = replacement
        metadata[member] = data
        metadata[event_member] = json_bytes(event)
    return candidate
