"""Letter-level transcript. usage: ctc.py audio chars.json  (needs w2v.onnx in the current folder: huggingface.co/Xenova/wav2vec2-base-960h onnx/model.onnx)"""
import sys,json,subprocess,numpy as np,onnxruntime as ort
f=sys.argv[1]
x=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",f,"-ac","1","-ar","16000","-f","f32le","-"],capture_output=True).stdout,np.float32)
V=list("____|ETAONIHSRDLUMWCFGYPBVK'XJQZ")
s=ort.InferenceSession("w2v.onnx"); n=s.get_inputs()[0].name
W=20*16000;P=16000*2;out=[]
for st in range(0,len(x),W):
  a=max(0,st-P);b=min(len(x),st+W+P);c=x[a:b];c=(c-c.mean())/(c.std()+1e-7)
  ids=s.run(None,{n:c[None].astype(np.float32)})[0][0].argmax(-1)
  prev=0
  for i,k in enumerate(ids):
    t=a/16000+i*.02
    if k!=prev and k>3 and st/16000<=t<st/16000+20: out.append((t,V[k]))
    prev=k
if len(sys.argv)>2: json.dump(out,open(sys.argv[2],"w"))
ws=[];cur=""
for t,ch in out:
  if ch=="|":
    if cur: ws.append((t0,t,cur))
    cur=""
  else:
    if not cur:t0=t
    cur+=ch
if cur: ws.append((t0,t,cur))
print(" ".join(f"{a:.2f}-{b:.2f}|{w}" for a,b,w in ws))
