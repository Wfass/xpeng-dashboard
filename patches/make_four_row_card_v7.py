"""Build the offline v7-A four-row lyrics card candidate.

v7-A keeps the v4/v5/v6 native-text approach but fills all four text frames of
the modified Card_Music prefab:

    row1 (small)  <- DataLayer.Card.Navigation.Distance    (prev line 2)
    row2 (small)  <- DataLayer.Card.Navigation.RoadName    (prev line 1)
    row3 (large)  <- DataLayer.Card.Music.String1          (current line)
    row4 (small)  <- DataLayer.Card.Music.String2          (next line)

The two static placeholder text blocks (None / None_1) are replaced by clones
of the already-bound String1_Static block (same TextBlock2D metaclass), with
only the node name, geometry, font size and the bound DataLayer property id
patched. No instrumentation binary is modified: the two Navigation channels are
written by the existing navigation message (0x21701601) which the head unit can
send; see research/kzb-re/NOTES.md progress 4.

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
OUTPUT = ROOT / "patches/card.text-lyrics.v7.kzb"
REPORT = ROOT / "patches/text-lyrics-card-candidate-v7.json"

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
PROP_STRING1 = 269
PROP_STRING2 = 270
PROP_SELECTOR_TEXT = 73
PROP_SELECTOR_TEXTURE = 68

PROP_NAV_DISTANCE = 178
PROP_NAV_ROADNAME = 181
BINDING_TAG = 336

COVER_SIZES = ((0x22B, PROP_HEIGHT, 240.0), (0x23B, PROP_WIDTH, 240.0),
               (0x3D4, PROP_HEIGHT, 240.0), (0x3DC, PROP_WIDTH, 240.0))
HIDDEN_SIZE = 1.0

FIRST_FONT_SIZE = (0x8DD, 40.0, 52.0)   # current-line block
SECOND_FONT_SIZE = (0xABB, 29.0, 33.0)  # next-line block

FIRST_DEFAULT = (PROP_STRING1, 0x4B, "知否知否应是绿肥红瘦".encode("utf-8"))
SECOND_DEFAULT = (PROP_STRING2, 0x71, "陈奕迅".encode("utf-8"))
NEW_FIRST_DEFAULT = "歌词卡片等待音乐播放".encode("utf-8")
NEW_SECOND_DEFAULT = "无歌词".encode("utf-8")

PROGRESS_BAR = ((0x612, PROP_HEIGHT, 8.0), (0x61A, PROP_WIDTH, 240.0))

BAR_TRANSFORM = (0x61E, PROP_TRANSFORM, (1.0, 1.0, 0.0, 235.0, 435.0),
                 (1.0, 1.0, 0.0, 235.0, 300.0))
# Name group -> row3 (current line, large), Singer group -> row4 (next line)
ROW1_WIDTH = (PROP_WIDTH, 0x82C, 462.0, 620.0, "row3-node-width")
ROW1_TRANSFORM = (0x830, PROP_TRANSFORM, (1.0, 1.0, 0.0, 130.0, 470.0),
                  (1.0, 1.0, 0.0, 30.0, 330.0))
ROW1_TEXT_WIDTH = (PROP_WIDTH, 0x8AD, 360.0, 600.0, "row3-textblock-width")
ROW2_WIDTH = (PROP_WIDTH, 0xA08, 462.0, 620.0, "row4-node-width")
ROW2_TRANSFORM = (0xA0C, PROP_TRANSFORM, (1.0, 1.0, 0.0, 130.0, 537.0),
                  (1.0, 1.0, 0.0, 30.0, 470.0))
ROW2_TEXT_WIDTH = (PROP_WIDTH, 0xA93, 360.0, 600.0, "row4-textblock-width")

PROP_CONSTRAIN = 274
BAR_HIDE = ((PROP_HEIGHT, 0x612, 8.0, 1.0, "bar-height"),
            (PROP_HEIGHT, 0x6B5, 8.0, 1.0, "bar-bg-height"))
CONSTRAIN_OFF = ((PROP_CONSTRAIN, 0x8D5, 1, 0, "row3-constrain"),
                 (PROP_CONSTRAIN, 0xAB3, 1, 0, "row4-constrain"))
ROW_HEIGHTS = ((PROP_HEIGHT, 0x824, 77.0, 150.0, "row3-height"),
               (PROP_HEIGHT, 0x864, 77.0, 150.0, "row3-textblock-height"),
               (PROP_HEIGHT, 0xA00, 55.0, 120.0, "row4-height"),
               (PROP_HEIGHT, 0xA40, 55.0, 120.0, "row4-textblock-height"))

# Clone-into-place rows. Template = the String1_Static block (bound to 269).
CLONE_TEMPLATE_NAME = "String1_Static"
CLONE_ROWS = (
    # (placeholder node name, bound prop id, ty, tx, width, font size, height)
    ("None", PROP_NAV_DISTANCE, 170.0, 30.0, 600.0, 40.0, 78.0),
    ("None_1", PROP_NAV_ROADNAME, 250.0, 30.0, 600.0, 40.0, 78.0),
)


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
                      "kind": f"row{index + 3}-fontsize",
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


def string_index(blob: bytes, index: int) -> str:
    """Read /$strings entry `index` from the dictionary blob."""
    pos = 4
    for _ in range(index + 1):
        end = blob.index(0, pos)
        value = blob[pos:end]
        pos = end + 1
    return value.decode("utf-8")


def find_strings_blob(source: bytes) -> bytes:
    directory = json.loads(DIRECTORY.read_text(encoding="utf-8"))["entries"]
    entry = next(e for e in directory if e["name"] == "/$strings")
    return source[entry["offset"] : entry["offset"] + entry["length"]]


def locate_node(blob: bytes, name_index: int, strings_len: int) -> tuple[int, int]:
    """Return (start, end) of the node block whose name word is `name_index`.

    Every node block is `[u32 name][u32 0xDD][u32 meta]`, ends with a 0xDD
    terminator, and the next block's name word starts right after that
    terminator. A 0xDD only counts as the terminator when the word following it
    is a valid string-dictionary index and the word after that is another 0xDD.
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


def clone_bound_rows(blob: bytes) -> tuple[bytes, list[dict]]:
    """Replace the two placeholder text blocks with bound clones."""
    strings = find_strings_blob(SOURCE.read_bytes())
    names = {}
    for idx in range(0, 1024):
        try:
            names[idx] = string_index(strings, idx)
        except Exception:
            break
    by_name = {v: k for k, v in names.items()}

    template_name_idx = by_name[CLONE_TEMPLATE_NAME]
    strings_len = len(names)
    t_start, t_end = locate_node(blob, template_name_idx, strings_len)
    template = bytearray(blob[t_start:t_end])

    # Anchors inside the template (asserted against the factory payload).
    def find_pat(pattern: bytes, what: str, start: int = 0) -> int:
        pos = template.find(pattern, start)
        if pos < 0:
            raise ValueError(f"Template anchor missing: {what}")
        return pos

    off_binding = find_pat(struct.pack("<II", BINDING_TAG, PROP_STRING1), "binding")
    off_height = find_pat(struct.pack("<II", PROP_HEIGHT, 0x429A0000), "height77") + 4
    off_width = find_pat(struct.pack("<II", PROP_WIDTH, 0x43B40000), "width360") + 4
    off_transform = find_pat(struct.pack("<I", PROP_TRANSFORM), "transform")
    if struct.unpack_from("<5f", template, off_transform + 4) != (1.0, 1.0, 0.0, 0.0, 0.0):
        raise ValueError("Template transform is not the expected zero SRT2D")
    off_font = find_pat(struct.pack("<II", PROP_FONTSIZE, 0x42200000), "font40") + 4
    off_constrain = find_pat(struct.pack("<II", PROP_CONSTRAIN, 1), "constrain") + 4

    edits: list[dict] = []
    result = bytearray()
    cursor = 0
    for node_name, prop_id, ty, tx, width, font, height in CLONE_ROWS:
        name_idx = by_name[node_name]
        n_start, n_end = locate_node(blob, name_idx, strings_len)
        if n_start < cursor:
            raise ValueError("Placeholder nodes are not in document order")
        clone = bytearray(template)
        struct.pack_into("<I", clone, 0, name_idx)
        struct.pack_into("<I", clone, off_binding + 4, prop_id)
        struct.pack_into("<f", clone, off_height, height)
        struct.pack_into("<f", clone, off_width, width)
        struct.pack_into("<5f", clone, off_transform + 4, 1.0, 1.0, 0.0, tx, ty)
        struct.pack_into("<f", clone, off_font, font)
        struct.pack_into("<I", clone, off_constrain, 1)
        result += blob[cursor:n_start]
        edits.append({
            "node": node_name,
            "replaced_range": [hex(n_start), hex(n_end)],
            "bound_property": prop_id,
            "transform": [1.0, 1.0, 0.0, tx, ty],
            "width": width,
            "height": height,
            "font_size": font,
        })
        result += clone
        cursor = n_end
    result += blob[cursor:]
    return bytes(result), edits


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
directory = json.loads(DIRECTORY.read_text(encoding="utf-8"))["entries"]
project, names, entries, data_start = parse_kzb(source)
if len(entries) != len(directory):
    raise ValueError("Directory count differs from the previously inspected source")

by_name_entry = {entry["name"]: entry for entry in entries}
payloads = {
    entry["name"]: source[entry["offset"] : entry["offset"] + entry["length"]]
    for entry in entries
}
music_blob, clone_edits = clone_bound_rows(payloads[MUSIC])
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

# Structural checks on the deployed slot: four bound text blocks, correct ids.
bound = []
for pos in range(0, len(trip_slot) - 8):
    if struct.unpack_from("<I", trip_slot, pos)[0] == BINDING_TAG:
        bound.append(struct.unpack_from("<I", trip_slot, pos + 4)[0])
expected_bindings = {PROP_STRING1, PROP_STRING2, PROP_NAV_DISTANCE, PROP_NAV_ROADNAME}
missing = expected_bindings - set(bound)
if missing:
    raise ValueError(f"Missing binding ids: {missing}; found {bound}")

OUTPUT.write_bytes(candidate)
report = {
    "status": "V7-A CANDIDATE; STATICALLY VALIDATED, PENDING LIVE VISUAL CHECK",
    "source": str(SOURCE),
    "source_sha256": sha256(source),
    "output": str(OUTPUT),
    "output_sha256": sha256(candidate),
    "strategy": "v6 native-text edits plus four bound text rows: the two placeholder TextBlock2D nodes (None, None_1) are replaced by clones of the bound String1_Static block, rebound to DataLayer.Card.Navigation.Distance and DataLayer.Card.Navigation.RoadName. Those two channels are written by the existing navigation message (0x21701601), so no instrumentation binary change is needed.",
    "prefab_edits": prefab_edits,
    "clone_rows": clone_edits,
    "binding_ids_in_slot": sorted(bound),
    "channel_plan": {
        "row1_small": "DataLayer.Card.Navigation.Distance (prev2)",
        "row2_small": "DataLayer.Card.Navigation.RoadName (prev1)",
        "row3_large": "DataLayer.Card.Music.String1 (current)",
        "row4_small": "DataLayer.Card.Music.String2 (next)",
    },
    "unvalidated": [
        "Navigation text message (0x21701601) is writable from the head unit shell context and reaches these keys",
        "real navigation activity overwrites row1/row2 while guidance is active",
        "the map card's guidance text shows lyric text while GuidanceVisible=false (expected hidden)",
        "Kanzi loads the cloned TextBlock2D blocks without errors",
        "visual balance of 4 rows inside the 660x660 card",
    ],
}
REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Wrote offline candidate: {OUTPUT}")
print(f"SHA256: {report['output_sha256']}")
print("binding ids:", sorted(bound))
print("Static validation passed. Not deployed.")
