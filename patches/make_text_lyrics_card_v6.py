"""Build the offline v6 native-text lyrics card candidate.

v6 keeps the asserted v4/v5 edits (covers hidden, lyric rows enlarged, group
centered) and adds same-length records that answer the live v5 photo:
- hide the progress bar and its background (both heights 8 -> 1)
- disable ConstrainContentHeight on both lyric text blocks (1 -> 0) so long
  lines wrap onto extra lines instead of being ellipsized
- enlarge the lyric row heights (77 -> 180 and 55 -> 110) to hold the wrapped
  and multi-line lyric content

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
OUTPUT = ROOT / "patches/card.text-lyrics.v6.kzb"
REPORT = ROOT / "patches/text-lyrics-card-candidate-v6.json"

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

FIRST_FONT_SIZE = (0x8DD, 40.0, 52.0)   # String1 row: current lyric line
SECOND_FONT_SIZE = (0xABB, 29.0, 33.0)  # String2 row: paired lyric line

FIRST_DEFAULT = (PROP_STRING1, 0x4B, "知否知否应是绿肥红瘦".encode("utf-8"))
SECOND_DEFAULT = (PROP_STRING2, 0x71, "陈奕迅".encode("utf-8"))
NEW_FIRST_DEFAULT = "歌词卡片等待音乐播放".encode("utf-8")  # 10 CJK = 30 bytes
NEW_SECOND_DEFAULT = "无歌词".encode("utf-8")            # 3 CJK = 9 bytes

# Progress bar size records must remain untouched; only its transform moves.
PROGRESS_BAR = ((0x612, PROP_HEIGHT, 8.0), (0x61A, PROP_WIDTH, 240.0))

# Same-length layout edits discovered from the live v4 photo (lyrics stuck in
# the lower band, long first line ellipsized). Each entry: property id,
# value position, expected factory value, new value, description.
BAR_TRANSFORM = (0x61E, PROP_TRANSFORM, (1.0, 1.0, 0.0, 235.0, 435.0),
                 (1.0, 1.0, 0.0, 235.0, 270.0))
ROW1_WIDTH = (PROP_WIDTH, 0x82C, 462.0, 620.0, "row1-node-width")
ROW1_TRANSFORM = (0x830, PROP_TRANSFORM, (1.0, 1.0, 0.0, 130.0, 470.0),
                  (1.0, 1.0, 0.0, 50.0, 310.0))
ROW1_TEXT_WIDTH = (PROP_WIDTH, 0x8AD, 360.0, 540.0, "row1-textblock-width")
ROW2_WIDTH = (PROP_WIDTH, 0xA08, 462.0, 620.0, "row2-node-width")
ROW2_TRANSFORM = (0xA0C, PROP_TRANSFORM, (1.0, 1.0, 0.0, 130.0, 537.0),
                  (1.0, 1.0, 0.0, 50.0, 400.0))
ROW2_TEXT_WIDTH = (PROP_WIDTH, 0xA93, 360.0, 540.0, "row2-textblock-width")

PROP_CONSTRAIN = 274
# Progress bar and its background: hide via Node.Height 8 -> 1.
BAR_HIDE = ((PROP_HEIGHT, 0x612, 8.0, 1.0, "bar-height"),
            (PROP_HEIGHT, 0x6B5, 8.0, 1.0, "bar-bg-height"))
# Both lyric rows: ConstrainContentHeight is a u32 flag; 1 -> 0 allows growth.
CONSTRAIN_OFF = ((PROP_CONSTRAIN, 0x8D5, 1, 0, "row1-constrain"),
                 (PROP_CONSTRAIN, 0xAB3, 1, 0, "row2-constrain"))
# Lyric row node/textblock heights grow to hold wrapped multi-line content.
ROW_HEIGHTS = ((PROP_HEIGHT, 0x824, 77.0, 180.0, "row1-height"),
               (PROP_HEIGHT, 0x864, 77.0, 180.0, "row1-textblock-height"),
               (PROP_HEIGHT, 0xA00, 55.0, 110.0, "row2-height"),
               (PROP_HEIGHT, 0xA40, 55.0, 110.0, "row2-textblock-height"))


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
            raise ValueError(f"Expected cover dimension {expected}")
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

    # Layout: transforms are prop20 + five f32 (sx, sy, rot, tx, ty); the
    # translation floats are the third pair inside the record.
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

    for prop, value_pos, expected, new_value, kind in (
        *BAR_HIDE, *ROW_HEIGHTS
    ):
        if struct.unpack_from("<I", blob, value_pos - 4)[0] != prop:
            raise ValueError(f"Unexpected property for {kind}")
        if struct.unpack_from("<f", blob, value_pos)[0] != expected:
            raise ValueError(f"Unexpected value for {kind}")
        struct.pack_into("<f", out, value_pos, new_value)
        edits.append({"offset": hex(value_pos), "property": prop,
                      "kind": kind, "from": expected, "to": new_value})

    # ConstrainContentHeight is stored as a u32 flag, not f32.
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
    if blob.count(struct.pack("<II", 336, PROP_STRING1)) != 1 or blob.count(
        struct.pack("<II", 336, PROP_STRING2)
    ) != 1:
        raise ValueError("Expected one String1 and one String2 binding record")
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

by_name = {entry["name"]: entry for entry in entries}
payloads = {
    entry["name"]: source[entry["offset"] : entry["offset"] + entry["length"]]
    for entry in entries
}
music_blob, prefab_edits = patch_music_prefab(payloads[MUSIC])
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
for offset, _, _ in COVER_SIZES:
    if struct.unpack_from("<f", trip_slot, offset)[0] != HIDDEN_SIZE:
        raise ValueError("Cover is not collapsed in the deployed slot")
for prop_pos, _, _, new_value, *_ in (BAR_TRANSFORM, ROW1_TRANSFORM, ROW2_TRANSFORM):
    if struct.unpack_from("<5f", trip_slot, prop_pos + 4) != tuple(new_value):
        raise ValueError("Transform not applied in deployed slot")
for prop, value_pos, _, new_value, kind in (
    ROW1_WIDTH, ROW1_TEXT_WIDTH, ROW2_WIDTH, ROW2_TEXT_WIDTH,
    *BAR_HIDE, *CONSTRAIN_OFF, *ROW_HEIGHTS
):
    if struct.unpack_from("<f", trip_slot, value_pos)[0] != new_value:
        raise ValueError(f"Edit not applied in deployed slot: {kind}")
music_slot = candidate[
    check_by_name[MUSIC]["offset"] : check_by_name[MUSIC]["offset"]
    + check_by_name[MUSIC]["length"]
]
if music_slot != payloads[MUSIC]:
    raise ValueError("Original Music prefab changed")

OUTPUT.write_bytes(candidate)
report = {
    "status": "V6 CANDIDATE; STATICALLY VALIDATED, PENDING LIVE VISUAL CHECK",
    "source": str(SOURCE),
    "source_sha256": sha256(source),
    "output": str(OUTPUT),
    "output_sha256": sha256(candidate),
    "strategy": "v4/v5 native-text lyrics card plus v6 same-length records: progress bar hidden, ConstrainContentHeight disabled on both lyric rows, row heights enlarged (77->180, 55->110), widths widened (node 620, text block 540) so long lines wrap onto extra lines instead of ending in ellipsis and the head unit can send three-line folded lyrics through the two string channels.",
    "prefab_edits": prefab_edits,
    "unvalidated": [
        "Kanzi wraps both lyric text blocks after ConstrainContentHeight is disabled (expected: wrapped lines grow downward)",
        "three-line folded lyric strings (row1 = previous + current, row2 = next + title/artist) render without clipping",
        "visual balance with the progress bar hidden",
    ],
}
REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Wrote offline candidate: {OUTPUT}")
print(f"SHA256: {report['output_sha256']}")
print("Static validation passed. Not deployed.")
