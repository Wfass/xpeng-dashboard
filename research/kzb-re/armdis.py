"""ARM32 disassembler helper for the ECluster ELF."""
import sys, os
from elftools.elf.elffile import ELFFile
from capstone import *

ECL = 'icm-root/app/hmi/bin/ECluster'
class Bin:
    def __init__(self, path=ECL):
        self.f = open(path, 'rb')
        self.e = ELFFile(self.f)
        self.sym = self.e.get_section_by_name('.symtab')
        self.funcs = {}
        self.by_addr = []
        for s in self.sym.iter_symbols():
            if s['st_info']['type'] == 'STT_FUNC' and s['st_size'] > 0 and s.name not in self.funcs:
                self.funcs[s.name] = (s['st_value'], s['st_size'])
                self.by_addr.append((s['st_value'], s['st_size'], s.name))
        self.by_addr.sort()
        self.md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
        self.md.detail = True
        self.text = next(s for s in self.e.iter_sections() if s.name == '.text')
        self.text_addr = self.text['sh_addr']
        self.text_data = self.text.data()
    def bytes_at(self, addr, size):
        off = addr - self.text_addr
        if off < 0 or off + size > len(self.text_data):
            return None
        return self.text_data[off:off+size]
    def find(self, name_sub):
        import re
        p = re.compile(name_sub)
        return [(a, sz, n) for a, sz, n in self.by_addr if p.search(n)]
    def func_at(self, addr):
        import bisect
        addrs = [a for a, _, _ in self.by_addr]
        i = bisect.bisect_right(addrs, addr) - 1
        if i >= 0:
            a, sz, n = self.by_addr[i]
            if a <= addr < a + sz:
                return (a, sz, n)
        return None
    def dis(self, name, max_lines=None):
        addr, size = self.funcs[name]
        code = self.bytes_at(addr, size)
        lines = []
        for ins in self.md.disasm(code, addr):
            target = ''
            if ins.id == 19:  # bl
                ops = ins.op_str
                if ops.startswith('#'):
                    t = int(ops[1:], 16)
                    f = self.func_at(t)
                    target = '  ; -> ' + (f[2] if f else hex(t))
            lines.append(f'{ins.address:#x}  {ins.mnemonic}\t{ins.op_str}{target}')
            if max_lines and len(lines) >= max_lines:
                lines.append(f'... truncated at {max_lines}')
                break
        return lines

    def dis_addr(self, addr, size):
        code = self.bytes_at(addr, size)
        out = []
        for ins in self.md.disasm(code, addr):
            out.append(f'{ins.address:#x}  {ins.mnemonic}\t{ins.op_str}')
        return out

if __name__ == '__main__':
    b = Bin()
    for name in sys.argv[1:]:
        print('====', name, '====')
        for line in b.dis(name):
            print(line)
