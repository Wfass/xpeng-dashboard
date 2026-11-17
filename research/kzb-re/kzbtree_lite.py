"""List the node-name tree of a KZB prefab payload using the structural marker scan.

Grammar evidence (kzb-re/NOTES.md): the parser does NOT require 4-byte
alignment. Universal object header = [u32 name(string idx)][u32 0xDD tag-string
(entry 221 = empty string, loadPrefabNode's second loadString)][u32 metaclass],
followed by dynamic properties, then a child count and inline child headers in
document order. Each sibling ends with its own trailing 0xDD (state-manager
empty string), which is why child headers appear one DD late in a naive scan:
`...[0xDD prev-end][name][0xDD][meta]...`. Root is `[u32 0][name][0xDD][meta]`.

Prints byte offset, meta id and node name in document order — enough to
cross-check that every known patch offset lives inside the expected node's byte
range. Property values are NOT decoded (needs the propId->type table first).
"""
import struct, sys, json, pathlib

BASE = pathlib.Path(__file__).resolve().parents[1]
KZB = BASE / 'icm-root/app/hmi/bin/card.kzb'
DIR = BASE / 'icm-root/app/hmi/bin/card-inspection/directory.json'

def parse_names(b):
    n = struct.unpack_from('<I', b, 0)[0]; pos = 4; out = []
    for _ in range(n):
        e = b.index(0, pos); out.append(b[pos:e].decode('utf-8', 'replace')); pos = e + 1
    return out

def load():
    d = json.load(open(DIR))['entries']
    kzb = KZB.read_bytes()
    def blob(name):
        e = next(x for x in d if x['name'] == name)
        return kzb[e['offset']:e['offset'] + e['length']]
    return parse_names(blob('/$strings')), blob

def main():
    res = sys.argv[1] if len(sys.argv) > 1 else '/Prefabs/Card_Music'
    strs, blob = load()
    pay = blob(res)
    def S(i): return strs[i] if 0 <= i < len(strs) else f'<{i}>'
    print(f'# {res}  ({len(pay)} bytes)')

    # object header at h: pay[h+4] == 0xDD, meta pay[h+8] small, name plausible
    heads = []
    h = 4  # root header starts at 4 (word 0 is a resource-level prefix)
    if struct.unpack_from('<I', pay, h + 4)[0] == 0xDD:
        heads.append(h)
    # scan for the 0xDD tag; candidate header h = j - 4 (name at h)
    pos = 12
    while True:
        j = pay.find(b'\xdd\x00\x00\x00', pos)
        if j < 0: break
        h = j - 4                             # candidate header (name at h)
        if h >= 0 and h + 12 <= len(pay):
            name = struct.unpack_from('<I', pay, h)[0]
            meta = struct.unpack_from('<I', pay, h + 8)[0]
            if name < len(strs) and meta < 64 and (h + 12 <= len(pay)):
                heads.append(h)
        pos = j + 4

    print(f'{heads[0]:#7x}  meta={struct.unpack_from("<I", pay, heads[0]+8)[0]:#5x}  ROOT {S(struct.unpack_from("<I", pay, heads[0])[0])!r}')
    for idx in range(1, len(heads)):
        h = heads[idx]
        stop = heads[idx + 1] if idx + 1 < len(heads) else len(pay)
        name = struct.unpack_from('<I', pay, h)[0]
        meta = struct.unpack_from('<I', pay, h + 8)[0]
        print(f'{h:#7x}..{stop:#7x}  meta={meta:#5x}  {S(name)}')
    print(f'# {len(heads)-1} child headers after root')

if __name__ == '__main__':
    main()
