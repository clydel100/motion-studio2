import json,subprocess as sp,numpy as np
S=json.load(open("segs.json"));SR=48000
raw=np.frombuffer(sp.run("ffmpeg -v error -i raw.mp4 -af highpass=f=75,aresample=48000 -ac 1 -f f32le -",shell=True,capture_output=True).stdout,np.float32)
o=[];fd=int(.010*SR);r=np.sin(np.linspace(0,np.pi/2,fd))**2
for a,b in S:
  n=(b-a)*SR//24;x=raw[a*SR//24:a*SR//24+n].copy();x=np.pad(x,(0,n-len(x)));x[:fd]*=r;x[-fd:]*=r[::-1];o.append(x)
v=np.concatenate(o);print(len(v)/SR);v.astype(np.float32).tofile("v.f32")
