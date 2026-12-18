from pathlib import Path
from datafmt import parse
import numpy as np,struct
from hashlib import sha256
keys=set()
with open('routes.dat','rb') as f:
 assert f.read(4)==b'JMO1'
 for _ in range(7):
  tag,n,loop=struct.unpack('<4sII',f.read(12))
  key=tag.decode('ascii')
  keys.add(key)
  q=np.frombuffer(f.read(n*16),'<f4').reshape(-1,4)
  h=Path('game/data/col/'+key+'_terrain.360.col').read_bytes()
  assert struct.unpack_from('>II',h)==(2048,2048)
  x0,y0,z0,x1,y1,z1=struct.unpack_from('>6f',h,8)
  heights=np.frombuffer(h,offset=32,dtype='>f4').reshape(2048,2048)
  assert np.isfinite(q).all() and 0<q[:,3].min()
  path=np.vstack([q,q[:1]]) if loop else q
  dist=np.linalg.norm(np.diff(path[:,:3],axis=0),axis=1)
  assert dist.max()<5
  tang=np.roll(q,-1,axis=0)[:,:2]-np.roll(q,1,axis=0)[:,:2]
  if not loop:tang[[0,-1]]=q[[1,-1],:2]-q[[0,-2],:2]
  norm=tang[:,::-1]*[-1,1]/np.maximum(.01,np.linalg.norm(tang,axis=1))[:,None]
  for lateral in [-1.46,0,1.46]:
   x,y=(((q[:,:2]+lateral*norm)-[x0,y0])*2048/[x1-x0,y1-y0]).T
   assert min(x.min(),y.min())>=0 and max(x.max(),y.max())<2047
   i=x.astype(int);j=y.astype(int);t=x-i;u=y-j
   z=(1-u)*(heights[j,i]*(1-t)+heights[j,i+1]*t)+u*(heights[j+1,i]*(1-t)+heights[j+1,i+1]*t)
   assert np.isfinite(z).all()
  print(key,len(q),round(max(dist),3),'ft max step')
 assert len(keys)==7
for p in Path('tune/game/data').rglob('*.ini.bin'):
 src=parse(p.relative_to('tune'));dest=parse(p)
 delta={(k,j) for k in src for j in src[k] if src[k][j]!=dest[k][j]}
 if 'vehicles' in p.parts:assert delta=={('FollowCamera1_Single','Pitch'),('FollowCamera2_Single','Pitch'),('FollowCamera1_Single','FollowDistance1')}
 else:assert delta=={('Graphics','LodStartDistanceScale')}
print('exe',sha256(Path('build/JMO.exe').read_bytes()).hexdigest())
