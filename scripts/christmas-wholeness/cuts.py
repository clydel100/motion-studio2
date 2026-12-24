import wave,numpy as np,json
W=wave.open("a.wav");A=np.frombuffer(W.readframes(W.getnframes()),np.int16)/32768
h=160;db=np.array([20*np.log10(np.sqrt((A[i:i+h]**2).mean())+1e-6) for i in range(0,len(A)-h,h)])
v=db>-46
R=[];i=0
while i<len(v):
  if v[i]:
    j=i
    while j<len(v) and v[j]:j+=1
    if j-i>=4:R.append([i/100,j/100])
    i=j
  else:i+=1
# remove filler: abandoned "that..." 8.25-8.6, stray click 43.9-44.6
R=[r for r in R if not(8.2<r[0]<8.7) and not(43.2<r[0]<44.8)]
M=[R[0]]
for r in R[1:]:
  if r[0]-M[-1][1]<0.26:M[-1][1]=r[1]
  else:M.append(r)
F=24;S=[]
for k,(a,b) in enumerate(M):
  a=max(0,a-0.07);b=b+0.11
  S.append([round(a*F),round(b*F)])
S[-1][1]=1762
for k in range(1,len(S)):
  if S[k][0]<S[k-1][1]:S[k][0]=S[k-1][1]
json.dump(S,open("segs.json","w"))
w=json.load(open("words2.json"));t=0
for a,b in S:
  print(f"{a/F:6.2f}-{b/F:6.2f} out {t/F:6.2f}",' '.join(x[0] for x in w if a/F-.05<=(x[1]*.3+x[2]*.7)<=b/F+.05));t+=b-a
print(len(S),t/F)
