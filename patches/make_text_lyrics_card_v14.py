"""Build the offline v14 candidate: v13 layout + one cloned bound text block.

Goal (per-line font sizes): prove that a *cloned* TextBlock2D node - a byte copy
of the already-bound String1_Static block - loads and renders on the meter.
v7 replaced two placeholders and rebound them to Navigation.* in the same
deploy and the meter went into a restart loop, so this candidate isolates the
clone: the cloned row is bound to the *already proven* Music.String1 channel
(269) and uses its own font size. If this loads, cloning is safe and the next
step only has to change the bound property id.

Layout: v13 keeps row1 (44px, current line) at y225 and row2 (26px, lookahead)
at y320. The clone is placed below both (y545, font 26, height 80) and shows
the current line again - an unmistakable "the clone renders and binds" signal
that does not disturb the approved v13 layout.

Every edit asserts its property id and factory value first. The script never
connects to or writes to a vehicle.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import struct

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "research/icm-root/app/hmi/bin/card.kzb"
SOURCE_SHA256 = "a742743904465ba1932f4363ca034e385490132a758a7a29412616ed56920eac"
DIRECTORY = SOURCE.parent / "card-inspection/directory.json"
OUTPUT = ROOT / "patches/card.text-lyrics.v14.kzb"
REPORT = ROOT / "patches/text-lyrics-card-candidate-v14.json"

MUSIC = "/Prefabs/Card_Music"
TRIP = "/Prefabs/Card_Trip"
SELECTOR_NAMES = (
    "/Prefabs/List_Icon_5_Left",
    "/Prefabs/List_Icon_6_Left",
    "/Prefabs/List_Icon_Right",
)
OLD_LABEL = "里程".encode("utf-8")
NEW_LABEL = "歌词".encode("utf-8")  # same byte length; no surrounding shifts
OLD_ICON = b"kzb://card/Textures/Icon/ic_applist_trip"
NEW_ICON = b"kzb://card/Textures/Icon/ic_applist_media"

PROP_HEIGHT = 21
PROP_WIDTH = 80
PROP_TRANSFORM = 20
PROP_FONTSIZE = 78
PROP_STRING1 = 269
PROP_STRING2 = 270
PROP_SELECTOR_TEXT = 73
PROP_SELECTOR_TEXTURE = 68

COVER_SIZES = ((0x22B, PROP_HEIGHT, 240.0), (0x23B, PROP_WIDTH, 240.0),
               (0x3D4, PROP_HEIGHT, 240.0), (0x3DC, PROP_WIDTH, 240.0))
HIDDEN_SIZE = 1.0

FIRST_FONT_SIZE = (0x8DD, 40.0, 44.0)   # String1 row: current line only
SECOND_FONT_SIZE = (0xABB, 29.0, 26.0)  # String2 row: lookahead lines

FIRST_DEFAULT = (PROP_STRING1, 0x4B, "知否知否应是绿肥红瘦".encode("utf-8"))
SECOND_DEFAULT = (PROP_STRING2, 0x71, "陈奕迅".encode("utf-8"))
NEW_FIRST_DEFAULT = "歌词卡片等待音乐播放".encode("utf-8")  # 10 CJK = 30 bytes
NEW_SECOND_DEFAULT = "无歌词".encode("utf-8")            # 3 CJK = 9 bytes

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

PROP_CONSTRAIN = 274
BAR_HIDE = ((PROP_HEIGHT, 0x612, 8.0, 0.0, "bar-height"),
            (PROP_HEIGHT, 0x6B5, 8.0, 0.0, "bar-bg-height"))
CONSTRAIN_OFF = ((PROP_CONSTRAIN, 0x8D5, 1, 0, "row1-constrain"),
                 (PROP_CONSTRAIN, 0xAB3, 1, 0, "row2-constrain"))
ROW_HEIGHTS = ((PROP_HEIGHT, 0x824, 77.0, 130.0, "row1-height"),
               (PROP_HEIGHT, 0x864, 77.0, 130.0, "row1-textblock-height"),
               (PROP_HEIGHT, 0xA00, 55.0, 215.0, "row2-height"),
               (PROP_HEIGHT, 0xA40, 55.0, 215.0, "row2-textblock-height"))

# --- cloned row -------------------------------------------------------------
CLONE_TEMPLATE_NAME = "String1_Static"
CLONE_PLACEHOLDER_NAME = "None"        # static TextBlock2D replaced by the clone
CLONE_FONT = 26.0
CLONE_HEIGHT = 80.0
CLONE_WIDTH = 540.0
CLONE_TRANSFORM = (1.0, 1.0, 0.0, 30.0, 545.0)
CLONE_CONSTRAIN = 0


def parse_kzb(data: bytes):
    if data[:4] != b"KZBF":
        raise ValueError("Not a KZBF file")
    name_len = struct.unpack_from("<I", data, 8)[0]
    project = data[12 : 12 + name_len].decode("utf-8")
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
        name_id, meta, offset, length, flags, raw_size = struct.unpack_from(
            "<6I", data, pos
        )
        pos += 24
        if name_id >= len(names) or offset + length > len(data):
            raise ValueError("Invalid resource directory entry")
        entries.append(
            {
                "name": names[name_id],
                "name_id": name_id,
                "metaclass": meta,
                "offset": offset,
                "length": length,
                "flags": flags,
                "raw_size": raw_size,
                "record_pos": record_pos,
            }
        )
    if pos != min(entry["offset"] for entry in entries):
        raise ValueError("Unexpected bytes between directory and resource data")
    return project, names, entries, pos


def patch_music_prefab(blob: bytes):
    out = bytearray(blob)
    edits = []

    for offset, prop, expected in COVER_SIZES:
        if struct.unpack_from("<I", blob, offset - 4)[0] != prop:
            raise ValueError(f"Unexpected cover property id at {offset:#x}")
        if struct.unpack_from("<f", blob, offset)[0] != expected:
            raise ValueError("Expected cover dimension")
        struct.pack_into("<f", out, offset, HIDDEN_SIZE)
        edits.append({"offset": hex(offset), "property": prop,
                      "kind": "cover-hidden", "from": expected, "to": HIDDEN_SIZE})

    for index, (value_pos, expected_size, new_size) in enumerate(
        (FIRST_FONT_SIZE, SECOND_FONT_SIZE)
    ):
        if struct.unpack_from("<I", blob, value_pos - 4)[0] != PROP_FONTSIZE:
            raise ValueError(f"Unexpected FontSize property id at {value_pos - 4:#x}")
        if struct.unpack_from("<f", blob, value_pos)[0] != expected_size:
            raise ValueError(f"Unexpected row {index + 1} font size")
        struct.pack_into("<f", out, value_pos, new_size)
        edits.append({"offset": hex(value_pos), "property": PROP_FONTSIZE,
                      "kind": f"row{index + 1}-fontsize",
                      "from": expected_size, "to": new_size})

    for prop_id, len_pos, old_string, new_string in (
        (*FIRST_DEFAULT, NEW_FIRST_DEFAULT),
        (*SECOND_DEFAULT, NEW_SECOND_DEFAULT),
    ):
        if struct.unpack_from("<I", blob, len_pos - 4)[0] != prop_id:
            raise ValueError(f"Unexpected default-binding property at {len_pos - 4:#x}")
        length = struct.unpack_from("<I", blob, len_pos)[0]
        if length != len(old_string) or blob[len_pos + 4 : len_pos + 4 + length] != old_string:
            raise ValueError(f"Unexpected default string at {len_pos:#x}")
        if len(new_string) != length:
            raise ValueError("Replacement default must keep the encoded byte length")
        out[len_pos + 4 : len_pos + 4 + length] = new_string
        edits.append({"offset": hex(len_pos + 4), "property": prop_id,
                      "kind": "default-string",
                      "from": old_string.decode("utf-8"),
                      "to": new_string.decode("utf-8")})

    for prop_pos, prop, expected, new_value, *rest in (
        BAR_TRANSFORM, ROW1_TRANSFORM, ROW2_TRANSFORM
    ):
        if struct.unpack_from("<I", blob, prop_pos)[0] != prop:
            raise ValueError(f"Unexpected transform property at {prop_pos:#x}")
        found = struct.unpack_from("<5f", blob, prop_pos + 4)
        if found != expected:
            raise ValueError(f"Unexpected transform {found} at {prop_pos:#x}")
        struct.pack_into("<5f", out, prop_pos + 4, *new_value)
        edits.append({"offset": hex(prop_pos + 16), "property": prop,
                      "kind": (rest[0] if rest else "bar") + "-transform",
                      "from": list(expected), "to": list(new_value)})

    for prop, value_pos, expected, new_value, kind in (
        ROW1_WIDTH, ROW1_TEXT_WIDTH, ROW2_WIDTH, ROW2_TEXT_WIDTH
    ):
        if struct.unpack_from("<I", blob, value_pos - 4)[0] != prop:
            raise ValueError(f"Unexpected width property for {kind}")
        if struct.unpack_from("<f", blob, value_pos)[0] != expected:
            raise ValueError(f"Unexpected width {expected} for {kind}")
        struct.pack_into("<f", out, value_pos, new_value)
        edits.append({"offset": hex(value_pos), "property": prop,
                      "kind": kind, "from": expected, "to": new_value})

    for prop, value_pos, expected, new_value, kind in (*BAR_HIDE, *ROW_HEIGHTS):
        if struct.unpack_from("<I", blob, value_pos - 4)[0] != prop:
            raise ValueError(f"Unexpected property for {kind}")
        if struct.unpack_from("<f", blob, value_pos)[0] != expected:
            raise ValueError(f"Unexpected value for {kind}")
        struct.pack_into("<f", out, value_pos, new_value)
        edits.append({"offset": hex(value_pos), "property": prop,
                      "kind": kind, "from": expected, "to": new_value})

    for prop, value_pos, expected, new_value, kind in CONSTRAIN_OFF:
        if struct.unpack_from("<I", blob, value_pos - 4)[0] != prop:
            raise ValueError(f"Unexpected property for {kind}")
        if struct.unpack_from("<I", blob, value_pos)[0] != expected:
            raise ValueError(f"Unexpected value for {kind}")
        struct.pack_into("<I", out, value_pos, new_value)
        edits.append({"offset": hex(value_pos), "property": prop,
                      "kind": kind, "from": expected, "to": new_value})

    for offset, prop, expected in PROGRESS_BAR:
        if struct.unpack_from("<I", blob, offset - 4)[0] != prop:
            raise ValueError(f"Unexpected progress bar property at {offset:#x}")
        if struct.unpack_from("<f", blob, offset)[0] != expected:
            raise ValueError("Unexpected progress bar size")

    return bytes(out), edits


def find_strings_blob(source: bytes) -> bytes:
    directory = json.loads(DIRECTORY.read_text(encoding="utf-8"))["entries"]
    entry = next(e for e in directory if e["name"] == "/$strings")
    return source[entry["offset"] : entry["offset"] + entry["length"]]


def string_table(blob: bytes) -> list[str]:
    count = struct.unpack_from("<I", blob, 0)[0]
    pos = 4
    out = []
    for _ in range(count):
        end = blob.index(0, pos)
        out.append(blob[pos:end].decode("utf-8"))
        pos = end + 1
    return out


def locate_node(blob: bytes, name_index: int, strings_len: int) -> tuple[int, int]:
    """Return (start, end) of the node block whose name word is `name_index`.

    A node block is `[u32 name][u32 0xDD tag][u32 meta]`, and the block ends
    right after the node's trailing state-manager string index (0xDD = empty).
    That trailing word is only accepted when the *next* word looks like the next
    sibling's name and the one after is the sibling's 0xDD tag.
    """
    needle = struct.pack("<II", name_index, 0xDD)
    start = blob.find(needle)
    if start < 0:
        raise ValueError(f"Node name index {name_index} not found")
    if start < 4:
        raise ValueError("Node found at payload start; unexpected")
    pos = start + 8
    while True:
        j = blob.find(b"\xdd\x00\x00\x00", pos)
        if j < 0 or j + 12 > len(blob):
            return start, len(blob)
        name = struct.unpack_from("<I", blob, j + 4)[0]
        tag = struct.unpack_from("<I", blob, j + 8)[0]
        if name < strings_len and tag == 0xDD:
            return start, j + 4
        pos = j + 4


def clone_bound_row(blob: bytes, strings: list[str]) -> tuple[bytes, list[dict]]:
    """Replace the static `None` placeholder with a clone of String1_Static."""
    by_name = {}
    for idx, value in enumerate(strings):
        by_name.setdefault(value, idx)
    strings_len = len(strings)

    t_start, t_end = locate_node(blob, by_name[CLONE_TEMPLATE_NAME], strings_len)
    template = bytearray(blob[t_start:t_end])
    p_start, p_end = locate_node(blob, by_name[CLONE_PLACEHOLDER_NAME], strings_len)
    if not (t_end <= p_start):
        raise ValueError("Template must precede the placeholder")

    def find(pattern: bytes, what: str) -> int:
        pos = template.find(pattern)
        if pos < 0:
            raise ValueError(f"Template anchor missing: {what}")
        return pos

    off_height = find(struct.pack("<II", PROP_HEIGHT, 0x429A0000), "height77") + 4
    off_width = find(struct.pack("<II", PROP_WIDTH, 0x43B40000), "width360") + 4
    off_transform = find(struct.pack("<I", PROP_TRANSFORM), "transform")
    if struct.unpack_from("<5f", template, off_transform + 4) != (1.0, 1.0, 0.0, 0.0, 0.0):
        raise ValueError("Template transform is not the expected zero SRT2D")
    off_font = find(struct.pack("<II", PROP_FONTSIZE, 0x42200000), "font40") + 4
    off_constrain = find(struct.pack("<II", PROP_CONSTRAIN, 1), "constrain") + 4
    # The clone keeps the String1 binding (269) on purpose: this candidate only
    # tests whether a cloned block loads and renders.
    if template.find(struct.pack("<II", 336, PROP_STRING1)) < 0:
        raise ValueError("Template lost its String1 data binding")

    struct.pack_into("<f", template, off_height, CLONE_HEIGHT)
    struct.pack_into("<f", template, off_width, CLONE_WIDTH)
    struct.pack_into("<5f", template, off_transform + 4, *CLONE_TRANSFORM)
    struct.pack_into("<f", template, off_font, CLONE_FONT)
    struct.pack_into("<I", template, off_constrain, CLONE_CONSTRAIN)
    # Keep the placeholder's own name so no new duplicate node name appears.
    struct.pack_into("<I", template, 0, by_name[CLONE_PLACEHOLDER_NAME])

    result = blob[:p_start] + bytes(template) + blob[p_end:]
    edits = [{
        "replaced_node": CLONE_PLACEHOLDER_NAME,
        "replaced_range": [hex(p_start), hex(p_end)],
        "template_range": [hex(t_start), hex(t_end)],
        "template_bytes": t_end - t_start,
        "bound_property": PROP_STRING1,
        "font_size": CLONE_FONT,
        "height": CLONE_HEIGHT,
        "width": CLONE_WIDTH,
        "transform": list(CLONE_TRANSFORM),
        "constrain_content_height": CLONE_CONSTRAIN,
    }]
    return result, edits


def patch_selector(blob: bytes):
    if blob.count(OLD_LABEL) != 1:
        raise ValueError("Expected exactly one Trip label in selector prefab")
    label_pos = blob.index(OLD_LABEL)
    if struct.unpack_from("<I", blob, label_pos - 4)[0] != len(OLD_LABEL):
        raise ValueError("Unexpected Trip label length prefix")
    if struct.unpack_from("<I", blob, label_pos - 8)[0] != PROP_SELECTOR_TEXT:
        raise ValueError("Trip label is not in the expected list-item text field")

    out = bytearray(blob)
    out[label_pos : label_pos + len(OLD_LABEL)] = NEW_LABEL
    texture_field = label_pos + len(OLD_LABEL)
    if struct.unpack_from("<I", blob, texture_field)[0] != PROP_SELECTOR_TEXTURE:
        raise ValueError("Expected Trip icon immediately after its label")
    old_url_len = struct.unpack_from("<I", blob, texture_field + 4)[0]
    url_pos = texture_field + 8
    if blob[url_pos : url_pos + old_url_len] != OLD_ICON:
        raise ValueError("Unexpected Trip icon URL")
    out[texture_field + 4 : texture_field + 8] = struct.pack("<I", len(NEW_ICON))
    out[url_pos : url_pos + old_url_len] = NEW_ICON
    return bytes(out)


def sha256(data: bytes):
    return hashlib.sha256(data).hexdigest()


source = SOURCE.read_bytes()
if sha256(source) != SOURCE_SHA256:
    raise ValueError("Source card.kzb is not the verified factory original")
project, names, entries, data_start = parse_kzb(source)
payloads = {
    entry["name"]: source[entry["offset"] : entry["offset"] + entry["length"]]
    for entry in entries
}
strings = string_table(find_strings_blob(source))

# Clone first: the template anchors assert factory values (font 40 etc.).
music_blob, clone_edits = clone_bound_row(payloads[MUSIC], strings)
music_blob, prefab_edits = patch_music_prefab(music_blob)
payloads[TRIP] = music_blob
for selector_name in SELECTOR_NAMES:
    payloads[selector_name] = patch_selector(payloads[selector_name])

packed = bytearray(source[:data_start])
modified_names = {TRIP, *SELECTOR_NAMES}
for entry in entries:
    while len(packed) % 4:
        packed.append(0)
    blob = payloads[entry["name"]]
    new_offset = len(packed)
    packed.extend(blob)
    struct.pack_into("<I", packed, entry["record_pos"] + 8, new_offset)
    if entry["name"] in modified_names:
        struct.pack_into("<I", packed, entry["record_pos"] + 12, len(blob))
        struct.pack_into("<I", packed, entry["record_pos"] + 20, len(blob))

candidate = bytes(packed)
_, _, check_entries, _ = parse_kzb(candidate)
check_by_name = {entry["name"]: entry for entry in check_entries}
if len(check_entries) != len(entries):
    raise ValueError("Candidate changed the resource count")
for entry in entries:
    name = entry["name"]
    rebuilt = candidate[
        check_by_name[name]["offset"] : check_by_name[name]["offset"]
        + check_by_name[name]["length"]
    ]
    if name not in modified_names and rebuilt != payloads[name]:
        raise ValueError(f"Unmodified resource changed: {name}")
trip_slot = candidate[
    check_by_name[TRIP]["offset"] : check_by_name[TRIP]["offset"]
    + check_by_name[TRIP]["length"]
]
if trip_slot != music_blob:
    raise ValueError("Trip slot does not contain the patched Music prefab")

# Structural check: the deployed slot must still expose the Music String1 and
# String2 bindings plus the third copy the clone carries. The raw scan also
# matches stray 336 words, so only require the expected multiset to be covered.
bound = []
for pos in range(0, len(trip_slot) - 8):
    if struct.unpack_from("<I", trip_slot, pos)[0] == 336:
        bound.append(struct.unpack_from("<I", trip_slot, pos + 4)[0])
if bound.count(PROP_STRING1) < 2 or bound.count(PROP_STRING2) < 1:
    raise ValueError(f"Unexpected binding ids in slot: {bound}")

OUTPUT.write_bytes(candidate)
report = {
    "status": "V14 CANDIDATE; STATICALLY VALIDATED, PENDING LIVE VISUAL CHECK",
    "source": str(SOURCE),
    "source_sha256": sha256(source),
    "output": str(OUTPUT),
    "output_sha256": sha256(candidate),
    "strategy": "v13 layout plus one cloned bound TextBlock2D node: the static 'None' placeholder is replaced by a byte copy of the String1_Static block (412 bytes) with its own font size, height, width and transform. The clone keeps the proven Music.String1 binding so this deploy only tests whether cloned nodes load and render.",
    "prefab_edits": prefab_edits,
    "clone_rows": clone_edits,
    "binding_ids_in_slot": bound,
    "unvalidated": [
        "Kanzi loads the cloned TextBlock2D block without errors (the v7 crash)",
        "the cloned block renders at its own font size on the meter",
        "the parent Text group's child list tolerates the larger replacement",
    ],
}
REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Wrote offline candidate: {OUTPUT}")
print(f"sha256={sha256(candidate)}")
