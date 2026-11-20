import struct, sys

path = sys.argv[1]
data = open(path, 'rb').read()
e_shoff = struct.unpack_from('<I', data, 0x20)[0]
e_shentsize, e_shnum = struct.unpack_from('<HH', data, 0x2e)
names = ['name','type','flags','addr','offset','size','link','info','align','entsize']
sections = [dict(zip(names, struct.unpack_from('<10I', data, e_shoff + i*e_shentsize)))
            for i in range(e_shnum)]
shstr_off = sections[struct.unpack_from('<H', data, 0x32)[0]]['offset']
def tstr(tab_off, i):
    j = tab_off + i
    k = data.index(b'\0', j)
    return data[j:k].decode()
byname = {tstr(shstr_off, s['name']): s for s in sections}
dynstr_off = byname['.dynstr']['offset']
def dynstr(i): return tstr(dynstr_off, i)

vn = byname.get('.gnu.version_r')
verdefs = {}
if vn:
    p = vn['offset']
    while True:
        vn_version, vn_cnt, vn_file, vn_aux, vn_next = struct.unpack_from('<HHIII', data, p)
        fn = dynstr(vn_file)
        q = p + vn_aux
        for _ in range(vn_cnt):
            vda_hash, vda_flags, vda_other, vda_name, vda_next = struct.unpack_from('<IHHII', data, q)
            verdefs[vda_other & 0xffff] = fn + '@' + dynstr(vda_name)
            q += vda_next
        if vn_next == 0: break
        p += vn_next
print('needed versions:', sorted(set(verdefs.values())))

dyn = byname['.dynsym']; vs = byname.get('.gnu.version')
n = dyn['size'] // 16
vers = struct.unpack_from('<%dH' % n, data, vs['offset']) if vs else [0]*n
wanted = {'clock_gettime','gettimeofday','usleep','nanosleep'}
for i in range(n):
    st_name, st_value, st_size, st_info, st_other, st_shndx = struct.unpack_from('<IIIBBH', data, dyn['offset'] + i*16)
    if st_shndx != 0:
        continue
    j = dynstr_off + st_name
    nm = data[j:data.index(b'\0', j)].decode()
    if nm in wanted:
        v = vers[i] & 0x7fff
        print(f'{nm:16s} versym={v} -> {verdefs.get(v, "UNVERSIONED")}')
