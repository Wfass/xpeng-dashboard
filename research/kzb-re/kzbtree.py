"""Structured KZB prefab parser (grammar per kzb-re/NOTES.md progress 6).

Returns a full node tree with byte offsets so generators can edit in place and
assert structure. Verified: parses /Prefabs/Card_Music consuming exactly the
payload length.

Node grammar (all reads unaligned):
  node      := name(4) tag(4=0xDD) meta(4) props propBindings
               childCount(4) children(node*) bindings objects stateString(4)
  props     := count(4) count*( pid(4) value )
  propBind  := count(4) count*( pid(4) len(4) bytes(len) )
  binding   := target(4) a(4) b(4) c(4)
               n1(4) n1*( path(4) propType(4) u32(4) )
               n2(4) n2*( string(4) )
               n3(4) n3*( type(4) + payload )
               n4(4) n4*( kind(4) + kind==0 ? 9*u32 : ... )
"""
import json
import pathlib
import struct

ROOT = pathlib.Path(__file__).resolve().parents[2]
KZB = ROOT / 'research/icm-root/app/hmi/bin/card.kzb'
DIR = ROOT / 'research/icm-root/app/hmi/bin/card-inspection/directory.json'

F32 = {21, 22, 78, 80, 273, 275, 281, 282}
U32 = {115, 263, 264, 274, 277, 278, 279, 286, 287, 288}
SIZED = {7, 32, 76, 77, 79, 117, 118, 212, 222, 269, 270, 276}
SRT = {20}
VEC2 = {123}
VARIANT_FIXED = {0: 4, 1: 4, 2: 4, 3: 16, 4: 8, 5: 12, 6: 16,
                 7: 36, 8: 64, 12: 20, 13: 40}


class ParseError(Exception):
    pass


class Parser:
    def __init__(self, pay, strs):
        self.pay = pay
        self.strs = strs

    def u32(self, o):
        return struct.unpack_from('<I', self.pay, o)[0]

    def f32(self, o):
        return struct.unpack_from('<f', self.pay, o)[0]

    def s(self, i):
        return self.strs[i] if 0 <= i < len(self.strs) else f'<oob {i}>'

    def prop(self, o):
        pid = self.u32(o)
        o += 4
        kind = 'u32'
        if pid in SRT:
            v, kind, o = tuple(struct.unpack_from('<5f', self.pay, o)), 'srt', o + 20
        elif pid in VEC2:
            v, kind, o = tuple(struct.unpack_from('<2f', self.pay, o)), 'vec2', o + 8
        elif pid in F32:
            v, kind, o = self.f32(o), 'f32', o + 4
        elif pid in U32:
            v = self.u32(o)
            o += 4
        elif pid in SIZED:
            ln = self.u32(o)
            o += 4
            v, kind, o = self.pay[o:o + ln].decode('utf-8', 'replace'), 'str', o + ln
        else:
            raise ParseError(f'unknown property {pid} at {o - 4:#x}')
        return dict(id=pid, kind=kind, value=v, at=o, header=pinfo(o, pid, kind)), o

    def variant(self, o):
        t = self.u32(o)
        o += 4
        if t in VARIANT_FIXED:
            n = VARIANT_FIXED[t]
            return dict(type=t, raw=self.pay[o:o + n]), o + n
        if t in (9, 11, 10):
            ln = self.u32(o)
            o += 4
            return dict(type=t, value=self.pay[o:o + ln]), o + ln
        raise ParseError(f'unknown variant type {t} at {o - 4:#x}')

    def binding(self, o):
        start = o
        target = self.u32(o)
        o += 4
        abc = (self.u32(o), self.u32(o + 4), self.u32(o + 8))
        o += 12
        n1 = self.u32(o)
        o += 4
        items1 = []
        for _ in range(n1):
            path, ptype, extra = self.u32(o), self.u32(o + 4), self.u32(o + 8)
            items1.append(dict(path=self.s(path), prop=ptype, extra=extra,
                               path_at=o, prop_at=o + 4))
            o += 12
        n2 = self.u32(o)
        o += 4
        items2 = [self.s(self.u32(o + 4 * i)) for i in range(n2)]
        o += 4 * n2
        n3 = self.u32(o)
        o += 4
        variants = []
        for _ in range(n3):
            v, o = self.variant(o)
            variants.append(v)
        n4 = self.u32(o)
        o += 4
        items4 = []
        for _ in range(n4):
            kind = self.u32(o)
            o += 4
            if kind == 0:
                items4.append(dict(kind=0, fields=[self.u32(o + 4 * i) for i in range(9)]))
                o += 36
            else:
                raise ParseError(f'kind {kind} item not decoded at {o - 4:#x}')
        return dict(target=target, abc=abc, n1=items1, n2=items2, n3=variants,
                    n4=items4, start=start, end=o), o

    def node(self, o, depth=0):
        start = o
        name_i, tag, meta = self.u32(o), self.u32(o + 4), self.u32(o + 8)
        if tag != 0xDD:
            raise ParseError(f'bad tag {tag:#x} at {o + 4:#x}')
        o += 12
        nprops = self.u32(o)
        props_header = o
        o += 4
        props = []
        for _ in range(nprops):
            p, o = self.prop(o)
            props.append(p)
        nb = self.u32(o)
        o += 4
        propbinds = []
        for _ in range(nb):
            pid, ln = self.u32(o), self.u32(o + 4)
            propbinds.append(dict(target=pid,
                                  value=self.pay[o + 8:o + 8 + ln].decode('utf-8', 'replace'),
                                  at=o))
            o += 8 + ln
        child_count_at = o
        nchild = self.u32(o)
        o += 4
        kids = []
        for _ in range(nchild):
            k, o = self.node(o, depth + 1)
            kids.append(k)
        bindings_at = o
        nbind = self.u32(o)
        o += 4
        binds = []
        for _ in range(nbind):
            b, o = self.binding(o)
            binds.append(b)
        nobj = self.u32(o)
        objects_at = o
        o += 4
        if nobj:
            raise ParseError(f'{nobj} extra objects not decoded at {objects_at:#x}')
        state_at = o
        state = self.s(self.u32(o))
        o += 4
        return dict(name=self.s(name_i), name_index=name_i, meta=meta, props=props,
                    propbinds=propbinds, kids=kids, child_count=nchild,
                    child_count_at=child_count_at, bindings=binds,
                    bindings_at=bindings_at, objects_at=objects_at,
                    state=state, state_at=state_at, start=start, end=o,
                    depth=depth), o


def pinfo(after, pid, kind):
    return dict(pid=pid, kind=kind, at=after)


def load(blob_name='/Prefabs/Card_Music', kzb_path=KZB, dir_path=DIR):
    directory = json.loads(dir_path.read_text())['entries']
    data = kzb_path.read_bytes()

    def blob(name):
        e = next(x for x in directory if x['name'] == name)
        return data[e['offset']:e['offset'] + e['length']]

    sb = blob('/$strings')
    n = struct.unpack_from('<I', sb, 0)[0]
    pos = 4
    strs = []
    for _ in range(n):
        z = sb.index(0, pos)
        strs.append(sb[pos:z].decode('utf-8', 'replace'))
        pos = z + 1
    return blob(blob_name), strs


def parse(pay, strs):
    p = Parser(pay, strs)
    root, end = p.node(4)
    if end != len(pay):
        raise ParseError(f'payload not fully consumed: {end:#x} of {len(pay):#x}')
    return root


def walk_all(node, fn, parent=None):
    fn(node, parent)
    for kid in node['kids']:
        walk_all(kid, fn, node)


def find(node, name):
    hits = []
    walk_all(node, lambda n, p: hits.append(n) if n['name'] == name else None)
    return hits


def prop(node, pid):
    for p in node['props']:
        if p['id'] == pid:
            return p
    return None


def dump(node, indent=0):
    pad = '  ' * indent
    props = ', '.join(f"{p['id']}={p['value']}" for p in node['props'])
    binds = '; '.join(f"bind{b['target']}<-{b['n1'][0]['path']}.{b['n1'][0]['prop']}"
                      if b['n1'] else f'bind{b["target"]}<-?' for b in node['bindings'])
    print(f"{pad}{node['start']:#06x}..{node['end']:#06x} {node['name']!r} "
          f"meta={node['meta']} props[{props}] pb={[x['target'] for x in node['propbinds']]} "
          f"kids={len(node['kids'])} binds[{binds}] state={node['state']!r}")
    for kid in node['kids']:
        dump(kid, indent + 1)


if __name__ == '__main__':
    import sys
    pay, strs = load(sys.argv[1] if len(sys.argv) > 1 else '/Prefabs/Card_Music')
    dump(parse(pay, strs))
