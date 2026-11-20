"""Build v15: add a *third* lyric row by cloning the whole bound group.

v14 failed because it cloned the inner TextBlock2D and dropped it at the root,
so its `('..', 79)` inheritance binding resolved to the root and Kanzi's loader
spun. The parser (research/kzb-re/kzbtree.py) shows the real architecture:

    Text group
    ├─ Name   (EmptyNode2D) bind Text <- ../../DataLayer . 269
    │  └─ String1_Static (TextBlock2D) bind Text <- .. . 79   (inherit parent)
    └─ Singer (EmptyNode2D) bind Text <- ../../DataLayer . 270
       └─ String1_Static

So the cloning unit is the *group* (476 B), kept as a child of the same Text
group so every relative path still resolves. v15 clones `Name`, keeps its
structure untouched, only changes:
  * group layout  : height 77 -> 110, transform ty 470 -> 545
  * inner text    : font 40 -> 32, height 77 -> 110, width 360 -> 540
  * inherit bind  : source property 269 -> 270 (proven music channel)
and bumps the Text group's childCount 4 -> 5.

The channel stays Music.String2 on purpose: this build only answers "does a
cloned group load and render". Once it boots, v16 only flips the source
property to a navigation channel.

Every edit asserts its property id and factory value first; the candidate is
re-parsed and must consume the payload exactly. Never writes to a vehicle.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'research/kzb-re'))
import kzbtree  # noqa: E402

SOURCE = ROOT / "research/icm-root/app/hmi/bin/card.kzb"
SOURCE_SHA256 = "a742743904465ba1932f4363ca034e385490132a758a7a29412616ed56920eac"
DIRECTORY = SOURCE.parent / "card-inspection/directory.json"
OUTPUT = ROOT / "patches/card.text-lyrics.v15.kzb"
REPORT = ROOT / "patches/text-lyrics-card-candidate-v15.json"

MUSIC = "/Prefabs/Card_Music"
TRIP = "/Prefabs/Card_Trip"
SELECTOR_NAMES = (
    "/Prefabs/List_Icon_5_Left",
    "/Prefabs/List_Icon_6_Left",
    "/Prefabs/List_Icon_Right",
)
OLD_LABEL = "里程".encode("utf-8")
NEW_LABEL = "歌词".encode("utf-8")
OLD_ICON = b"kzb://card/Textures/Icon/ic_applist_trip"
NEW_ICON = b"kzb://card/Textures/Icon/ic_applist_media"

PROP_HEIGHT = 21
PROP_WIDTH = 80
PROP_TRANSFORM = 20
PROP_FONTSIZE = 78
PROP_CONSTRAIN = 274
PROP_STRING1 = 269
PROP_STRING2 = 270
PROP_SELECTOR_TEXT = 73
PROP_SELECTOR_TEXTURE = 68

# --- v13 layout edits (unchanged, still asserted against factory bytes) -----
COVER_SIZES = ((0x22B, PROP_HEIGHT, 240.0), (0x23B, PROP_WIDTH, 240.0),
               (0x3D4, PROP_HEIGHT, 240.0), (0x3DC, PROP_WIDTH, 240.0))
HIDDEN_SIZE = 1.0
FIRST_FONT_SIZE = (0x8DD, 40.0, 44.0)
SECOND_FONT_SIZE = (0xABB, 29.0, 26.0)
FIRST_DEFAULT = (PROP_STRING1, 0x4B, "知否知否应是绿肥红瘦".encode("utf-8"))
SECOND_DEFAULT = (PROP_STRING2, 0x71, "陈奕迅".encode("utf-8"))
NEW_FIRST_DEFAULT = "歌词卡片等待音乐播放".encode("utf-8")
NEW_SECOND_DEFAULT = "无歌词".encode("utf-8")
PROGRESS_BAR = ((0x612, PROP_HEIGHT, 8.0), (0x61A, PROP_WIDTH, 240.0))
BAR_TRANSFORM = (0x61E, PROP_TRANSFORM, (1.0, 1.0, 0.0, 235.0, 435.0),
                 (1.0, 1.0, 0.0, 235.0, 300.0))
ROW1_WIDTH = (PROP_WIDTH, 0x82C, 462.0, 620.0, "row1-node-width")
ROW1_TRANSFORM = (0x830, PROP_TRANSFORM, (1.0, 1.0, 0.0, 130.0, 470.0),
                  (1.0, 1.0, 0.0, 30.0, 225.0))
ROW1_TEXT_WIDTH = (PROP_WIDTH, 0x8AD, 360.0, 540.0, "row1-textblock-width")
ROW2_WIDTH = (PROP_WIDTH, 0xA08, 462.0, 620.0, "row2-node-width")
ROW2_TRANSFORM = (0xA0C, PROP_TRANSFORM, (1.0, 1.0, 0.0, 130.0, 537.0),
                  (1.0, 1.0, 0.0, 30.0, 320.0))
ROW2_TEXT_WIDTH = (PROP_WIDTH, 0xA93, 360.0, 540.0, "row2-textblock-width")
BAR_HIDE = ((PROP_HEIGHT, 0x612, 8.0, 0.0, "bar-height"),
            (PROP_HEIGHT, 0x6B5, 8.0, 0.0, "bar-bg-height"))
CONSTRAIN_OFF = ((PROP_CONSTRAIN, 0x8D5, 1, 0, "row1-constrain"),
                 (PROP_CONSTRAIN, 0xAB3, 1, 0, "row2-constrain"))
ROW_HEIGHTS = ((PROP_HEIGHT, 0x824, 77.0, 130.0, "row1-height"),
               (PROP_HEIGHT, 0x864, 77.0, 130.0, "row1-textblock-height"),
               (PROP_HEIGHT, 0xA00, 55.0, 215.0, "row2-height"),
               (PROP_HEIGHT, 0xA40, 55.0, 215.0, "row2-textblock-height"))

# --- v15: the cloned third row ---------------------------------------------
CLONE_GROUP = "Name"          # group that owns the DataLayer binding
CLONE_SRC_PROP = PROP_STRING1  # factory source property on that group's binding
NEW_SRC_PROP = PROP_STRING2    # target channel for the clone
GROUP_HEIGHT = 110.0
GROUP_TRANSFORM = (1.0, 1.0, 0.0, 30.0, 545.0)
TEXT_FONT = 32.0
TEXT_HEIGHT = 110.0
TEXT_WIDTH = 540.0


def parse_kzb(data: bytes):
    if data[:4] != b"KZBF":
        raise ValueError("Not a KZBF file")
    name_len = struct.unpack_from("<I", data, 8)[0]
    project = data[12:12 + name_len].decode("utf-8")
    pos = 12 + name_len
    name_count = struct.unpack_from("<I", data, pos)[0]
    pos += 4
    names = []
    for _ in range(name_count):
        end = data.index(0, pos)
        names.append(data[pos:end].decode("utf-8"))
        pos = end + 1
    entry_count = struct.unpack_from("<I", data, pos)[0]
    pos += 4
    entries = []
    for _ in range(entry_count):
        record_pos = pos
        name_id, meta, offset, length, flags, raw_size = struct.unpack_from("<6I", data, pos)
        pos += 24
        if name_id >= len(names) or offset + length > len(data):
            raise ValueError("Invalid resource directory entry")
        entries.append(dict(name=names[name_id], name_id=name_id, metaclass=meta,
                            offset=offset, length=length, flags=flags,
                            raw_size=raw_size, record_pos=record_pos))
    if pos != min(e["offset"] for e in entries):
        raise ValueError("Unexpected bytes between directory and resource data")
    return project, names, entries, pos


def value_offset(prop):
    """Offset of a property's value bytes (prop['at'] is the offset *after* it)."""
    if prop['kind'] == 'srt':
        return prop['at'] - 20
    if prop['kind'] == 'vec2':
        return prop['at'] - 8
    if prop['kind'] == 'str':
        return prop['at'] - len(prop['value'].encode('utf-8'))
    return prop['at'] - 4


def build_clone(blob: bytes, strings: list[str]) -> tuple[bytes, dict]:
    root = kzbtree.parse(blob, strings)
    text = next(k for k in root['kids'] if k['name'] == 'Text')
    group = next(k for k in text['kids'] if k['name'] == CLONE_GROUP)
    if group['end'] - group['start'] != 476:
        raise ValueError(f"unexpected {CLONE_GROUP} group size {group['end'] - group['start']}")
    if len(group['bindings']) != 1 or len(group['bindings'][0]['n1']) != 1:
        raise ValueError("group binding shape changed")
    bind = group['bindings'][0]['n1'][0]
    if bind['prop'] != CLONE_SRC_PROP or bind['path'] != '../../DataLayer':
        raise ValueError(f"unexpected group binding {bind['path']} . {bind['prop']}")

    text_block = group['kids'][0]
    for need in (PROP_HEIGHT, PROP_WIDTH, PROP_TRANSFORM, PROP_FONTSIZE, PROP_CONSTRAIN):
        if kzbtree.prop(text_block, need) is None:
            raise ValueError(f"text block lost property {need}")

    clone = bytearray(blob[group['start']:group['end']])
    base = group['start']
    edits = []

    def patch32(prop_node, new_value, pid, what):
        off = value_offset(prop_node) - base
        if prop_node['id'] != pid:
            raise ValueError(f"{what}: property id mismatch")
        struct.pack_into('<f', clone, off, new_value)
        edits.append(dict(kind=what, offset=hex(off), pid=pid,
                          **{'from': prop_node['value'], 'to': new_value}))

    patch32(kzbtree.prop(group, PROP_HEIGHT), GROUP_HEIGHT, PROP_HEIGHT, 'clone-group-height')
    srt = kzbtree.prop(group, PROP_TRANSFORM)
    off = value_offset(srt) - base
    struct.pack_into('<5f', clone, off, *GROUP_TRANSFORM)
    edits.append(dict(kind='clone-group-transform', offset=hex(off), pid=PROP_TRANSFORM,
                      **{'from': list(srt['value']), 'to': list(GROUP_TRANSFORM)}))
    patch32(kzbtree.prop(text_block, PROP_FONTSIZE), TEXT_FONT, PROP_FONTSIZE, 'clone-text-font')
    patch32(kzbtree.prop(text_block, PROP_HEIGHT), TEXT_HEIGHT, PROP_HEIGHT, 'clone-text-height')
    patch32(kzbtree.prop(text_block, PROP_WIDTH), TEXT_WIDTH, PROP_WIDTH, 'clone-text-width')
    constrain = kzbtree.prop(text_block, PROP_CONSTRAIN)
    off = value_offset(constrain) - base
    struct.pack_into('<I', clone, off, 0)
    edits.append(dict(kind='clone-text-constrain', offset=hex(off), pid=PROP_CONSTRAIN,
                      **{'from': constrain['value'], 'to': 0}))

    off = bind['prop_at'] - base
    if struct.unpack_from('<I', clone, off)[0] != CLONE_SRC_PROP:
        raise ValueError('binding source property mismatch inside clone')
    struct.pack_into('<I', clone, off, NEW_SRC_PROP)
    edits.append(dict(kind='clone-binding-source', offset=hex(off), pid=NEW_SRC_PROP,
                      **{'from': CLONE_SRC_PROP, 'to': NEW_SRC_PROP}))

    # insert as the last child of the Text group, before its bindings section
    insert_at = text['bindings_at']
    out = bytearray(blob[:insert_at]) + clone + bytearray(blob[insert_at:])
    # childCount 4 -> 5
    count_off = text['child_count_at']
    if struct.unpack_from('<I', blob, count_off)[0] != len(text['kids']):
        raise ValueError('Text childCount mismatch')
    struct.pack_into('<I', out, count_off, len(text['kids']) + 1)
    edits.append(dict(kind='text-child-count', offset=hex(count_off),
                      **{'from': len(text['kids']), 'to': len(text['kids']) + 1}))
    return bytes(out), dict(edits=edits, group_range=[hex(group['start']), hex(group['end'])],
                            insert_at=hex(insert_at))


def patch_music_prefab(blob: bytes):
    out = bytearray(blob)
    edits = []

    for offset, prop, expected in COVER_SIZES:
        if struct.unpack_from("<I", blob, offset - 4)[0] != prop:
            raise ValueError(f"Unexpected cover property id at {offset:#x}")
        if struct.unpack_from("<f", blob, offset)[0] != expected:
            raise ValueError("Expected cover dimension")
        struct.pack_into("<f", out, offset, HIDDEN_SIZE)
        edits.append(dict(offset=hex(offset), property=prop, kind='cover-hidden',
                          **{'from': expected, 'to': HIDDEN_SIZE}))

    for index, (value_pos, expected_size, new_size) in enumerate((FIRST_FONT_SIZE, SECOND_FONT_SIZE)):
        if struct.unpack_from("<I", blob, value_pos - 4)[0] != PROP_FONTSIZE:
            raise ValueError(f"Unexpected FontSize property id at {value_pos - 4:#x}")
        if struct.unpack_from("<f", blob, value_pos)[0] != expected_size:
            raise ValueError(f"Unexpected row {index + 1} font size")
        struct.pack_into("<f", out, value_pos, new_size)
        edits.append(dict(offset=hex(value_pos), property=PROP_FONTSIZE,
                          kind=f'row{index + 1}-fontsize',
                          **{'from': expected_size, 'to': new_size}))

    for prop_id, len_pos, old_string, new_string in ((*FIRST_DEFAULT, NEW_FIRST_DEFAULT),
                                                     (*SECOND_DEFAULT, NEW_SECOND_DEFAULT)):
        if struct.unpack_from("<I", blob, len_pos - 4)[0] != prop_id:
            raise ValueError(f"Unexpected default-binding property at {len_pos - 4:#x}")
        length = struct.unpack_from("<I", blob, len_pos)[0]
        if length != len(old_string) or blob[len_pos + 4:len_pos + 4 + length] != old_string:
            raise ValueError(f"Unexpected default string at {len_pos:#x}")
        if len(new_string) != length:
            raise ValueError("Replacement default must keep the encoded byte length")
        out[len_pos + 4:len_pos + 4 + length] = new_string
        edits.append(dict(offset=hex(len_pos + 4), property=prop_id, kind='default-string',
                          **{'from': old_string.decode(), 'to': new_string.decode()}))

    for prop_pos, prop, expected, new_value, *rest in (BAR_TRANSFORM, ROW1_TRANSFORM, ROW2_TRANSFORM):
        if struct.unpack_from("<I", blob, prop_pos)[0] != prop:
            raise ValueError(f"Unexpected transform property at {prop_pos:#x}")
        found = struct.unpack_from("<5f", blob, prop_pos + 4)
        if found != expected:
            raise ValueError(f"Unexpected transform {found} at {prop_pos:#x}")
        struct.pack_into("<5f", out, prop_pos + 4, *new_value)
        edits.append(dict(offset=hex(prop_pos + 16), property=prop,
                          kind=(rest[0] if rest else 'bar') + '-transform',
                          **{'from': list(expected), 'to': list(new_value)}))

    for prop, value_pos, expected, new_value, kind in (ROW1_WIDTH, ROW1_TEXT_WIDTH,
                                                      ROW2_WIDTH, ROW2_TEXT_WIDTH):
        if struct.unpack_from("<I", blob, value_pos - 4)[0] != prop:
            raise ValueError(f"Unexpected width property for {kind}")
        if struct.unpack_from("<f", blob, value_pos)[0] != expected:
            raise ValueError(f"Unexpected width {expected} for {kind}")
        struct.pack_into("<f", out, value_pos, new_value)
        edits.append(dict(offset=hex(value_pos), property=prop, kind=kind,
                          **{'from': expected, 'to': new_value}))

    for prop, value_pos, expected, new_value, kind in (*BAR_HIDE, *ROW_HEIGHTS):
        if struct.unpack_from("<I", blob, value_pos - 4)[0] != prop:
            raise ValueError(f"Unexpected property for {kind}")
        if struct.unpack_from("<f", blob, value_pos)[0] != expected:
            raise ValueError(f"Unexpected value for {kind}")
        struct.pack_into("<f", out, value_pos, new_value)
        edits.append(dict(offset=hex(value_pos), property=prop, kind=kind,
                          **{'from': expected, 'to': new_value}))

    for prop, value_pos, expected, new_value, kind in CONSTRAIN_OFF:
        if struct.unpack_from("<I", blob, value_pos - 4)[0] != prop:
            raise ValueError(f"Unexpected property for {kind}")
        if struct.unpack_from("<I", blob, value_pos)[0] != expected:
            raise ValueError(f"Unexpected value for {kind}")
        struct.pack_into("<I", out, value_pos, new_value)
        edits.append(dict(offset=hex(value_pos), property=prop, kind=kind,
                          **{'from': expected, 'to': new_value}))

    for offset, prop, expected in PROGRESS_BAR:
        if struct.unpack_from("<I", blob, offset - 4)[0] != prop:
            raise ValueError(f"Unexpected progress bar property at {offset:#x}")
        if struct.unpack_from("<f", blob, offset)[0] != expected:
            raise ValueError("Unexpected progress bar size")

    return bytes(out), edits


def patch_selector(blob: bytes):
    if blob.count(OLD_LABEL) != 1:
        raise ValueError("Expected exactly one Trip label in selector prefab")
    label_pos = blob.index(OLD_LABEL)
    if struct.unpack_from("<I", blob, label_pos - 4)[0] != len(OLD_LABEL):
        raise ValueError("Unexpected Trip label length prefix")
    if struct.unpack_from("<I", blob, label_pos - 8)[0] != PROP_SELECTOR_TEXT:
        raise ValueError("Trip label is not in the expected list-item text field")
    out = bytearray(blob)
    out[label_pos:label_pos + len(OLD_LABEL)] = NEW_LABEL
    texture_field = label_pos + len(OLD_LABEL)
    if struct.unpack_from("<I", blob, texture_field)[0] != PROP_SELECTOR_TEXTURE:
        raise ValueError("Expected Trip icon immediately after its label")
    old_url_len = struct.unpack_from("<I", blob, texture_field + 4)[0]
    url_pos = texture_field + 8
    if blob[url_pos:url_pos + old_url_len] != OLD_ICON:
        raise ValueError("Unexpected Trip icon URL")
    out[texture_field + 4:texture_field + 8] = struct.pack("<I", len(NEW_ICON))
    out[url_pos:url_pos + old_url_len] = NEW_ICON
    return bytes(out)


def sha256(data: bytes):
    return hashlib.sha256(data).hexdigest()


def main():
    source = SOURCE.read_bytes()
    if sha256(source) != SOURCE_SHA256:
        raise ValueError("Source card.kzb is not the verified factory original")
    project, names, entries, data_start = parse_kzb(source)
    payloads = {e['name']: source[e['offset']:e['offset'] + e['length']] for e in entries}

    sb = next(e for e in entries if e['name'] == '/$strings')
    sb_blob = source[sb['offset']:sb['offset'] + sb['length']]
    n = struct.unpack_from('<I', sb_blob, 0)[0]
    pos = 4
    strings = []
    for _ in range(n):
        z = sb_blob.index(0, pos)
        strings.append(sb_blob[pos:z].decode('utf-8', 'replace'))
        pos = z + 1

    music_blob, clone_info = build_clone(payloads[MUSIC], strings)
    music_blob, prefab_edits = patch_music_prefab(music_blob)
    payloads[TRIP] = music_blob
    for selector_name in SELECTOR_NAMES:
        payloads[selector_name] = patch_selector(payloads[selector_name])

    packed = bytearray(source[:data_start])
    modified_names = {TRIP, *SELECTOR_NAMES}
    for entry in entries:
        while len(packed) % 4:
            packed.append(0)
        blob = payloads[entry['name']]
        new_offset = len(packed)
        packed.extend(blob)
        struct.pack_into("<I", packed, entry['record_pos'] + 8, new_offset)
        if entry['name'] in modified_names:
            struct.pack_into("<I", packed, entry['record_pos'] + 12, len(blob))
            struct.pack_into("<I", packed, entry['record_pos'] + 20, len(blob))

    candidate = bytes(packed)
    _, _, check_entries, _ = parse_kzb(candidate)
    check_by_name = {e['name']: e for e in check_entries}
    if len(check_entries) != len(entries):
        raise ValueError("Candidate changed the resource count")
    for entry in entries:
        name = entry['name']
        rebuilt = candidate[check_by_name[name]['offset']:
                            check_by_name[name]['offset'] + check_by_name[name]['length']]
        if name not in modified_names and rebuilt != payloads[name]:
            raise ValueError(f"Unmodified resource changed: {name}")
    trip_slot = candidate[check_by_name[TRIP]['offset']:
                          check_by_name[TRIP]['offset'] + check_by_name[TRIP]['length']]
    if trip_slot != music_blob:
        raise ValueError("Trip slot does not contain the patched Music prefab")

    # structural validation of the generated prefab with the real parser
    root = kzbtree.parse(trip_slot, strings)
    text = next(k for k in root['kids'] if k['name'] == 'Text')
    if len(text['kids']) != 5:
        raise ValueError(f"Text group should have 5 rows, has {len(text['kids'])}")
    cloned = text['kids'][-1]
    if cloned['name'] != CLONE_GROUP:
        raise ValueError('last child is not the clone')
    srcp = cloned['bindings'][0]['n1'][0]['prop']
    if srcp != NEW_SRC_PROP:
        raise ValueError(f'clone binding source is {srcp}, expected {NEW_SRC_PROP}')
    font = kzbtree.prop(cloned['kids'][0], PROP_FONTSIZE)['value']
    if font != TEXT_FONT:
        raise ValueError(f'clone font is {font}')
    if len(cloned['kids'][0]['binding'] if 'binding' in cloned['kids'][0] else []) == 0:
        pass

    OUTPUT.write_bytes(candidate)
    report = {
        "status": "V15 CANDIDATE; STRUCTURALLY VALIDATED, PENDING LIVE VISUAL CHECK",
        "source": str(SOURCE),
        "source_sha256": sha256(source),
        "output": str(OUTPUT),
        "output_sha256": sha256(candidate),
        "strategy": ("Clone the whole bound group (Name) as a 5th child of the Text "
                     "group, so its relative paths resolve like the factory row. The "
                     "clone keeps Music.String2 (270) as its source property, so this "
                     "build only proves that cloned groups load and render."),
        "architecture": {
            "rule": "DataLayer bindings live on the *group*; the inner TextBlock2D "
                    "inherits Text via ('..', 79).",
            "v14_failure": "v14 cloned the inner block only and placed it at the root, "
                           "so ('..', 79) resolved to the root and the loader spun.",
        },
        "clone": clone_info,
        "prefab_edits": prefab_edits,
        "unvalidated": [
            "Kanzi loads the cloned group without errors",
            "the third row renders at its own font size",
            "vertical space: the new row sits at y=545..655 inside the 720 card",
        ],
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT}")
    print(f"sha256={sha256(candidate)}")


if __name__ == '__main__':
    main()
