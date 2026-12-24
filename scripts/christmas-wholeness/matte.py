# usage: matte.py start end ; writes alpha (8-bit gray) + fgr (rgb) raw into lossless mkv
import onnxruntime as o,numpy as np,subprocess as sp,sys
a,b=int(sys.argv[1]),int(sys.argv[2]);warm=max(0,a-12)
so=o.SessionOptions();so.intra_op_num_threads=2
s=o.InferenceSession("models/rvm.onnx",so)
rd=sp.Popen(f"ffmpeg -v error -i raw.mp4 -vf select='between(n\\,{warm}\\,{b-1})' -fps_mode passthrough -f rawvideo -pix_fmt rgb24 -",shell=True,stdout=sp.PIPE)
def w(n,pf,enc): return sp.Popen(f"ffmpeg -v error -y -f rawvideo -pix_fmt {pf} -s 720x1280 -r 24 -i - {enc} {n}",shell=True,stdin=sp.PIPE)
A=w(f"al_{a}.mkv","gray","-c:v ffv1 -threads 1");G=w(f"fg_{a}.mkv","rgb24","-c:v libx264rgb -qp 6 -preset ultrafast -threads 1")
r=[np.zeros((1,1,1,1),np.float32)]*4;d=np.array([0.4],np.float32)
for i in range(warm,b):
  f=np.frombuffer(rd.stdout.read(1280*720*3),np.uint8).reshape(1280,720,3)
  fg,p,*r=s.run(None,{'src':(f.astype(np.float32)/255).transpose(2,0,1)[None],'r1i':r[0],'r2i':r[1],'r3i':r[2],'r4i':r[3],'downsample_ratio':d})
  if i>=a:
    A.stdin.write((p[0,0]*255+.5).astype(np.uint8).tobytes());G.stdin.write((fg[0].transpose(1,2,0)*255+.5).clip(0,255).astype(np.uint8).tobytes())
for x in(A,G):x.stdin.close();x.wait()
print("done",a,b)
