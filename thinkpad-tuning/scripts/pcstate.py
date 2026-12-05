#!/usr/bin/env python3
# pkg/core C-state residency over an interval, from MSRs (TSC-relative %)
import os,struct,sys,time
def rd(cpu,a):
    f=os.open("/dev/cpu/%d/msr"%cpu,os.O_RDONLY); v=struct.unpack("<Q",os.pread(f,8,a))[0]; os.close(f); return v
PKG={"PC2":0x60D,"PC3":0x3F8,"PC6":0x3F9,"PC7":0x3FA,"PC8":0x630,"PC9":0x631,"PC10":0x632}
CORE={"CC3":0x3FC,"CC6":0x3FD,"CC7":0x3FE}
T=float(sys.argv[1]) if len(sys.argv)>1 else 20
cpus=[int(c[3:]) for c in os.listdir("/sys/devices/system/cpu") if c.startswith("cpu") and c[3:].isdigit() and (c=="cpu0" or open(f"/sys/devices/system/cpu/{c}/online").read().strip()=="1")]
cpus=[0]+[c for c in cpus if c!=0]
R="/sys/class/powercap/intel-rapl:0/energy_uj"
def snap():
    s={k:rd(0,a) for k,a in PKG.items()}; s["tsc"]=rd(0,0x10)
    for c in cpus:
        for k,a in CORE.items(): s[f"{k}@{c}"]=rd(c,a)
        s[f"tsc@{c}"]=rd(c,0x10)
    s["e"]=int(open(R).read()); return s
a=snap(); time.sleep(T); b=snap()
dt=b["tsc"]-a["tsc"]
print("pkg %.2f W | "%((b["e"]-a["e"])/T/1e6)+" ".join("%s %.1f%%"%(k,100*(b[k]-a[k])/dt) for k in PKG))
for c in cpus:
    d=b[f"tsc@{c}"]-a[f"tsc@{c}"]
    print(f"  cpu{c}: "+" ".join("%s %.1f%%"%(k,100*(b[f'{k}@{c}']-a[f'{k}@{c}'])/d) for k in CORE))
