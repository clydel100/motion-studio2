import json,numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
import os
FONT=os.path.join(os.path.dirname(os.path.abspath(__file__)),"../../fonts/LilitaOne-Regular.ttf");F=24
S=json.load(open("segs.json"));starts=np.cumsum([0]+[b-a for a,b in S]).tolist();N=starts[-1]
def out(t):
  f=t*F
  for (a,b),o in zip(S,starts):
    if f<a:return o/F
    if f<b:return (o+f-a)/F
  return N/F
# * = keyword; groups split by |
TXT="""My friends,|~if ~the ~holiday ~feels ~heavy ~this ~year,|this is *for *you.|Maybe you've|*lost someone|and their seat|is *empty|at the table.|Maybe you're|surrounded by people|and still feel|completely *alone.|Maybe the pressure|to feel *joyful|when you don't|even own that|kind of *weight.|Whatever you're|carrying right now,|you're allowed to *feel *it.|*Grief|doesn't pause for|*December *25th.|*Anxiety|doesn't take|a holiday|and you don't have|to perform *peace|to find it yet.|Here's what I know|to be *true.|*Wholeness|doesn't come from|having a perfect holiday.|It comes from|knowing you're *held|even in the|*broken moments.|Even this one,|especially *this,|your pain|doesn't disqualify|you from *hope.|Get that.|It actually|brings *hope to you|at the *deepest level.|If this hits you|today,|DM me the word|*WHOLENESS,|and I will send you|something to|*carry you|through the rest|of the season.|I pray that this|*blessed you.|I pray that you|be *encouraged|in this holiday season.|*God *bless *you,|and *Merry *Christmas."""
W=[w for i,w in enumerate(json.load(open("words2.json"))) if not(w[0]=="that," and 7<w[1]<8)]
G=[];i=0
norm=lambda s:s.lower().strip(".,*~")
for g in TXT.split("|"):
  ws=[]
  for tok in g.split():
    a=norm(tok);b=norm(W[i][0]);assert a==b or (a,b)==("feel","fill"),(tok,W[i])
    ws.append(dict(t=tok.strip("*~"),k="*" in tok,s=out(W[i][1]),hide="~" in tok,e=out(W[i][2])));i+=1
  G.append(ws)
assert i==len(W)
CAPS=[]
for j,g in enumerate(G):
  if g[0]["hide"]:continue
  s=g[0]["s"];e=G[j+1][0]["s"] if j+1<len(G) else N/F
  CAPS.append(dict(s=int(round(s*F)),e=int(round(min(e,g[-1]["e"]+.9)*F)) if j+1<len(G) else N,w=g))
CAPS[0]["s"]=0
rng=np.random.default_rng(3)
def dil(m,r):return cv2.dilate(m,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*r+1,2*r+1)))
def word(t,key,active,size):
  """returns premultiplied RGBA float sprite"""
  f=ImageFont.truetype(FONT,size);P=34
  x0,y0,x1,y1=f.getbbox(t);asc,desc=f.getmetrics()
  w,h=x1-x0+2*P,asc+desc+2*P
  im=Image.new("L",(w,h));ImageDraw.Draw(im).text((P-x0,P),t,font=f,fill=255);m=np.array(im)
  S1=cv2.GaussianBlur(dil(m,6 if key else 0),(0,0),.7)/255.;S2=cv2.GaussianBlur(dil(m,16 if key else 11),(0,0),.8)/255.
  yy=np.linspace(0,1,h)[:,None,None]
  top,bot=((np.array([232,44,52]),np.array([176,14,30])) if key else (np.array([255,226,120]),np.array([246,184,52])) if active else (np.array([255,252,243]),np.array([244,232,208])))
  fill=(top*(1-yy)+bot*yy)*np.ones((h,w,1))
  sh=cv2.GaussianBlur(np.roll(dil(m,12),9,0),(0,0),8)/255.*.55
  C=np.zeros((h,w,4),np.float32);C[...,3]=sh
  def over(col,a):
    a=a[...,None];C[...,:3]=C[...,:3]*(1-a)+col*a;C[...,3:]=C[...,3:]*(1-a)+a
  over(np.array([10,46,32]),S2)
  if key:over(np.array([255,248,232]),S1)
  over(fill,m/255.)
  if key: # snow settled on the letter tops
    th=np.interp(np.arange(w),np.arange(0,w+22,11),rng.uniform(.05,.12,len(np.arange(0,w+22,11))))*size
    b=m>128;d=np.zeros((h,w));run=np.full(w,1e9);first=np.full(w,-1)
    for y in range(h):
      first=np.where((first<0)&b[y],y,first);d[y]=np.where(first>=0,y-first,1e9)
    sm=(b&(d<th[None])).astype(np.uint8)*255;sm=np.maximum(sm,np.roll(sm,-4,0));sn=cv2.GaussianBlur(sm,(0,0),1.2)/255.
    over(np.array([255,255,255]),sn)
  return C,P
def layout(g):
  key=any(w["k"] for w in g);n=sum(len(w["t"])+1 for w in g)
  size=112
  while True:
    f=ImageFont.truetype(FONT,size);sp=size*.26
    wd=[f.getlength(w["t"].upper()) for w in g]
    if sum(wd)+sp*(len(g)-1)<=900:lines=[list(range(len(g)))];break
    if size<=92:
      best=min(range(1,len(g)),key=lambda c:max(sum(wd[:c])+sp*(c-1),sum(wd[c:])+sp*(len(g)-c-1))) if len(g)>1 else None
      if best and max(sum(wd[:best])+sp*(best-1),sum(wd[best:])+sp*(len(g)-best-1))<=900:
        lines=[list(range(best)),list(range(best,len(g)))];break
    size-=4
  return size,sp,wd,lines
def sprite(cap,act):
  g=cap["w"];size,sp,wd,lines=layout(g);LH=int(size*1.12);H=LH*len(lines)+90;C=np.zeros((H,1080,4),np.float32)
  for li,l in enumerate(lines):
    x=(1080-sum(wd[i] for i in l)-sp*(len(l)-1))/2
    for i in l:
      s,P=word(g[i]["t"].upper(),g[i]["k"],i==act,size)
      X=int(x)-P;Y=45-P+li*LH;h,w=s.shape[:2]
      y0,x0=max(0,-Y),max(0,-X);y1=min(h,H-Y);x1=min(w,1080-X)
      R=C[Y+y0:Y+y1,X+x0:X+x1];q=s[y0:y1,x0:x1];R[:]=R*(1-q[...,3:])+q
      x+=wd[i]+sp
  return C
def text(d,xy,t,f,fill):d.text(xy,t,font=f,fill=fill,anchor="mm")
def tag(l1,l2,w=820,h=230,s1=54,s2=118):
  k=2;P=40;im=Image.new("RGBA",((w+2*P)*k,(h+2*P)*k));d=ImageDraw.Draw(im)
  B=[P*k,P*k,(P+w)*k,(P+h)*k]
  d.rounded_rectangle(B,34*k,fill=(164,18,32,255));d.rounded_rectangle([B[0]+12*k,B[1]+12*k,B[2]-12*k,B[3]-12*k],24*k,outline=(255,214,110,255),width=4*k)
  for x in(P+44,P+w-44):d.ellipse([(x-11)*k,(P+20)*k,(x+11)*k,(P+42)*k],fill=(60,8,14,255),outline=(255,214,110,255),width=3*k)
  cx=(P+w/2)*k
  text(d,(cx,(P+h*.30)*k),l1,ImageFont.truetype(FONT,s1*k),(255,250,236,255));text(d,(cx,(P+h*.66)*k),l2,ImageFont.truetype(FONT,s2*k),(255,222,110,255))
  im=im.resize((w+2*P,h+2*P),Image.LANCZOS);A=np.array(im).astype(np.float32);a=A[...,3:]/255
  sh=cv2.GaussianBlur(np.roll(a[...,0],10,0),(0,0),12)[...,None]*.6
  C=np.zeros_like(A);C[...,3:]=sh*(1-a)+a;C[...,:3]=A[...,:3]*a;return C
if __name__=="__main__":
  print(N,N/F,len(CAPS));print(" / ".join(f"{c['s']/F:.1f}-{c['e']/F:.1f} "+" ".join(w['t'] for w in c['w']) for c in CAPS))
  T=np.full((1100,1080,3),(205,190,165),np.float32);y=0
  for c,a in((CAPS[1],2),(CAPS[10],0),(CAPS[19],2),(CAPS[-1],1),(CAPS[29],0)):
    s=sprite(c,a);T[y:y+len(s)]=T[y:y+len(s)]*(1-s[...,3:])+s[...,:3];y+=200
  Image.fromarray(T.clip(0,255).astype(np.uint8)).save("capt.jpg")
