#!/usr/bin/env python3
# uvplane.py read | set <plane> <mV>   planes: 0 core, 1 gpu, 2 cache, 3 uncore(never), 4 analogio(never)
import os,struct,sys
def wr(v):
    f=os.open("/dev/cpu/0/msr",os.O_WRONLY); os.pwrite(f,struct.pack("<Q",v),0x150); os.close(f)
def rd():
    f=os.open("/dev/cpu/0/msr",os.O_RDONLY); v=struct.unpack("<Q",os.pread(f,8,0x150))[0]; os.close(f); return v
def get(p):
    wr((1<<63)|(p<<40)|(0x10<<32)); o=(rd()>>21)&0x7ff
    return round((o-0x800 if o>0x3ff else o)/1.024,1)
if sys.argv[1]=="set":
    p=int(sys.argv[2]); assert p in (0,1,2), "only core/gpu/cache allowed"
    wr((1<<63)|(p<<40)|(0x11<<32)|((round(float(sys.argv[3])*1.024)&0x7ff)<<21))
print("core %s  gpu %s  cache %s mV"%(get(0),get(1),get(2)))
