"""Full Card_Music prefab walker: node grammar per kzb-re/NOTES.md progress 5.

Grammar (all reads unaligned):
  node   := name(4) tag(4) meta(4) props(bag) propBinds(bag) childCount(4)
            children(node*) bindings(4 + binding*) objects(4 + object*)
            stateString(4)
  props  := count(4) count*( pid(4) value )
  propBind := count(4) count*( pid(4) len(4) bytes(len) )
  binding:= target(4) a(4) b(4) c(4)
            n1(4) n1*( string(4) propType(4) u32(4) )
            n2(4) n2*( string(4) )
            n3(4) n3*(variant)
            n4(4) n4*( kind(4) + kind==0 ? 9*u32 : <todo> )

Run: python3 kzbwalk.py [prefab]  -> prints node tree and asserts EOF.
"""
import struct
import sys
import json
import pathlib

BASE = pathlib.Path(__file__).resolve().parents[1]
KZB = BASE / 'icm-root/app/hmi/bin/card.kzb'
DIR = BASE / 'icm-root/app/hmi/bin/card-inspection/directory.json'

# empirically measured prop encodings (see NOTES '已实测的属性类型速查')
F32 = {21, 22, 78, 80, 273, 275, 281, 282}
U32 = {115, 263, 264, 274, 277, 278, 279, 286, 287, 288}
SIZED = {7, 32, 76, 77, 79, 117, 118, 212, 222, 269, 270, 276}
SRT = {20}
VEC2 = {123}


class Walker:
    def __init__(self, pay, strs):
        self.pay = pay
        self.strs = strs
        self.unknown_props = {}

    def u32(self, o):
        return struct.unpack_from('<I', self.pay, o)[0]

    def f32(self, o):
        return struct.unpack_from('<f', self.pay, o)[0]

    def s(self, i):
        return self.strs[i] if 0 <= i < len(self.strs) else f'<oob {i}>'

    def prop(self, o):
        """Return (pid, value, new_offset)."""
        pay = self.pay
        pid = self.u32(o)
        o += 4
        if pid in SRT:
            v = struct.unpack_from('<5f', pay, o)
            return pid, ('SRT',) + v, o + 20
        if pid in VEC2:
            v = struct.unpack_from('<2f', pay, o)
            return pid, v, o + 8
        if pid in F32:
            return pid, self.f32(o), o + 4
        if pid in U32:
            return pid, self.u32(o), o + 4
        if pid in SIZED:
            ln = self.u32(o)
            o += 4
            return pid, pay[o:o + ln].decode('utf-8', 'replace'), o + ln
        raise ValueError(f'unknown property {pid} at {o - 4:#x}')

    def binding(self, o, depth):
        pay = self.pay
        start = o
        target = self.u32(o)
        o += 4
        a, b, c = self.u32(o), self.u32(o + 4), self.u32(o + 8)
        o += 12
        n1 = self.u32(o)
        o += 4
        items1 = []
        for _ in range(n1):
            st, pt, x = self.u32(o), self.u32(o + 4), self.u32(o + 8)
            items1.append((self.s(st), pt, x))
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
                fields = [self.u32(o + 4 * i) for i in range(9)]
                items4.append(('k0',) + tuple(fields))
                o += 36
            elif kind == 1:
                raise ValueError(f'kind=1 item not decoded at {o - 4:#x}')
            else:
                raise ValueError(f'unknown kind {kind} at {o - 4:#x}')
        return dict(target=target, abc=(a, b, c), n1=items1, n2=items2,
                    n3=variants, n4=items4, start=start, end=o, size=o - start), o

    VARIANT_FIXED = {0: 4, 1: 4, 2: 4, 3: 16, 4: 8, 5: 12, 6: 16,
                     7: 36, 8: 64, 12: 20, 13: 40}

    def variant(self, o):
        pay = self.pay
        t = self.u32(o)
        o += 4
        if t in self.VARIANT_FIXED:
            n = self.VARIANT_FIXED[t]
            return ('v', t, pay[o:o + n].hex()), o + n
        if t in (9, 11):
            ln = self.u32(o)
            o += 4
            return ('vstr', t, pay[o:o + ln].decode('utf-8', 'replace')), o + ln
        if t == 10:
            ln = self.u32(o)
            o += 4
            return ('vinline', t, pay[o:o + ln].decode('utf-8', 'replace')), o + ln
        raise ValueError(f'unknown variant type {t} at {o - 4:#x}')

    def node(self, o, depth, path):
        start_off = o
        pay = self.pay
        name_i, tag_i, meta = self.u32(o), self.u32(o + 4), self.u32(o + 8)
        o += 12
        nprops = self.u32(o)
        o += 4
        props = []
        for _ in range(nprops):
            pid, v, o = self.prop(o)
            props.append((pid, v))
        nb = self.u32(o)
        o += 4
        propbinds = []
        for _ in range(nb):
            pid = self.u32(o)
            ln = self.u32(o + 4)
            propbinds.append((pid, pay[o + 8:o + 8 + ln].decode('utf-8', 'replace')))
            o += 8 + ln
        nchild = self.u32(o)
        o += 4
        kids = []
        for i in range(nchild):
            o = self.node(o, depth + 1, path + [self.s(name_i)])
            kids.append(len(kids))
        nbind = self.u32(o)
        o += 4
        binds = []
        for _ in range(nbind):
            b, o = self.binding(o, depth)
            binds.append(b)
        nobj = self.u32(o)
        o += 4
        objs = []
        for _ in range(nobj):
            meta_o = self.u32(o)
            nm = self.s(self.u32(o + 4))
            objs.append((meta_o, nm))
            raise ValueError(f'extra object not decoded at {o:#x}')
        state = self.s(self.u32(o))
        o += 4
        label = '  ' * depth + (self.s(name_i) or '<anon>')
        ptxt = ', '.join(f'{pid}={v}' if not isinstance(v, tuple) else f'{pid}=SRT{v}'
                         for pid, v in props)
        btxt = '; '.join(f'bind{bb["target"]}<-{bb["n1"]}' for bb in binds)
        print(f'{start_off:#7x} {label}  meta={meta} props[{ptxt}] '
              f'pb={propbinds} kids={nchild} binds[{btxt}] state={state!r}')
        return o


def o_start(o, w):
    return ''


def load():
    directory = json.loads(DIR.read_text())['entries']
    kzb = KZB.read_bytes()

    def blob(name):
        e = next(x for x in directory if x['name'] == name)
        return kzb[e['offset']:e['offset'] + e['length']]

    def names(b):
        n = struct.unpack_from('<I', b, 0)[0]
        pos = 4
        out = []
        for _ in range(n):
            z = b.index(0, pos)
            out.append(b[pos:z].decode('utf-8', 'replace'))
            pos = z + 1
        return out
    return blob, names(blob('/$strings'))


if __name__ == '__main__':
    blob, strs = load()
    target = sys.argv[1] if len(sys.argv) > 1 else '/Prefabs/Card_Music'
    pay = blob(target)
    w = Walker(pay, strs)
    base = 4
    end = w.node(base, 0, [])
    print(f'\nconsumed {end:#x} of {len(pay):#x} bytes')
    if end != len(pay):
        print('MISMATCH: trailing bytes', pay[end:end + 32].hex())
