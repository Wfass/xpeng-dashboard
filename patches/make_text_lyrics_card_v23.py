"""Build v23: left-aligned single-line rows over the cover backdrop.

User feedback on v22 live: rows needed uniform left-aligned single lines
(the worker stopped stacking lines), and wrapped multi-line rows could spill
past the disc. v23 keeps the v22 cover geometry but relayouts the four rows:

- every row's text block is left-aligned inside a 470-px box starting at
  card x=150 (Node.HorizontalAlignment 2 -> 0, to be confirmed live),
- rows step evenly below the headline: text-centre cadence 255 / 356 / 435 /
  506, each box tall enough for at most two wrapped lines,
- the worker sends exactly one LRC line per channel and only resends album
  art on track change (5-second PNG keepalive dropped).

v22 lineage: v21 cover backdrop, repositioned with factory geometry.

Everything from v19 is kept (dedicated Card.Lyrics.Row1..4 channels, clones,
centred 620-px rows, injected meter writer). v22 only changes the cover layer:

- the factory `inImage`/`InImage` pair (the music card's real cover art, inner
  image bound to `##Template`.117 = MusicTexture, the PNG the worker already
  sends in the native music message) is restored from the v13 1-px hidden
  state to a 460-px image centred on the lyric block at (340, 380);
- `InImage` gets an explicit anchor (0.5, 0.5) so the geometry is
  deterministic, and Opacity (22) = 0.35 so the four text rows stay readable;
- the `inImage` *group* currently makes the cover appear/disappear through
  `Visible(115) <- ../../DataLayer.146` (the native ImageState). For a lyrics
  backdrop that gate is wrong, so its single binding record is deleted and the
  group gets a static `Visible(115) = 1`;
- the sibling `DefaltCover` plate mirrors the group's Visible through a
  binding on its own (`115 <- ../inImage.Visible`), so that binding record is
  deleted and the plate gets a static `Visible(115) = 0`;
- the factory circular "唱片mask" + Map Mask Material Brush stay untouched, so
  the backdrop renders as a soft vinyl disc behind the text (factory shader,
  zero material risk);
- `NoneAlbum/Album` (already Visible=0 at 1 px) is untouched.

The Image group precedes Text in the prefab, so the cover lands behind the
lyric rows automatically.

Every edit asserts its property id and factory value first; the candidate is
re-parsed with kzbtree and must consume the payload exactly.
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
OUTPUT = ROOT / "patches/card.text-lyrics.v23.kzb"
REPORT = ROOT / "patches/text-lyrics-card-candidate-v23.json"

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
PROP_VISIBLE = 115
PROP_OPACITY = 22
PROP_ANCHOR = 123

# v22: only the dead NoneAlbum/Album copy stays at 1 px; InImage is restored.
COVER_SIZES = ((0x22B, PROP_HEIGHT, 240.0), (0x23B, PROP_WIDTH, 240.0))
HIDDEN_SIZE = 1.0

# --- v22 cover background geometry ------------------------------------------
# v21 live (meter-v21-user.png): the 460-px quad rendered with its *top-left*
# at srt (1:1 scale; the appended vec2(123) anchor is ignored), so (340,380)
# hung the cover off the card's bottom-right corner. Reverse-engineered from
# screenshots: card origin = screen (1200, 0); the factory cover+play-icon pair
# shares one srt and the glyph sits at disc centre + (-36, +43). To centre the
# disc on the lyric axis (screen x 1540, row-block centre y ~385) the shared
# srt must be (340-230, 385-230) = (110, 155).
COVER_SIZE = 460.0
COVER_SRT = (110.0, 155.0)
COVER_OPACITY = 0.35
COVER_IMAGE = 'inImage'
COVER_INNER = 'InImage'
DEFAULT_PLATE = 'DefaltCover'
COVER_GATE_PROP = 146  # DataLayer ImageState the factory gated the cover on

FIRST_FONT_SIZE = (0x8DD, 40.0, 34.0)
SECOND_FONT_SIZE = (0xABB, 29.0, 30.0)
FIRST_DEFAULT = (PROP_STRING1, 0x4B, "知否知否应是绿肥红瘦".encode("utf-8"))
SECOND_DEFAULT = (PROP_STRING2, 0x71, "陈奕迅".encode("utf-8"))
NEW_FIRST_DEFAULT = "歌词卡片等待音乐播放".encode("utf-8")
NEW_SECOND_DEFAULT = "无歌词".encode("utf-8")
PROGRESS_BAR = ((0x612, PROP_HEIGHT, 8.0), (0x61A, PROP_WIDTH, 240.0))
BAR_TRANSFORM = (0x61E, PROP_TRANSFORM, (1.0, 1.0, 0.0, 235.0, 435.0),
                 (1.0, 1.0, 0.0, 235.0, 300.0))
ROW1_WIDTH = (PROP_WIDTH, 0x82C, 462.0, 470.0, "row1-node-width")
ROW1_TRANSFORM = (0x830, PROP_TRANSFORM, (1.0, 1.0, 0.0, 130.0, 470.0),
                  (1.0, 1.0, 0.0, 150.0, 205.0))
ROW1_TEXT_WIDTH = (PROP_WIDTH, 0x8AD, 360.0, 400.0, "row1-textblock-width")
ROW2_WIDTH = (PROP_WIDTH, 0xA08, 462.0, 470.0, "row2-node-width")
ROW2_TRANSFORM = (0xA0C, PROP_TRANSFORM, (1.0, 1.0, 0.0, 130.0, 537.0),
                  (1.0, 1.0, 0.0, 150.0, 304.0))
ROW2_TEXT_WIDTH = (PROP_WIDTH, 0xA93, 360.0, 400.0, "row2-textblock-width")
BAR_HIDE = ((PROP_HEIGHT, 0x612, 8.0, 0.0, "bar-height"),
            (PROP_HEIGHT, 0x6B5, 8.0, 0.0, "bar-bg-height"))
CONSTRAIN_OFF = ((PROP_CONSTRAIN, 0x8D5, 1, 0, "row1-constrain"),
                 (PROP_CONSTRAIN, 0xAB3, 1, 0, "row2-constrain"))
ROW_HEIGHTS = ((PROP_HEIGHT, 0x824, 77.0, 110.0, "row1-height"),
               (PROP_HEIGHT, 0x864, 77.0, 110.0, "row1-textblock-height"),
               (PROP_HEIGHT, 0xA00, 55.0, 76.0, "row2-height"),
               (PROP_HEIGHT, 0xA40, 55.0, 76.0, "row2-textblock-height"))

# --- v19: four dedicated lyric channels, injected by liblyrics_inject.so ---
LYRIC_CHANNELS = (
    (178, "Card.Lyrics.Row1"),
    (179, "Card.Lyrics.Row2"),
    (180, "Card.Lyrics.Row3"),
    (181, "Card.Lyrics.Row4"),
)
PROP_LYRIC_1, PROP_LYRIC_2, PROP_LYRIC_3, PROP_LYRIC_4 = (c[0] for c in LYRIC_CHANNELS)
ROW1_SOURCE = PROP_LYRIC_1
ROW2_SOURCE = PROP_LYRIC_2

# --- v18 style: cascade rows cloned from Singer (Medium + 0.6 opacity) ----
CLONE_GROUP = "Singer"
CLONE_SRC_PROP = PROP_STRING2
CLONE_GROUP_SIZE = 470
CLONE_ROWS = (
    (PROP_LYRIC_3, 27.0, 70.0, 389.0, "row3-lyrics"),
    (PROP_LYRIC_4, 24.0, 64.0, 474.0, "row4-lyrics"),
)
TEXT_WIDTH = 400.0
GROUP_WIDTH = 470.0
GROUP_TX = 150.0
PROP_H_ALIGN = 263
PLAY_ICON_TEXTURE = "card_music_pause"

DECL_TEMPLATE_PROP = PROP_STRING1
DECL_TEMPLATE_CHANNEL = "Card.Music.String1"
DECL_SIZE = 76
DECL_TARGET_OFF = 0
DECL_CHANNEL_OFF = 24


def value_offset(prop):
    """Offset of a property's value bytes (prop['at'] is the offset *after* it)."""
    if prop['kind'] == 'srt':
        return prop['at'] - 20
    if prop['kind'] == 'vec2':
        return prop['at'] - 8
    if prop['kind'] == 'str':
        return prop['at'] - len(prop['value'].encode('utf-8'))
    return prop['at'] - 4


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
    """Set Node.Visible=0 on the native play/pause Image node (as in v18)."""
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


def left_align_rows(blob: bytes, strings: list[str]):
    """Left-align the four lyric text blocks.

    v23 first try: flipping the blocks' Node.HorizontalAlignment(263) 2->0
    moved the *block* to the group's left edge, but the glyphs stayed centred
    inside it - Kanzi centers text with TextBlockConcept.TextHorizontalAlignment
    (277), which the factory blocks do not carry at all (engine default
    center). So: set 263=0 and append 277=0 to each text block.
    """
    PROP_TEXT_H_ALIGN = 277
    root = kzbtree.parse(blob, strings)
    text = next(k for k in root['kids'] if k['name'] == 'Text')
    inplace = []

    splices = []  # (unused, kept for splice ordering helper parity)
    for i, kid in enumerate(text['kids']):
        if kid['name'] not in ('Name', 'Singer'):
            continue
        block = kid['kids'][0]
        p = kzbtree.prop(block, PROP_H_ALIGN)
        if p['value'] != 2:
            raise ValueError(f"row {i}: horizontal alignment is {p['value']}")
        tp = kzbtree.prop(block, PROP_TEXT_H_ALIGN)
        if tp['value'] != 2:
            raise ValueError(f"row {i}: text alignment is {tp['value']}")
        inplace.append(value_offset(p))
        inplace.append(value_offset(tp))
    out = bytearray(blob)
    for off in inplace:
        if struct.unpack_from('<I', out, off)[0] != 2:
            raise ValueError("alignment changed before patch")
        struct.pack_into('<I', out, off, 0)
    check = kzbtree.parse(bytes(out), strings)
    check_text = next(k for k in check['kids'] if k['name'] == 'Text')
    got = [(kzbtree.prop(k['kids'][0], PROP_H_ALIGN)['value'],
            kzbtree.prop(k['kids'][0], PROP_TEXT_H_ALIGN)['value'])
           for k in check_text['kids'] if k['name'] in ('Name', 'Singer')]
    if got != [(0, 0)] * 4:
        raise ValueError(f"align round-trip failed: {got}")
    return bytes(out), dict(node_align=[PROP_H_ALIGN, 2, 0],
                            text_align=[PROP_TEXT_H_ALIGN, 2, 0],
                            rows=len(inplace))


def show_cover_background(blob: bytes, strings: list[str]):
    """Turn the factory cover layer into an always-visible lyric backdrop.

    In-place f32 edits (size/transform) plus record splices applied from the
    back of the blob forward so earlier offsets stay valid:
      1. delete the `inImage` group's single Visible<-ImageState binding and
         give the group a static Visible=1;
      2. append anchor (0.5,0.5) then Opacity=0.35 to `InImage`;
      3. append static Visible=0 to the `DefaltCover` plate.
    """
    root = kzbtree.parse(blob, strings)
    image_group = next(k for k in root['kids'] if k['name'] == 'Image')
    cover = next(k for k in image_group['kids'] if k['name'] == COVER_IMAGE)
    inner = next(k for k in cover['kids'] if k['name'] == COVER_INNER)
    plate = next(k for k in image_group['kids'] if k['name'] == DEFAULT_PLATE)

    # --- assertions against factory bytes -----------------------------------
    if len(cover['bindings']) != 1:
        raise ValueError("inImage group does not have exactly one binding")
    gate = cover['bindings'][0]
    if gate['target'] != PROP_VISIBLE or len(gate['n1']) != 1:
        raise ValueError("inImage gate binding shape changed")
    gb = gate['n1'][0]
    if gb['path'] != '../../DataLayer' or gb['prop'] != COVER_GATE_PROP:
        raise ValueError(f"inImage gate is {gb['path']} . {gb['prop']}")
    if any(p['id'] == PROP_VISIBLE for p in cover['props']):
        raise ValueError("inImage group already has a static Visible")
    if any(p['id'] in (PROP_OPACITY, PROP_ANCHOR) for p in inner['props']):
        raise ValueError("InImage already carries Opacity/anchor")
    if any(p['id'] == PROP_VISIBLE for p in plate['props']):
        raise ValueError("DefaltCover already has a static Visible")
    if len(plate['bindings']) != 1:
        raise ValueError("DefaltCover does not have exactly one binding")
    plate_gate = plate['bindings'][0]
    if plate_gate['target'] != PROP_VISIBLE or len(plate_gate['n1']) != 1:
        raise ValueError("DefaltCover binding shape changed")
    pg = plate_gate['n1'][0]
    if pg['path'] != '../inImage' or pg['prop'] != PROP_VISIBLE:
        raise ValueError(f"DefaltCover gate is {pg['path']} . {pg['prop']}")
    h = kzbtree.prop(inner, PROP_HEIGHT)
    w = kzbtree.prop(inner, PROP_WIDTH)
    srt = kzbtree.prop(inner, PROP_TRANSFORM)
    if h['value'] != 240.0 or w['value'] != 240.0:
        raise ValueError(f"InImage size is {h['value']}x{w['value']}, expected factory 240")
    if srt['value'] != (1.0, 1.0, 0.0, 235.0, 171.0):
        raise ValueError(f"InImage transform changed: {srt['value']}")
    if not plate['props'] or not inner['props']:
        raise ValueError("cover-layer property bag empty")
    for node in (cover, inner, plate):
        if struct.unpack_from('<I', blob, node['start'] + 12)[0] != len(node['props']):
            raise ValueError(f"{node['name']} property count mismatch")

    out = bytearray(blob)
    edits = []

    # in-place f32 edits (no shifting)
    off = value_offset(h)
    struct.pack_into('<f', out, off, COVER_SIZE)
    edits.append(dict(kind='cover-height', offset=hex(off), pid=PROP_HEIGHT,
                      **{'from': 240.0, 'to': COVER_SIZE}))
    off = value_offset(w)
    struct.pack_into('<f', out, off, COVER_SIZE)
    edits.append(dict(kind='cover-width', offset=hex(off), pid=PROP_WIDTH,
                      **{'from': 240.0, 'to': COVER_SIZE}))
    transform = (1.0, 1.0, 0.0, COVER_SRT[0], COVER_SRT[1])
    off = value_offset(srt)
    struct.pack_into('<5f', out, off, *transform)
    edits.append(dict(kind='cover-transform', offset=hex(off), pid=PROP_TRANSFORM,
                      **{'from': list(srt['value']), 'to': list(transform)}))

    icon = None
    for top in root['kids']:
        for kid in top['kids']:
            if any(pb['target'] == 124 and pb['value'] == PLAY_ICON_TEXTURE
                   for pb in kid['propbinds']):
                icon = kid
        if icon is not None:
            break
    if icon is None:
        raise ValueError("play/pause icon node not found")
    # v23: the state-driven play glyph lands at srt+(84,163) (factory pair:
    # srt (235,171) -> glyph centre (319,334)); park it in the disc's free
    # bottom-right corner: glyph centre target card (440,590); measured
    # srt (246,317) -> glyph (377,687) gives srt (309,220).
    icon_srt = kzbtree.prop(icon, PROP_TRANSFORM)
    if icon_srt['value'] != (1.0, 1.0, 0.0, 235.0, 171.0):
        raise ValueError(f"play icon transform changed: {icon_srt['value']}")
    icon_transform = (1.0, 1.0, 0.0, 309.0, 220.0)
    off = value_offset(icon_srt)
    struct.pack_into('<5f', out, off, *icon_transform)
    edits.append(dict(kind='play-icon-transform', offset=hex(off), pid=PROP_TRANSFORM,
                      **{'from': list(icon_srt['value']), 'to': list(icon_transform)}))

    # v22: the factory play/pause icon shares srt (235,171) with the cover -
    # the factory intended the glyph at the disc centre, so leave it alone.

    # record splices, strictly non-increasing positions (ties are pure
    # insertions at the same spot, applied in list order); every splice is
    # 4-byte sized so alignment of all following offsets is preserved
    cover_count_at = cover['start'] + 12
    plate_count_at = plate['start'] + 12
    inner_count_at = inner['start'] + 12
    # empty property bag: first record lands right after the count field
    cover_first_prop_at = cover['props'][-1]['at'] if cover['props'] else cover_count_at + 4
    plate_first_prop_at = plate['props'][-1]['at'] if plate['props'] else plate_count_at + 4
    splices = [
        # (pos, remove_bytes, insert_bytes, count_at, count_delta, kind)
        (gate['start'], blob[gate['start']:gate['end']], b'',
         cover['bindings_at'], -1, 'remove-cover-visibility-binding'),
        (plate_gate['start'], blob[plate_gate['start']:plate_gate['end']], b'',
         plate['bindings_at'], -1, 'remove-plate-visibility-binding'),
        (cover_first_prop_at, b'',
         struct.pack('<II', PROP_VISIBLE, 1), cover_count_at, +1,
         'cover-group-visible'),
        (inner['props'][-1]['at'], b'',
         struct.pack('<I', PROP_OPACITY) + struct.pack('<f', COVER_OPACITY),
         inner_count_at, +1, 'cover-opacity'),
        (inner['props'][-1]['at'], b'',
         struct.pack('<I', PROP_ANCHOR) + struct.pack('<2f', 0.5, 0.5),
         inner_count_at, +1, 'cover-anchor'),
        (plate_first_prop_at, b'',
         struct.pack('<II', PROP_VISIBLE, 0), plate_count_at, +1,
         'default-plate-hidden'),
    ]
    ordered = sorted(splices, key=lambda s: -s[0])
    for (pos, remove, insert, count_at, delta, kind), prev in zip(ordered, ordered[1:]):
        if pos < prev[0]:
            raise ValueError("splice positions must be non-increasing")
    for pos, remove, insert, count_at, delta, kind in ordered:
        if remove and out[pos:pos + len(remove)] != remove:
            raise ValueError(f"{kind}: record bytes changed before splice")
        out[pos:pos + len(remove)] = insert
        old = struct.unpack_from('<I', out, count_at)[0]
        struct.pack_into('<I', out, count_at, old + delta)
        edits.append(dict(kind=kind, offset=hex(pos),
                          removed=len(remove), inserted=len(insert)))

    check = kzbtree.parse(bytes(out), strings)
    c_image = next(k for k in check['kids'] if k['name'] == 'Image')
    c_cover = next(k for k in c_image['kids'] if k['name'] == COVER_IMAGE)
    c_inner = next(k for k in c_cover['kids'] if k['name'] == COVER_INNER)
    c_plate = next(k for k in c_image['kids'] if k['name'] == DEFAULT_PLATE)
    if c_cover['bindings'] or c_plate['bindings']:
        raise ValueError("visibility gate binding survived")
    if kzbtree.prop(c_cover, PROP_VISIBLE)['value'] != 1:
        raise ValueError("cover group Visible=1 did not round-trip")
    if abs(kzbtree.prop(c_inner, PROP_OPACITY)['value'] - COVER_OPACITY) > 1e-4:
        raise ValueError("cover opacity did not round-trip")
    if kzbtree.prop(c_inner, PROP_ANCHOR)['value'] != (0.5, 0.5):
        raise ValueError("cover anchor did not round-trip")
    if kzbtree.prop(c_inner, PROP_HEIGHT)['value'] != COVER_SIZE:
        raise ValueError("cover height did not round-trip")
    got = kzbtree.prop(c_inner, PROP_TRANSFORM)['value']
    if got[3:5] != COVER_SRT:
        raise ValueError(f"cover transform did not round-trip: {got}")
    if kzbtree.prop(c_plate, PROP_VISIBLE)['value'] != 0:
        raise ValueError("default plate hide did not round-trip")
    return bytes(out), dict(node=COVER_IMAGE, size=COVER_SIZE,
                            srt_top_left=list(COVER_SRT), opacity=COVER_OPACITY,
                            gate=hex(gate['start']), edits=edits)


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
        edits.append(dict(offset=hex(offset), property=prop, kind='album-node-hidden',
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
    music_blob, align_info = left_align_rows(music_blob, strings)
    music_blob, cover_info = show_cover_background(music_blob, strings)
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

    # v22 final structural checks
    image_group = next(k for k in root['kids'] if k['name'] == 'Image')
    cover = next(k for k in image_group['kids'] if k['name'] == COVER_IMAGE)
    inner = next(k for k in cover['kids'] if k['name'] == COVER_INNER)
    plate = next(k for k in image_group['kids'] if k['name'] == DEFAULT_PLATE)
    if cover['bindings']:
        raise ValueError("cover gate binding still present in final candidate")
    if kzbtree.prop(cover, PROP_VISIBLE)['value'] != 1:
        raise ValueError("cover group static Visible missing in final candidate")
    if kzbtree.prop(inner, PROP_HEIGHT)['value'] != COVER_SIZE:
        raise ValueError("cover size missing in final candidate")
    if abs(kzbtree.prop(inner, PROP_OPACITY)['value'] - COVER_OPACITY) > 1e-4:
        raise ValueError("cover opacity missing in final candidate")
    if kzbtree.prop(plate, PROP_VISIBLE)['value'] != 0:
        raise ValueError("default plate still visible in final candidate")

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
        "status": "V21 CANDIDATE; ALBUM COVER AS LYRIC BACKDROP, PENDING LIVE CHECK",
        "source": str(SOURCE),
        "source_sha256": sha256(source),
        "output": str(OUTPUT),
        "output_sha256": sha256(candidate),
        "strategy": ("v19 four-channel lyrics layout plus the factory cover layer "
                     "restored as a 460-px, opacity-0.35 backdrop centred on the "
                     "lyric block. The ImageState visibility gate on the inImage "
                     "group is replaced by a static Visible=1; the worker's music "
                     "message PNG (MusicTexture) drives the art. The factory "
                     "circular mask/brush are kept."),
        "align": align_info,
        "cover": cover_info,
        "clone": clone_info,
        "rebind": rebind_info,
        "prefab_edits": prefab_edits,
        "datalayer": datalayer_info,
        "play_icon": icon_info,
        "lyric_channels": {str(i): c for i, c in LYRIC_CHANNELS},
        "unvalidated": [
            "Kanzi accepts the appended Opacity(22) on an image node (fallback: "
            "dim the PNG worker-side)",
            "the cover texture fed by MusicTexture renders without a live song "
            "(empty-texture behaviour of the static-visible group)",
            "the deleted gate binding leaves no dangling state-manager target",
            "opacity 0.35 keeps the four rows readable (tune per screenshot)",
        ],
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT}")
    print(f"sha256={sha256(candidate)}")


if __name__ == '__main__':
    main()
