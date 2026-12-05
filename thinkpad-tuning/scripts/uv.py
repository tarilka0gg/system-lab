#!/usr/bin/env python3
# usage: uv.py read | uv.py set <mV core> <mV cache>   (planes 0=core 2=cache; same offset needed on both on Skylake+)
import os,struct,sys
def wr(cpu,v):
    f=os.open("/dev/cpu/%d/msr"%cpu,os.O_WRONLY); os.pwrite(f,struct.pack("<Q",v),0x150); os.close(f)
def rd(cpu):
    f=os.open("/dev/cpu/%d/msr"%cpu,os.O_RDONLY); v=struct.unpack("<Q",os.pread(f,8,0x150))[0]; os.close(f); return v
def get(plane):
    wr(0,(1<<63)|(plane<<40)|(0x10<<32)); v=rd(0)
    o=(v>>21)&0x7ff
    if o>0x3ff: o-=0x800
    return round(o/1.024,1)
def put(plane,mv):
    o=(round(mv*1.024)&0x7ff)<<21
    wr(0,(1<<63)|(plane<<40)|(0x11<<32)|o)
if sys.argv[1]=="set":
    put(0,float(sys.argv[2])); put(2,float(sys.argv[3]))
print("core %s mV, cache %s mV"%(get(0),get(2)))
