"""KZB payload object-graph decoder (work in progress).

Reference: ECluster kanzi::KzbMemoryParser disassembly (kzb-re/).
All reads little-endian u32; strings are dictionary indices (0xFFFFFFFF=null)
or sized inline (u32 len + bytes). Metaclass ids are FILE-LOCAL
(0..len(metaclass_dict)); object header observed in Card_Music:
  u32 name (string dict index), u32 tag 0xDD, u32 metaclass
"""
import struct, json

class Reader:
    def __init__(self, data, start=0):
        self.d = data; self.p = start
    def u32(self):
        v = struct.unpack_from('<I', self.d, self.p)[0]; self.p += 4; return v
    def f32(self):
        v = struct.unpack_from('<f', self.d, self.p)[0]; self.p += 4; return v
    def peek(self):
        return struct.unpack_from('<I', self.d, self.p)[0]
    def skip(self, n): self.p += n
    def remaining(self): return len(self.d) - self.p

BASE = 'research/icm-root/app/hmi/bin/card-inspection/'
def parse_names(data):
    n = struct.unpack_from('<I', data, 0)[0]; pos = 4; out = []
    for _ in range(n):
        end = data.index(0, pos); out.append(data[pos:end].decode('utf-8')); pos = end + 1
    return out

props = parse_names(open(BASE + '_$property_dictionary.bin', 'rb').read())
metas = parse_names(open(BASE + '_$metaclass_dictionary.bin', 'rb').read())
strs = parse_names(open(BASE + '_$strings.bin', 'rb').read())

NULL = 0xFFFFFFFF
TAG = 0xDD

def name_of(i): return strs[i] if 0 <= i < len(strs) else f'<str{i}>'
def meta_of(i): return metas[i] if 0 <= i < len(metas) else f'<meta{i}>'
def prop_of(i): return props[i] if 0 <= i < len(props) else f'<prop{i}>'

def walk(r, depth=0, limit=40):
    """Try the hypothesized node record; print every field with annotation."""
    ind = '  ' * depth
    start = r.p
    name = r.u32(); tag = r.u32(); meta = r.u32()
    print(f'{ind}[{start:#x}] node name={name_of(name) if name!=NULL else "null"} tag={tag:#x} meta={meta_of(meta)}')
    if depth > 12 or limit == 0:
        r.skip(64); return
    # after header: property section (u32 count, then id+variant)... unknown
    # print raw following u32s so we can infer framing
    stop = min(r.p + 48, len(r.d))
    while r.p < stop:
        v = r.u32()
        note = ''
        if 0 < v < len(props): note = ' ' + prop_of(v)
        if v == NULL: note = ' null'
        print(f'{ind}  +{r.p-4-start:#x} u32 {v} {v:#x}{note}')

data = open(BASE + '_Prefabs_Card_Music.bin', 'rb').read()
walk(Reader(data))
