"""Project the world map guard of component 120 onto a parent archive, r6 or a later revision.

The HD image is copied only when every world map of the game drawn with WORLDMAP still has the original size:
over a larger map (BP-BGT Worldmap) it would fill one corner and leave the icons outside.
"""
import json

from build_volume_candidate import RELEASE, require

CANDIDATE = RELEASE / 'manifests/worldmap-mod-20261224-v1.json'
TP2 = 'bg2hd/bg2hd.tp2'
COPY = '    COPY_LARGE ~bg2hd/payload/ui-gameplay/WORLDMAP.MOS~ ~override/WORLDMAP.MOS~\n'
BEFORE = f'  ACTION_IF NOT GAME_IS ~eet~ THEN BEGIN\n{COPY}  END\n'
AFTER = '''  OUTER_SET bg2hd_mod_worldmap = 0
  ACTION_FOR_EACH bg2hd_wmp IN ~worldmap.wmp~ ~worldm25.wmp~ BEGIN
    ACTION_IF FILE_EXISTS_IN_GAME ~%bg2hd_wmp%~ THEN BEGIN
      COPY_EXISTING - ~%bg2hd_wmp%~ ~.../%bg2hd_wmp%~
        READ_LONG 0x8 bg2hd_wmp_count
        READ_LONG 0xc bg2hd_wmp_start
        FOR (bg2hd_wmp_index = 0; bg2hd_wmp_index < bg2hd_wmp_count; ++bg2hd_wmp_index) BEGIN
          bg2hd_wmp_entry = bg2hd_wmp_start + bg2hd_wmp_index * 0xb8
          READ_ASCII bg2hd_wmp_entry bg2hd_wmp_image (8) NULL
          READ_LONG (bg2hd_wmp_entry + 0x8) bg2hd_wmp_width
          READ_LONG (bg2hd_wmp_entry + 0xc) bg2hd_wmp_height
          PATCH_IF ~%bg2hd_wmp_image%~ STRING_EQUAL_CASE ~WORLDMAP~ AND
                   (bg2hd_wmp_width != @WIDTH@ OR bg2hd_wmp_height != @HEIGHT@) BEGIN
            SET bg2hd_mod_worldmap = 1
          END
        END
    END
  END
  ACTION_IF NOT GAME_IS ~eet~ AND NOT bg2hd_mod_worldmap THEN BEGIN
''' + COPY + '  END\n'


def guard(candidate):
    width, height = candidate['original_size']
    return AFTER.replace('@WIDTH@', str(width)).replace('@HEIGHT@', str(height))


def project(parent, metadata):
    """Another lot may already have projected the TP2."""
    candidate = json.loads(CANDIDATE.read_bytes())
    text = (metadata.get(TP2) or parent.read(TP2)).decode('utf-8')
    require(text.count(BEFORE) == 1 and text.count(COPY) == 1, 'Unexpected world map copy')
    metadata[TP2] = text.replace(BEFORE, guard(candidate)).encode('utf-8')
    return candidate
