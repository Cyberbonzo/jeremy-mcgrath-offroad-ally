from datafmt import *
import numpy as np
import struct
def make(p):
 d=parse(p);j=d['Track']['StartSegment']; keys=[]
 while j not in keys and 'TrackSegment'+j in d:
  keys.append(j);j=d['TrackSegment'+j]['NextSegment']
 loop=j==keys[0]
 assert keys[-1]==d['Track']['EndSegment']
 s=[d['TrackSegment'+k] for k in keys]
 V=lambda k:np.array([list(map(float,t[k].split(','))) for t in s])
 pos=V('Position');tan=V('Tangent')
 samples=[]; targets=[]
 for i in range(len(s) if loop else len(s)-1):
  k=(i+1)%len(s)
  a,b=pos[i],pos[k];L=np.linalg.norm(a-b)
  if L<.1:continue
  ta,tb=[v*min(1,1.4*L/max(.1,np.linalg.norm(v))) for v in (tan[i],tan[k])]
  for t in np.arange(0.,1.,1/max(2,int(L/3))):
   samples.append((1-t)**2*((1+2*t)*a+t*ta)+t*t*((3-2*t)*b+(t-1)*tb))
   v=float(s[i]['TargetSpeed']);w=float(s[k]['TargetSpeed'])
   targets.append((v*(1-t)+w*t if v>0 and w>0 else v if t<.5 else w))
 if not loop:samples.append(pos[-1]);targets.append(-1)
 a=np.array(samples);length=np.linalg.norm(np.diff(a,axis=0),axis=1)
 dist=np.r_[0,np.cumsum(length)]
 total=dist[-1]+(np.linalg.norm(a[-1]-a[0]) if loop else 0)
 u=np.arange(0,total,4.0)
 def get(q):
  if loop:q=q%total
  return np.array([np.interp(q,dist,c) for c in a.T]).T
 points=get(u)
 l=points-get(u-36);r=get(u+36)-points
 cross=abs(l[:,0]*r[:,1]-r[:,0]*l[:,1])
 curv=2*cross/np.maximum(1,np.linalg.norm(l[:,:2],axis=1)*np.linalg.norm(r[:,:2],axis=1)*np.linalg.norm((l+r)[:,:2],axis=1))
 v=np.array(targets)[np.minimum(np.searchsorted(dist,u),len(targets)-1)]
 v=np.where(v>0,v,np.minimum(198,np.sqrt(39./np.maximum(.0001,curv))))
 # Calibrate the pace curve to the game's fast lap or its three timed stages.
 import re
 def value(x):return float(re.match(r'[0-9.]+',x)[0])
 lap=p.parent/'lapdata.ini.bin'
 if lap.exists():goal=value(parse(lap)['General']['FullSpeedTime'])
 else:goal=sum(value(parse(p.parent/f'splits{k+2}.ini.bin')['GENERAL'][f'Stage{k}']) for k in range(3))
 raw=np.clip(v,25,210)
 def envelope(scale):
  x=np.minimum(245.,raw*scale)
  for _ in range(2 if loop else 1):
   for i in range(len(x)-(1 if loop else 2),-1,-1):
    x[i]=min(x[i],np.sqrt(x[(i+1)%len(x)]**2+216))
  return x
 lo,hi=.8,2.
 for _ in range(20):
  mid=(lo+hi)*.5
  if (4/envelope(mid)).sum()>goal:lo=mid
  else:hi=mid
 v=envelope(hi)
 print('pace',p.parent.name,goal,round((4/v).sum(),3),'factor',round(hi,3))
 assert abs((4/v).sum()-goal)<.02
 print(p.parent.name,len(s),len(u),round(total*.3048,1),round(v.min()),round(v.max()),round(max(length),1))
 return struct.pack('<4sII',p.parent.name.encode(),len(u),int(loop))+np.column_stack((points,v)).astype('<f4').tobytes()
if __name__=='__main__':
 paths=sorted(Path('game/data/env').glob('*/track01_fast.ini.bin'))
 assert len(paths)==7
 Path('routes.dat').write_bytes(b'JMO1'+b''.join(map(make,paths)))
