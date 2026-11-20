"""Build v19: four dedicated lyric channels fed by an injected meter library.

v19 keeps the v18 layout but stops using the music and navigation text
channels. It appends four names to the KZB string dictionary

    Card.Lyrics.Row1 .. Card.Lyrics.Row4

declares them on the Card_Music DataLayer node (reusing the four existing
string-typed property ids 178-181) and rebinds all four rows:

    row1 (Name, Bold 44)      -> 178 <- Card.Lyrics.Row1
    row2 (Singer, Medium 30)  -> 179 <- Card.Lyrics.Row2
    row3 (Singer clone 26)    -> 180 <- Card.Lyrics.Row3
    row4 (Singer clone 22)    -> 181 <- Card.Lyrics.Row4

The values are written by `/data/liblyrics_inject.so`, an LD_PRELOAD library
inside ECluster that polls /tmp/lyrics-live.txt and calls the engine's own
std::string ctor + ModelData::addValue + updateKanzi. No ICM property, shared
memory or navigation channel is used at runtime.

The v18 visual fixes remain: clones are Singer (Medium, opacity 0.6), every
group is 620 px wide (centred text at x=340), and the native play/pause icon
is hidden with Node.Visible=0.


v17 is live and functionally correct, but the screenshots show three layout
problems that this build fixes:

1. Rows 3/4 were cloned from `Name` without touching the group width, so they
   stayed 462 wide while rows 1/2 were widened to 620 in v13. The text blocks
   are centred (HorizontalAlignment=2) inside the group, so rows 3/4 rendered
   ~80 px left of the headline. v18 sets every cloned group to width 620 with
   tx=30, the same geometry as rows 1/2.
2. Rows 3/4 were cloned from `Name` (Xpeng-Bold, opacity 1.0) while the row 2
   `Singer` group is Xpeng-Medium at opacity 0.6, so the farther lines looked
   heavier/brighter than the nearer one. v18 clones `Singer` (470 B) for rows
   3/4, giving one consistent "upcoming" style: Medium, 0.6 opacity, only the
   font size cascades 30 -> 26 -> 22.
3. The native play/pause `Image` node (0x4f2, texture `card_music_pause`) sits
   where the album cover used to be and floated over row 2. v18 adds
   Node.Visible (115)=0 to that node.

The DataLayer declarations from v17 (178/181) are kept unchanged; the nav
parser still writes Distance <- segmentRemainDistDisplay and
RoadName <- nextRouteName. Every edit asserts its property id and factory
value first; the candidate is re-parsed and must consume the payload exactly.
Never writes to a vehicle.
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
OUTPUT = ROOT / "patches/card.text-lyrics.v19.kzb"
REPORT = ROOT / "patches/text-lyrics-card-candidate-v19.json"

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
SECOND_FONT_SIZE = (0xABB, 29.0, 30.0)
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
                  (1.0, 1.0, 0.0, 30.0, 355.0))
ROW2_TEXT_WIDTH = (PROP_WIDTH, 0xA93, 360.0, 540.0, "row2-textblock-width")
BAR_HIDE = ((PROP_HEIGHT, 0x612, 8.0, 0.0, "bar-height"),
            (PROP_HEIGHT, 0x6B5, 8.0, 0.0, "bar-bg-height"))
CONSTRAIN_OFF = ((PROP_CONSTRAIN, 0x8D5, 1, 0, "row1-constrain"),
                 (PROP_CONSTRAIN, 0xAB3, 1, 0, "row2-constrain"))
ROW_HEIGHTS = ((PROP_HEIGHT, 0x824, 77.0, 130.0, "row1-height"),
               (PROP_HEIGHT, 0x864, 77.0, 130.0, "row1-textblock-height"),
               (PROP_HEIGHT, 0xA00, 55.0, 55.0, "row2-height"),
               (PROP_HEIGHT, 0xA40, 55.0, 55.0, "row2-textblock-height"))

# --- v19: four dedicated lyric channels, injected by liblyrics_inject.so ---
# The rows no longer bind to Music.String1/2 or Navigation.*. Four brand-new
# channel names are appended to /$strings and declared on the DataLayer node;
# the target property ids reuse the four string-typed navigation ids (178-181)
# because those ids already exist in the KZB property dictionary. The value
# comes from an LD_PRELOAD library inside ECluster, not from the ICM transport.
LYRIC_CHANNELS = (
    (178, "Card.Lyrics.Row1"),
    (179, "Card.Lyrics.Row2"),
    (180, "Card.Lyrics.Row3"),
    (181, "Card.Lyrics.Row4"),
)
PROP_LYRIC_1, PROP_LYRIC_2, PROP_LYRIC_3, PROP_LYRIC_4 = (c[0] for c in LYRIC_CHANNELS)
ROW1_SOURCE = PROP_LYRIC_1      # original Name group, 44 px
ROW2_SOURCE = PROP_LYRIC_2      # original Singer group, 30 px

# --- v18 style: cascade rows cloned from Singer (Medium + 0.6 opacity) ----
CLONE_GROUP = "Singer"
CLONE_SRC_PROP = PROP_STRING2
CLONE_GROUP_SIZE = 470
# (source property, font size, group height, transform ty, description)
CLONE_ROWS = (
    (PROP_LYRIC_3, 26.0, 55.0, 415.0, "row3-lyrics"),
    (PROP_LYRIC_4, 22.0, 150.0, 470.0, "row4-lyrics"),
)
TEXT_WIDTH = 540.0
GROUP_WIDTH = 620.0
GROUP_TX = 30.0
PROP_VISIBLE = 115
PLAY_ICON_TEXTURE = "card_music_pause"

# Declarations cloned from the factory `269 <- "Card.Music.String1"` record.
DECL_TEMPLATE_PROP = PROP_STRING1
DECL_TEMPLATE_CHANNEL = "Card.Music.String1"
DECL_SIZE = 76
DECL_TARGET_OFF = 0
DECL_CHANNEL_OFF = 24


def add_datalayer_declarations(blob: bytes, strings: list[str]):
    """Append the four lyric-channel declarations to the DataLayer node."""
    root = kzbtree.parse(blob, strings)
    datalayer = next(k for k in root['kids'] if k['name'] == 'DataLayer')
    proto = next(b for b in datalayer['bindings']
                 if b['target'] == DECL_TEMPLATE_PROP and not b['n1'])
    if proto['n2'] != [DECL_TEMPLATE_CHANNEL]:
        raise ValueError(f"unexpected DataLayer declaration {proto['n2']}")
    record = blob[proto['start']:proto['end']]
    if len(record) != DECL_SIZE:
        raise ValueError(f"declaration record is {len(record)} bytes, expected {DECL_SIZE}")
    existing = {b['target'] for b in datalayer['bindings']}
    additions = bytearray()
    edits = []
    for target, channel in LYRIC_CHANNELS:
        if target in existing:
            raise ValueError(f"DataLayer already declares property {target}")
        if channel not in strings:
            raise ValueError(f"channel {channel!r} is not in the string dictionary")
        clone = bytearray(record)
        struct.pack_into('<I', clone, DECL_TARGET_OFF, target)
        struct.pack_into('<I', clone, DECL_CHANNEL_OFF, strings.index(channel))
        additions += clone
        edits.append(dict(kind='datalayer-declaration', property=target,
                          channel=channel, size=len(clone)))
    out = bytearray(blob)
    insert_at = datalayer['objects_at']
    out[insert_at:insert_at] = additions
    count_at = datalayer['bindings_at']
    count = struct.unpack_from('<I', blob, count_at)[0]
    if count != len(datalayer['bindings']):
        raise ValueError('DataLayer binding count mismatch')
    struct.pack_into('<I', out, count_at, count + len(LYRIC_CHANNELS))
    # the DataLayer node grows inside the prefab; re-parse to prove it is exact
    check = kzbtree.parse(bytes(out), strings)
    check_dl = next(k for k in check['kids'] if k['name'] == 'DataLayer')
    for target, channel in LYRIC_CHANNELS:
        got = next(b for b in check_dl['bindings'] if b['target'] == target)
        if got['n2'] != [channel] or got['n1']:
            raise ValueError(f'declaration {target} did not round-trip')
    meta = dict(insert_at=hex(insert_at), count_from=count,
                count_to=count + len(LYRIC_CHANNELS), records=edits,
                declarations={t: c for t, c in LYRIC_CHANNELS})
    return bytes(out), meta


def hide_play_icon(blob: bytes, strings: list[str]):
    """Set Node.Visible=0 on the native play/pause Image node.

    The node has a texture propbind (124='card_music_pause') and a single SRT
    property. It has no Visible property in the factory prefab, so one u32
    record is appended to its property bag.
    """
    root = kzbtree.parse(blob, strings)
    icon = None
    for top in root['kids']:
        for kid in top['kids']:
            if any(pb['target'] == 124 and pb['value'] == PLAY_ICON_TEXTURE
                   for pb in kid['propbinds']):
                icon = kid
                break
        if icon is not None:
            break
    if icon is None:
        raise ValueError("play/pause icon node not found")
    if any(p['id'] == PROP_VISIBLE for p in icon['props']):
        raise ValueError("play icon already has a Visible property")
    if not icon['props']:
        raise ValueError("play icon property bag is empty")
    count_at = icon['start'] + 12
    if struct.unpack_from('<I', blob, count_at)[0] != len(icon['props']):
        raise ValueError("play icon property count mismatch")
    insert_at = icon['props'][-1]['at']
    out = bytearray(blob)
    out[insert_at:insert_at] = struct.pack('<II', PROP_VISIBLE, 0)
    struct.pack_into('<I', out, count_at, len(icon['props']) + 1)
    check = kzbtree.parse(bytes(out), strings)
    found = None
    for top in check['kids']:
        for kid in top['kids']:
            if any(pb['target'] == 124 and pb['value'] == PLAY_ICON_TEXTURE
                   for pb in kid['propbinds']):
                found = kid
    if found is None or not any(p['id'] == PROP_VISIBLE and p['value'] == 0
                                for p in found['props']):
        raise ValueError("play icon Visible=0 did not round-trip")
    return bytes(out), dict(node='play/pause Image', insert_at=hex(insert_at),
                            property=PROP_VISIBLE, value=0,
                            count_from=len(icon['props']),
                            count_to=len(icon['props']) + 1)


def rebind_original_rows(blob: bytes, strings: list[str]):
    """Point the factory Name/Singer groups at the two new lyric channels."""
    root = kzbtree.parse(blob, strings)
    text = next(k for k in root['kids'] if k['name'] == 'Text')
    wanted = (('Name', PROP_STRING1, ROW1_SOURCE),
              ('Singer', PROP_STRING2, ROW2_SOURCE))
    patches = []
    for name, old_prop, new_prop in wanted:
        group = next(k for k in text['kids'] if k['name'] == name)
        if len(group['bindings']) != 1 or len(group['bindings'][0]['n1']) != 1:
            raise ValueError(f"{name}: binding shape changed")
        binding = group['bindings'][0]['n1'][0]
        if binding['prop'] != old_prop or binding['path'] != '../../DataLayer':
            raise ValueError(f"{name}: unexpected binding {binding['path']} . {binding['prop']}")
        patches.append((name, binding['prop_at'], old_prop, new_prop))
    out = bytearray(blob)
    for name, at, old_prop, new_prop in patches:
        if struct.unpack_from('<I', out, at)[0] != old_prop:
            raise ValueError(f"{name}: property changed before patch")
        struct.pack_into('<I', out, at, new_prop)
    check = kzbtree.parse(bytes(out), strings)
    check_text = next(k for k in check['kids'] if k['name'] == 'Text')
    for name, _, _, new_prop in patches:
        group = next(k for k in check_text['kids'] if k['name'] == name)
        got = group['bindings'][0]['n1'][0]['prop']
        if got != new_prop:
            raise ValueError(f"{name}: rebind did not round-trip ({got} != {new_prop})")
    return bytes(out), dict(rows=[dict(row=name, offset=hex(at), **{'from': old, 'to': new})
                                  for name, at, old, new in patches])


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


def build_clones(blob: bytes, strings: list[str]) -> tuple[bytes, dict]:
    root = kzbtree.parse(blob, strings)
    text = next(k for k in root['kids'] if k['name'] == 'Text')
    group = next(k for k in text['kids'] if k['name'] == CLONE_GROUP)
    if group['end'] - group['start'] != CLONE_GROUP_SIZE:
        raise ValueError(f"unexpected {CLONE_GROUP} group size")
    if len(group['bindings']) != 1 or len(group['bindings'][0]['n1']) != 1:
        raise ValueError("group binding shape changed")
    bind = group['bindings'][0]['n1'][0]
    if bind['prop'] != CLONE_SRC_PROP or bind['path'] != '../../DataLayer':
        raise ValueError(f"unexpected group binding {bind['path']} . {bind['prop']}")
    text_block = group['kids'][0]
    base = group['start']
    template = blob[group['start']:group['end']]

    rows = []
    built = bytearray()
    for src_prop, font, height, ty, label in CLONE_ROWS:
        clone = bytearray(template)
        edits = []

        def patch32(prop_node, new_value, pid, what):
            off = value_offset(prop_node) - base
            if prop_node['id'] != pid:
                raise ValueError(f"{what}: property id mismatch")
            struct.pack_into('<f', clone, off, new_value)
            edits.append(dict(kind=what, offset=hex(off), pid=pid,
                              **{'from': prop_node['value'], 'to': new_value}))

        patch32(kzbtree.prop(group, PROP_HEIGHT), height, PROP_HEIGHT, label + '-group-height')
        # v18: give the clone the same 620-px box as rows 1/2 so the centred
        # text block lands on the same vertical axis (v17 left it at 462).
        patch32(kzbtree.prop(group, PROP_WIDTH), GROUP_WIDTH, PROP_WIDTH, label + '-group-width')
        srt = kzbtree.prop(group, PROP_TRANSFORM)
        transform = (1.0, 1.0, 0.0, GROUP_TX, ty)
        off = value_offset(srt) - base
        struct.pack_into('<5f', clone, off, *transform)
        edits.append(dict(kind=label + '-group-transform', offset=hex(off), pid=PROP_TRANSFORM,
                          **{'from': list(srt['value']), 'to': list(transform)}))
        patch32(kzbtree.prop(text_block, PROP_FONTSIZE), font, PROP_FONTSIZE, label + '-font')
        patch32(kzbtree.prop(text_block, PROP_HEIGHT), height, PROP_HEIGHT, label + '-text-height')
        patch32(kzbtree.prop(text_block, PROP_WIDTH), TEXT_WIDTH, PROP_WIDTH, label + '-text-width')
        constrain = kzbtree.prop(text_block, PROP_CONSTRAIN)
        off = value_offset(constrain) - base
        struct.pack_into('<I', clone, off, 0)
        edits.append(dict(kind=label + '-constrain', offset=hex(off), pid=PROP_CONSTRAIN,
                          **{'from': constrain['value'], 'to': 0}))
        off = bind['prop_at'] - base
        if struct.unpack_from('<I', clone, off)[0] != CLONE_SRC_PROP:
            raise ValueError('binding source property mismatch inside clone')
        struct.pack_into('<I', clone, off, src_prop)
        edits.append(dict(kind=label + '-binding-source', offset=hex(off), pid=src_prop,
                          **{'from': CLONE_SRC_PROP, 'to': src_prop}))
        built += bytes(clone)
        rows.append(dict(label=label, source_property=src_prop, font_size=font,
                         height=height, ty=ty, edits=edits))

    insert_at = text['bindings_at']
    out = bytearray(blob[:insert_at]) + built + bytearray(blob[insert_at:])
    count_off = text['child_count_at']
    if struct.unpack_from('<I', blob, count_off)[0] != len(text['kids']):
        raise ValueError('Text childCount mismatch')
    struct.pack_into('<I', out, count_off, len(text['kids']) + len(CLONE_ROWS))
    rows_meta = dict(rows=rows, insert_at=hex(insert_at),
                     group_range=[hex(group['start']), hex(group['end'])],
                     child_count=dict(**{'from': len(text['kids']),
                                         'to': len(text['kids']) + len(CLONE_ROWS)}))
    return bytes(out), rows_meta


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
    if pos != len(sb_blob):
        raise ValueError("unexpected trailing bytes in /$strings")

    # v19: append the four new channel names to the string dictionary. The
    # dictionary is append-only, so every existing string index stays valid.
    new_channels = [channel for _, channel in LYRIC_CHANNELS]
    for channel in new_channels:
        if channel in strings:
            raise ValueError(f"channel {channel!r} already in the dictionary")
    strings += new_channels
    new_sb = bytearray(sb_blob)
    struct.pack_into('<I', new_sb, 0, len(strings))
    for channel in new_channels:
        new_sb += channel.encode('utf-8') + b'\0'
    payloads['/$strings'] = bytes(new_sb)

    music_blob, clone_info = build_clones(payloads[MUSIC], strings)
    music_blob, rebind_info = rebind_original_rows(music_blob, strings)
    music_blob, prefab_edits = patch_music_prefab(music_blob)
    music_blob, datalayer_info = add_datalayer_declarations(music_blob, strings)
    music_blob, icon_info = hide_play_icon(music_blob, strings)
    payloads[TRIP] = music_blob
    for selector_name in SELECTOR_NAMES:
        payloads[selector_name] = patch_selector(payloads[selector_name])

    packed = bytearray(source[:data_start])
    modified_names = {TRIP, *SELECTOR_NAMES, '/$strings'}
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
    expected_rows = 4 + len(CLONE_ROWS)
    if len(text['kids']) != expected_rows:
        raise ValueError(f"Text group should have {expected_rows} rows, has {len(text['kids'])}")
    for clone_meta, kid in zip(CLONE_ROWS, text['kids'][-len(CLONE_ROWS):]):
        src_prop, font, height, ty, label = clone_meta
        if kid['name'] != CLONE_GROUP:
            raise ValueError('cloned child is not a group')
        got_src = kid['bindings'][0]['n1'][0]['prop']
        if got_src != src_prop:
            raise ValueError(f'{label}: binding source {got_src} != {src_prop}')
        got_font = kzbtree.prop(kid['kids'][0], PROP_FONTSIZE)['value']
        if got_font != font:
            raise ValueError(f'{label}: font {got_font} != {font}')
        got_t = kzbtree.prop(kid, PROP_TRANSFORM)['value']
        if got_t[4] != ty:
            raise ValueError(f'{label}: ty {got_t[4]} != {ty}')
        got_w = kzbtree.prop(kid, PROP_WIDTH)['value']
        if got_w != GROUP_WIDTH:
            raise ValueError(f'{label}: width {got_w} != {GROUP_WIDTH}')
        got_opacity = [p['value'] for p in kid['kids'][0]['props'] if p['id'] == 22]
        if len(got_opacity) != 1 or abs(got_opacity[0] - 0.6) > 0.001:
            raise ValueError(f'{label}: expected Singer opacity 0.6, got {got_opacity}')

    # v19: all four rows and the four DataLayer declarations must line up.
    row_sources = []
    for name in ('Name', 'Singer'):
        group = next(k for k in text['kids'] if k['name'] == name)
        row_sources.append(group['bindings'][0]['n1'][0]['prop'])
    row_sources += [k['bindings'][0]['n1'][0]['prop'] for k in text['kids'][-2:]]
    if row_sources != [178, 179, 180, 181]:
        raise ValueError(f"row binding sources are {row_sources}, expected 178-181")
    datalayer = next(k for k in root['kids'] if k['name'] == 'DataLayer')
    declared = {b['target']: b['n2'] for b in datalayer['bindings'] if not b['n1']}
    for target, channel in LYRIC_CHANNELS:
        if declared.get(target) != [channel]:
            raise ValueError(f"DataLayer {target} declares {declared.get(target)}, expected {channel}")
    check_sb = candidate[check_by_name['/$strings']['offset']:
                         check_by_name['/$strings']['offset'] + check_by_name['/$strings']['length']]
    if struct.unpack_from('<I', check_sb, 0)[0] != len(strings):
        raise ValueError("string dictionary count mismatch")
    for channel in new_channels:
        if channel.encode('utf-8') + b'\0' not in check_sb:
            raise ValueError(f"channel {channel!r} missing from /$strings")

    OUTPUT.write_bytes(candidate)
    report = {
        "status": "V19 CANDIDATE; FOUR DEDICATED CHANNELS, PENDING LIVE CHECK",
        "source": str(SOURCE),
        "source_sha256": sha256(source),
        "output": str(OUTPUT),
        "output_sha256": sha256(candidate),
        "strategy": ("Four dedicated lyric channels (Card.Lyrics.Row1..4) appended "
                     "to /$strings and declared on the DataLayer node; the injected "
                     "meter library writes them and all four rows bind to them. Music "
                     "and navigation text channels are no longer touched."),
        "architecture": {
            "rule": "DataLayer bindings live on the *group*; the inner TextBlock2D "
                    "inherits Text via ('..', 79).",
            "v14_failure": "v14 cloned the inner block only and placed it at the root, "
                           "so ('..', 79) resolved to the root and the loader spun.",
            "v16_gap": "the DataLayer node only declared 269/270/271/272/280; without "
                       "a 178/181 declaration the nav addValue writes never reach the "
                       "local properties the cloned groups bind to.",
            "v17_visual_gap": "clones kept the 462-px group width (text centre 80 px "
                              "left of the headline) and Name's Bold/1.0 style, so the "
                              "farther rows looked brighter than row 2.",
        },
        "clone": clone_info,
        "rebind": rebind_info,
        "prefab_edits": prefab_edits,
        "datalayer": datalayer_info,
        "play_icon": icon_info,
        "lyric_channels": {str(i): c for i, c in LYRIC_CHANNELS},
        "style": {
            "row1": "Name / Xpeng-Bold / 44 px / opacity 1.0",
            "row2": "Singer / Xpeng-Medium / 30 px / opacity 0.6",
            "row3": "Singer clone / Xpeng-Medium / 26 px / opacity 0.6",
            "row4": "Singer clone / Xpeng-Medium / 22 px / opacity 0.6 (multi-line)",
            "group_width": GROUP_WIDTH,
            "text_width": TEXT_WIDTH,
            "text_centre_x": GROUP_TX + (GROUP_WIDTH - TEXT_WIDTH) / 2 + TEXT_WIDTH / 2,
        },
        "runtime_writer": "/data/liblyrics_inject.so polls /tmp/lyrics-live.txt",
        "unvalidated": [
            "Kanzi accepts the four appended string-dictionary entries",
            "the injected library reaches all four channels after boot",
            "music and navigation text remain untouched while lyrics run",
            "the v18 visual layout is unchanged",
        ],
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT}")
    print(f"sha256={sha256(candidate)}")


if __name__ == '__main__':
    main()
