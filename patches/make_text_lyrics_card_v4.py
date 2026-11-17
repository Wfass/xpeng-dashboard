"""Build the offline v4 native-text lyrics card candidate.

Slot 4 (Trip) is replaced with a copy of the original Card_Music prefab whose
two 240x240 cover images are collapsed and whose two bound lyric rows use
larger font sizes. The head unit stops sending images entirely; lyrics arrive
as the song/artist strings of the OEM music message and Kanzi renders them
with the prefab's native Xpeng-Bold/Xpeng-Medium styles and day/night state
managers. This never connects to or writes to a vehicle.

Every edit is an asserted same-length byte edit inside the copied prefab:
- property record = u32 little-endian property id + value (f32 / u32-len +
  UTF-8). Ids come from card-inspection/property-names.json.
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
OUTPUT = ROOT / "patches/card.text-lyrics.v4.kzb"
REPORT = ROOT / "patches/text-lyrics-card-candidate-v4.json"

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
PROP_FONTSIZE = 78
PROP_TEXT = 79
PROP_STRING1 = 269
PROP_STRING2 = 270
PROP_SELECTOR_TEXT = 73
PROP_SELECTOR_TEXTURE = 68

# Cover image size records (prefab-relative). Property id sits four bytes
# before the f32 value. These are the same two records the v1/v2 candidates
# located and the instrument flashed successfully.
COVER_SIZES = ((0x22B, PROP_HEIGHT, 240.0), (0x23B, PROP_WIDTH, 240.0),
               (0x3D4, PROP_HEIGHT, 240.0), (0x3DC, PROP_WIDTH, 240.0))
HIDDEN_SIZE = 1.0

# Text block property runs. FontSize records are inside the contiguous run
# [CharacterSpacing, ConstrainContentHeight, FontSize, LineSpacing, Overflow,
# HAlign, VAlign, WordWrap]; the first run carries the String1 binding
# (336 + 269) at 0x9A4, the second carries String2 (336 + 270) at 0xB7A.
FIRST_FONT_SIZE = (0x8DD, 40.0, 52.0)   # String1 row: current lyric line
SECOND_FONT_SIZE = (0xABB, 29.0, 33.0)  # String2 row: paired lyric line

# Prefab instance defaults right after the Data source URL:
# prop269 + u32 len 30 + "知否知否应是绿肥红瘦"; prop270 + u32 len 9 + "陈奕迅".
FIRST_DEFAULT = (PROP_STRING1, 0x4B, "知否知否应是绿肥红瘦".encode("utf-8"))
SECOND_DEFAULT = (PROP_STRING2, 0x71, "陈奕迅".encode("utf-8"))
NEW_FIRST_DEFAULT = "歌词卡片等待音乐播放".encode("utf-8")  # 10 CJK = 30 bytes
NEW_SECOND_DEFAULT = "无歌词".encode("utf-8")            # 3 CJK = 9 bytes

# Records that must remain untouched for the native progress bar.
PROGRESS_BAR = ((0x612, PROP_HEIGHT, 8.0), (0x61A, PROP_WIDTH, 240.0))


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
        value = struct.unpack_from("<f", blob, offset)[0]
        if value != expected:
            raise ValueError(f"Expected cover dimension {expected}, found {value}")
        struct.pack_into("<f", out, offset, HIDDEN_SIZE)
        kind = "height" if prop == PROP_HEIGHT else "width"
        edits.append({"offset": hex(offset), "property": prop, "kind": kind,
                      "from": expected, "to": HIDDEN_SIZE})

    for offset, (value_pos, expected_size, new_size) in enumerate(
        (FIRST_FONT_SIZE, SECOND_FONT_SIZE)
    ):
        prop_pos = value_pos - 4
        if struct.unpack_from("<I", blob, prop_pos)[0] != PROP_FONTSIZE:
            raise ValueError(f"Unexpected FontSize property id at {prop_pos:#x}")
        value = struct.unpack_from("<f", blob, value_pos)[0]
        if value != expected_size:
            raise ValueError(
                f"Expected row {offset + 1} font size {expected_size}, found {value}"
            )
        struct.pack_into("<f", out, value_pos, new_size)
        edits.append({"offset": hex(value_pos), "property": PROP_FONTSIZE,
                      "kind": f"row{offset + 1}-fontsize",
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

    # Assert, but do not modify, the native progress bar size records.
    for offset, prop, expected in PROGRESS_BAR:
        if struct.unpack_from("<I", blob, offset - 4)[0] != prop:
            raise ValueError(f"Unexpected progress bar property at {offset:#x}")
        if struct.unpack_from("<f", blob, offset)[0] != expected:
            raise ValueError("Unexpected progress bar size")
    # String1/String2 bindings and Text block markers must be untouched.
    for value_pos, expected in ((FIRST_FONT_SIZE[0], PROP_FONTSIZE),):
        assert struct.unpack_from("<I", blob, value_pos - 4)[0] == expected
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
if MUSIC not in by_name or TRIP not in by_name:
    raise ValueError("Expected Music and Trip prefabs were not found")
if by_name[MUSIC]["flags"] != 0 or by_name[TRIP]["flags"] != 0:
    raise ValueError("Expected uncompressed Music and Trip prefabs")

payloads = {
    entry["name"]: source[entry["offset"] : entry["offset"] + entry["length"]]
    for entry in entries
}
music_blob, prefab_edits = patch_music_prefab(payloads[MUSIC])
payloads[TRIP] = music_blob
for selector_name in SELECTOR_NAMES:
    if selector_name not in payloads:
        raise ValueError(f"Missing selector prefab {selector_name}")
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
# The patched copy must hide both covers, enlarge both bound lyric rows, and
# keep the native progress bar and both DataLayer bindings intact.
for offset, _, _ in COVER_SIZES:
    if struct.unpack_from("<f", trip_slot, offset)[0] != HIDDEN_SIZE:
        raise ValueError("Cover is not collapsed in the deployed slot")
if struct.unpack_from("<f", trip_slot, FIRST_FONT_SIZE[0])[0] != FIRST_FONT_SIZE[2]:
    raise ValueError("Lyric row 1 font size missing in the deployed slot")
if struct.unpack_from("<f", trip_slot, SECOND_FONT_SIZE[0])[0] != SECOND_FONT_SIZE[2]:
    raise ValueError("Lyric row 2 font size missing in the deployed slot")
if trip_slot.count(struct.pack("<II", 336, PROP_STRING1)) != 1 or trip_slot.count(
    struct.pack("<II", 336, PROP_STRING2)
) != 1:
    raise ValueError("Lyric string bindings missing in the deployed slot")
for offset, prop, expected in PROGRESS_BAR:
    if struct.unpack_from("<f", trip_slot, offset)[0] != expected:
        raise ValueError("Progress bar size changed unexpectedly")
# The untouched original Music prefab must still carry its 240 covers and
# factory fonts so the factory Music card keeps its current behavior.
music_slot = candidate[
    check_by_name[MUSIC]["offset"] : check_by_name[MUSIC]["offset"]
    + check_by_name[MUSIC]["length"]
]
if music_slot != payloads[MUSIC]:
    raise ValueError("Original Music prefab changed")
if struct.unpack_from("<f", music_slot, COVER_SIZES[0][0])[0] != 240.0:
    raise ValueError("Original Music cover size must remain 240")
for selector_name in SELECTOR_NAMES:
    blob = candidate[
        check_by_name[selector_name]["offset"] : check_by_name[selector_name]["offset"]
        + check_by_name[selector_name]["length"]
    ]
    if NEW_LABEL not in blob or NEW_ICON not in blob:
        raise ValueError(f"Selector label/icon patch missing: {selector_name}")

OUTPUT.write_bytes(candidate)
report = {
    "status": "V4 CANDIDATE; STATICALLY VALIDATED, PENDING LIVE VISUAL CHECK",
    "source": str(SOURCE),
    "source_sha256": sha256(source),
    "output": str(OUTPUT),
    "output_sha256": sha256(candidate),
    "strategy": "Slot 4 (Trip) receives a copy of the original Card_Music prefab with both 240x240 covers collapsed to 1.0 and the two DataLayer-bound lyric rows (String1/String2) enlarged to font sizes 52 and 33. Kanzi renders the lyric text natively with Xpeng-Bold/Xpeng-Medium styles and native day/night state managers; the head unit sends no image.",
    "changes": {
        "trip_slot_prefab": "Card_Music copy: covers hidden, lyric rows enlarged",
        "prefab_edits": prefab_edits,
        "progress_bar": "native BarValue/progress rendering untouched (H=8, W=240)",
        "bindings": {
            "row1": "DataLayer.Card.Music.String1 = current lyric line",
            "row2": "DataLayer.Card.Music.String2 = paired lyric line",
        },
        "selector_label": {"from": "里程", "to": "歌词"},
        "selector_icon": {"from": OLD_ICON.decode(), "to": NEW_ICON.decode()},
        "selector_prefabs": list(SELECTOR_NAMES),
        "original_music_prefab": "unchanged (factory Music card keeps its layout)",
    },
    "static_validation": "KZBF header and 446-entry directory parse; all non-target resource payloads byte-identical; Trip slot contains the patched Music prefab with both covers collapsed, both lyric rows enlarged, both String1/String2 bindings and the native progress bar verified; the untouched original Music prefab still carries 240 covers; all selector resources contain the new label and media icon URL.",
    "unvalidated": [
        "Kanzi runtime rendering with covers collapsed (row spacing and vertical position)",
        "row 1 at y=470 / row 2 at y=537 remain in the lower card half; a follow-up same-length transform edit can move them upward once a photo confirms the anchor semantics",
        "whether the Text/None idle strings (随时随地 / 听我想听的声音) remain hidden while lyrics stream",
        "long lyric line wrapping with the enlarged font size",
    ],
}
REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Wrote offline candidate: {OUTPUT}")
print(f"SHA256: {report['output_sha256']}")
print("Static validation passed. Not deployed.")
