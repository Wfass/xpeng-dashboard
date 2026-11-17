import importlib.util, sys
spec = importlib.util.spec_from_file_location('armdis', 'kzb-re/armdis.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
b = m.Bin()
for spec_arg in sys.argv[1:]:
    if spec_arg.startswith('0x'):
        addr, size = spec_arg.split('+')
        print(f'==== {addr} ====')
        for l in b.dis_addr(int(addr,16), int(size.split('+')[1],16)): print(l)
    else:
        print('====', spec_arg, '====')
        for l in b.dis(spec_arg): print(l)
