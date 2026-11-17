import importlib.util,sys
spec=importlib.util.spec_from_file_location('armdis','kzb-re/armdis.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
b=m.Bin()
addr,size=sys.argv[1].split(':')
for l in b.dis_addr(int(addr,16),int(size,16)): print(l)
