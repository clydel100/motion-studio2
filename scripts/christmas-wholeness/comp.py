import sys,subprocess as sp,json,numpy as np,cv2,math
from PIL import Image
cv2.setNumThreads(1)
import caps
from caps import CAPS,S,starts,N,F,sprite,tag,out
a0,a1=int(sys.argv[1]),int(sys.argv[2]);mode=sys.argv[3] if len(sys.argv)>3 else "video"
W,H=1080,1920
# ---------- background layers
bg=cv2.cvtColor(cv2.imread("bgB.png"),cv2.COLOR_BGR2RGB);BW,BH=1188,2112
bg=cv2.resize(bg,(BW,BH),interpolation=cv2.INTER_AREA).astype(np.float32)
lum=bg.max(2);L=np.clip((lum-190)/50,0,1)[...,None]
warm=np.clip((bg[...,0]-bg[...,2])/60+.55,0,1)[...,None]
base=cv2.GaussianBlur(bg,(0,0),4.5)
glow=cv2.GaussianBlur(bg*L*warm,(0,0),7)*.9+cv2.GaussianBlur(bg*L*warm,(0,0),26)*1.1
rng=np.random.default_rng(11)
sel=cv2.resize(rng.random((44,25)).astype(np.float32),(BW,BH),interpolation=cv2.INTER_CUBIC)
K=5;lay=[glow*np.clip(1-np.abs(sel*K-(k+.5)),0,1)[...,None] for k in range(K)]
fire=np.zeros((BH,BW),np.float32);cv2.ellipse(fire,(int(BW*.93),int(BH*.68)),(int(BW*.2),int(BH*.1)),0,0,360,1,-1);fire=cv2.GaussianBlur(fire,(0,0),50)[...,None]*np.array([1,.55,.2],np.float32)
def flick(t):return .5+.22*math.sin(t*9.1)+.16*math.sin(t*14.7+1)+.12*math.sin(t*23.3+2)
def back(t,Z):
  im=base*.80
  for k in range(K):im=im+lay[k]*(.42+.34*math.sin(t*(1.1+.37*k)+k*2.1))
  im=im+fire*34*flick(t)
  z=1.0+.05*t/60+(Z-1.2)*.35;s=z*W/BW*1.03
  tx=(W-BW*s)*(.45+.12*math.sin(t*.16));ty=(H-BH*s)*.5
  return cv2.warpAffine(im,np.float32([[s,0,tx],[0,s,ty]]),(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
# ---------- camera: alternate punch-ins at the cuts, slow push inside each shot
WIDE,TIGHT=1.20,1.36
shots=[];cur=0;last=0
for i,(a,b) in enumerate(S):
  o=starts[i]
  if i and S[i][0]-S[i-1][1]>=5 and o-last>=30:cur^=1;last=o
  shots.append((o,cur,last))
ta,tb=out(59.94)*F,out(65.92)*F
def zoom(n):
  i=max(j for j,s in enumerate(starts[:-1]) if s<=n);o,c,l=shots[i]
  if n<out(5.6)*F or ta-2<=n<starts[-3] or n>=starts[-2]:c=0
  return (TIGHT if c else WIDE)*(1+.0008*(n-l)),i
# ---------- string lights across the top
cols=[(255,205,110),(235,50,50),(70,200,110),(255,205,110),(90,150,255)]
def wire(x):return 34+46*(1-((x%360)/180-1)**2)+8*math.sin(x/170)
wimg=np.zeros((210,W,4),np.float32);wm=np.zeros((210,W),np.uint8)
pts=np.array([[x,wire(x)] for x in range(-5,W+10,5)],np.float32);cv2.polylines(wm,[(pts*8).astype(np.int32)],False,255,5,cv2.LINE_AA,3)
wa=wm[...,None]/255.
bul=[]
for q,x in enumerate(range(18,W,58)):
  y=wire(x);m=np.zeros((210,W),np.uint8);cv2.ellipse(m,(int(x),int(y+20)),(10,15),0,0,360,255,-1,cv2.LINE_AA)
  c=np.zeros((210,W),np.uint8);cv2.rectangle(c,(int(x)-6,int(y)-3),(int(x)+6,int(y)+8),255,-1)
  g=cv2.GaussianBlur(m,(0,0),5).astype(np.float32)/255*.5+cv2.GaussianBlur(m,(0,0),20).astype(np.float32)/255*1.7
  hi=np.zeros((210,W),np.uint8);cv2.ellipse(hi,(int(x)-2,int(y+18)),(4,8),0,0,360,255,-1);hi=cv2.GaussianBlur(hi,(0,0),2.5)/255.
  bul.append((np.array(cols[q%5],np.float32),m[...,None]/255.,c[...,None]/255.,g[...,None],hi[...,None]))
def lights(im,t):
  R=im[:210];R[:]=R*(1-wa)+np.array([18,48,32])*wa
  for q,(c,m,cp,g,hi) in enumerate(bul):
    b=.62+.38*math.sin(t*2.3+q*1.9)
    R[:]=R*(1-cp)+np.array([20,60,38])*cp
    R[:]=R*(1-m)+c*(.55+.45*b)*m+np.array([255,245,220])*hi*b*.8+c*g*b*.75
# ---------- floating gold dust (soft, slow)
P=[(rng.random()*W,rng.random()*H,rng.uniform(3,9),rng.uniform(8,26),rng.random()*6.28,rng.uniform(.12,.42)) for _ in range(46)]
def dust(im,t,front):
  D=np.zeros((H//4,W//4),np.float32)
  for q,(x,y,r,v,p,al) in enumerate(P):
    if (q%5==0)!=front:continue
    X=(x+30*math.sin(t*.4+p))%W;Y=(y-v*t)%H;rr=r*(1.9 if front else 1)
    cv2.circle(D,(int(X*4),int(Y*4)),int(rr*4),al*(.6+.4*math.sin(t*1.7+p))*(.5 if front else 1),-1,cv2.LINE_AA,4) if False else cv2.circle(D,(int(X/4),int(Y/4)),max(1,int(rr/4)),al*(.6+.4*math.sin(t*1.7+p))*(.5 if front else 1),-1)
  D=cv2.resize(cv2.GaussianBlur(D,(0,0),1.1),(W,H))[...,None]
  im+=D*np.array([255,214,140],np.float32)
# ---------- grade
x=np.arange(256)/255.;cv=x+.055*np.sin((x-.5)*2*np.pi)*1.0
LUT=np.stack([np.clip(cv*1.008+.004,0,1),np.clip(cv,0,1),np.clip(cv*.985+.006,0,1)],1)*255
LUT=LUT.astype(np.uint8).reshape(256,1,3)
yy,xx=np.mgrid[0:H,0:W].astype(np.float32);vig=(1-.30*np.clip((((xx/W-.52)/.75)**2+((yy/H-.5)/.72)**2)-.35,0,1))[...,None]
GR=[rng.normal(0,2.2,(H,W,1)).astype(np.float32) for _ in range(4)]
bodyshade=(1-.20*np.clip((yy/H-.60)/.25,0,1))[...,None]
def person(im,fg,al,Z,t):
  s=1.5*Z;tx=max(585-480*s,W-720*s);ty=H-1280*s
  M=np.float32([[s,0,tx],[0,s,ty]])
  f=cv2.warpAffine(fg,M,(W,H),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
  a=cv2.warpAffine(al,M,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE).astype(np.float32)/255
  a=np.clip((cv2.GaussianBlur(a,(0,0),1.2)-.10)/.85,0,1)
  f=np.clip(f+.45*(f-cv2.GaussianBlur(f,(0,0),1.8)),0,255)
  f*=np.array([1.0,.955,.885],np.float32)*bodyshade            # daylight -> firelit room
  # rim light: tree on the left, hearth on the right; light wrap from the room
  sm=cv2.resize(a,(W//8,H//8),interpolation=cv2.INTER_AREA);e=cv2.GaussianBlur(sm,(0,0),3)
  gx=cv2.Sobel(e,cv2.CV_32F,1,0,ksize=3);lr=cv2.resize(np.clip(gx*1.2,0,1),(W,H))[...,None];rr=cv2.resize(np.clip(-gx*1.2,0,1),(W,H))[...,None]
  f+=lr*np.array([34,24,11],np.float32)+rr*np.array([44,23,8],np.float32)*(.7+.5*flick(t))
  wrap=cv2.resize(1-e,(W,H))[...,None];sb=cv2.resize(cv2.GaussianBlur(cv2.resize(im,(W//8,H//8),interpolation=cv2.INTER_AREA),(0,0),8),(W,H))
  f=f+np.clip(wrap,0,.5)*sb*.20
  a=a[...,None];im*=1-a;im+=f*a
def put(im,C,cx,cy,sc=1.,al=1.,rot=0):
  h,w=C.shape[:2]
  if sc!=1 or rot:
    M=cv2.getRotationMatrix2D((w/2,h/2 if not rot else 0),rot,sc);C=cv2.warpAffine(C,M,(w,h),flags=cv2.INTER_LINEAR)
  y,x=int(cy-h/2),int(cx-w/2);y0,x0=max(0,-y),max(0,-x);y1,x1=min(h,H-y),min(w,W-x)
  if y1<=y0 or x1<=x0:return
  R=im[y+y0:y+y1,x+x0:x+x1];q=C[y0:y1,x0:x1]*al;R[:]=R*(1-q[...,3:])+q[...,:3]
HOOK=tag("IF THE HOLIDAY FEELS","HEAVY THIS YEAR",880,230,58,100);CTA=tag("DM ME THE WORD","WHOLENESS",800,236,56,128)
def back_out(p):p=min(max(p,0),1)-1;return 1+2.70*p**3+1.70*p**2
cache={}
def draw(n,fg,al):
  t=n/F;Z,_=zoom(n);im=back(t,Z);dust(im,t,False)
  # warm light bloom on the two turning points of the message
  for tt in (out(34.85),out(52.2)):
    d=t-tt
    if -.25<d<1.1:
      k=(d+.25)/.25 if d<0 else (1-d/1.1)**2;im+=k*np.clip(1-np.hypot(xx/W-0,yy/H-.25)*1.05,0,1)[...,None]*np.array([120,72,24],np.float32)
  person(im,fg,al,Z,t);dust(im,t,True);im*=vig
  im=cv2.LUT(np.clip(im+GR[n%4],0,255).astype(np.uint8),LUT).astype(np.float32)
  lights(im,t)
  te=out(3.98)*F+4
  if n<te+8:put(im,HOOK,540,300-max(0,n-te)**2*8,1)
  if ta<=n+4 and n<tb+10:
    p=(n+4-ta)/12;put(im,CTA,540,300-420*(1-back_out(p))-max(0,n-tb)**2*6,1,1,2.2*math.sin(p*3)*math.exp(-p*.7))
  for ci,c in enumerate(CAPS):
    if c["s"]<=n<c["e"]:
      act=max([i for i,w in enumerate(c["w"]) if w["s"]*F<=n+1] or [0])
      if (ci,act) not in cache:
        if len(cache)>8:cache.clear()
        cache[ci,act]=sprite(c,act)
      p=(n-c["s"]+1)/5;put(im,cache[ci,act],540,1590 if ci==len(CAPS)-1 else 1420,.80+.20*back_out(p) if p<1 else 1,1 if ci==0 else min(1,.45+p))
  return im.clip(0,255).astype(np.uint8)
want=[]
for i,(a,b) in enumerate(S):
  for f in range(a,b):want.append(f)
wantset=[int(v) for v in sys.argv[4].split(",")] if mode=="still" else list(range(a0,a1))
srcs=[want[n] for n in wantset]
def rd(name,pf,skip):return sp.Popen(f"ffmpeg -v error -threads 1 -i {name} -vf select='gte(n\\,{skip})' -fps_mode passthrough -f rawvideo -pix_fmt {pf} -",shell=True,stdout=sp.PIPE)
class Src:
  def __init__(s,first):s.pos=first;s.open()
  def open(s):
    p=0 if s.pos<882 else 882;s.part=p;s.a=rd(f"al_{p}.mkv","gray",s.pos-p);s.g=rd(f"fg_{p}.mkv","rgb24",s.pos-p)
  def get(s,f):
    while True:
      if s.part==0 and s.pos==882:s.open()
      A=s.a.stdout.read(720*1280);G=s.g.stdout.read(720*1280*3);s.pos+=1
      if s.pos-1==f:return np.frombuffer(G,np.uint8).reshape(1280,720,3),np.frombuffer(A,np.uint8).reshape(1280,720)
if mode=="still":
  for n,f in zip(wantset,srcs):
    s=Src(f);g,a=s.get(f);s.a.kill();s.g.kill();Image.fromarray(draw(n,g,a)).save(f"st_{n}.png")
else:
  o=sp.Popen(f"ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s {W}x{H} -r {F} -i - -c:v libx264 -preset veryfast -crf 12 -threads 1 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -vf scale=out_color_matrix=bt709 part_{a0:05d}.mp4",shell=True,stdin=sp.PIPE)
  s=Src(srcs[0])
  for n,f in zip(wantset,srcs):o.stdin.write(draw(n,*s.get(f)).tobytes())
  o.stdin.close();o.wait();print("ok",a0,a1)
