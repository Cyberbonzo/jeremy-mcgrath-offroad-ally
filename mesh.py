from pathlib import Path
import struct, lzma,sys
from datafmt import parse
import numpy as np
from collections import defaultdict
root=Path('meshwork/game/data')
for f in ['mat','tex','geo']:(root/f).mkdir(parents=True,exist_ok=True)
def packed(obj):
 strings=bytearray();seen={};rows=[]
 def off(s):
  if s not in seen:
   seen[s]=len(strings);strings.extend(s.encode('ascii')+b'\0')
  return seen[s]
 for section,props in obj.items():
  rows.append((off(section),len(props)))
  for k,v in props.items():rows.append((off(k),off(v)))
 strings+=bytes(-len(strings)%4)
 def enc(data):
  k=bytes.fromhex('396de9b4')
  return bytes(data[i+j]^k[t] for i in range(0,len(data),4) for t,j in enumerate((3,1,0,2)))
 return enc(struct.pack('<4I',len(strings),len(seen),len(obj),len(rows)-len(obj))+strings+b''.join(struct.pack('<II',*r) for r in rows))
def texture():
 old=lzma.decompress(Path('game/data/tex/rc01_road.dds').read_bytes())
 hdr=bytearray(old[:128])
 struct.pack_into('<III',hdr,12,64,256,8192)
 struct.pack_into('<I',hdr,28,9)
 colors=[(0,183,255),(0,215,255),(255,220,0),(255,128,0),(255,34,12),(255,255,255),(0,0,0),(64,80,110)]
 for level in range(9):
  w=max(1,64>>level);h=max(1,16>>level)
  for y in range(h):
   for x in range(w):
    t=(x+.5)/w
    r,g,b=colors[x*8//w]
    if t<.625:
     knots=[.02,.072,.124,.252,.381,.474,.625]
     hues=[(0,144,238),(0,162,249),(0,207,255),(255,218,0),(255,115,0),(253,36,10),(253,36,10)]
     r,g,b=[int(np.interp(t,knots,c)) for c in zip(*hues)]
    rgb=((r>>3)<<11)|((g>>2)<<5)|(b>>3)
    hdr.extend(struct.pack('<HHI',rgb,rgb,0))
 assert len(hdr)==11080,len(hdr)
 raw=lzma.compress(hdr,format=lzma.FORMAT_ALONE,filters=[{'id':lzma.FILTER_LZMA1,'dict_size':524288}])
 (root/'tex/guidelane.dds').write_bytes(raw[:5]+struct.pack('<Q',len(hdr))+raw[13:])
 props=parse('game/data/mat/rc01_road.mtl.bin')
 m=props['Material'];m.update(texture1='guidelane.dds',texture2='guidelane.dds',texture1ScaleV='1.0',texture1TranslateV='0.0')
 path=root/'mat/guidelane.mtl.bin';path.write_bytes(packed(props));assert parse(path)==props
def geo(key,q,loop):
 filename=key+'_terrain.360.geo'
 data=Path('game/data/geo',filename).read_bytes()
 version,n=struct.unpack_from('>II',data)
 a=8;tri=[]
 for j in range(n):
  count,d=struct.unpack_from('>II',data,a)
  if d==24 and struct.unpack_from('>I',data,a+56)[0]==5126:header=data[a:a+108]
  v=np.ndarray((count,3),'>f4',data,a+108,(d,4)).astype(float);a+=108+count*d
  count=struct.unpack_from('>I',data,a)[0]
  idx=np.frombuffer(data,'>u2',count,a+4);a+=4+2*count
  tri.append(v[np.lib.stride_tricks.sliding_window_view(idx,3)])
 t=np.concatenate(tri)
 u=t[:,1]-t[:,0];v=t[:,2]-t[:,0];det=u[:,0]*v[:,1]-u[:,1]*v[:,0]
 ok=np.abs(det)>1e-6;t=t[ok];u=u[ok];v=v[ok];det=det[ok]
 bins=defaultdict(list)
 lo=np.floor(t[:,:,:2].min(1)/24).astype(int);hi=np.floor(t[:,:,:2].max(1)/24).astype(int)
 for j,((x,y),(l,r)) in enumerate(zip(lo,hi)):
  for i in range(x,l+1):
   for k in range(y,r+1):bins[i,k].append(j)
 labels=np.arange(0,len(q),3)
 if not loop:labels=labels[1:-1]
 def get(i):return q[i%len(q)]
 center=get(labels)
 fwd=get(labels+1)[:,:2]-get(labels-1)[:,:2];fwd/=np.linalg.norm(fwd,axis=1)[:,None]
 side=fwd[:,::-1]*[-1,1]
 pts=[];indices=[]
 for j in range(len(labels)):
  start=len(pts);seq=[]
  for k in range(3):
   for l in range(5):
    x=(l-2)*1.04
    y=(k-1)*1.67+1.15-1.25*abs(x)
    pts.append((j,x,y))
  for k in range(2):
   strip=[start+5*(k+h)+l for l in range(5) for h in (0,1)]
   if indices:indices.extend([indices[-1],strip[0]])
   indices.extend(strip)
 # The first triangle runs from -side to +forward, +side (positive normal).
 points=np.asarray(pts)
 j=points[:,0].astype(int)
 p=center[j,:3].copy()
 p[:,:2]+=side[j]*points[:,1:2]+fwd[j]*points[:,2:3]
 groups=defaultdict(list)
 for ix,cell in enumerate(np.floor(p[:,:2]/24).astype(int)):groups[tuple(cell)].append(ix)
 fallback=0
 for cell,rows in groups.items():
  ids=np.array(bins[cell],int)
  if not len(ids): fallback+=len(rows);continue
  delta=p[rows,None,:2]-t[None,ids,0,:2]
  s=(delta[:,:,0]*v[ids,1]-delta[:,:,1]*v[ids,0])/det[ids]
  r=(u[ids,0]*delta[:,:,1]-u[ids,1]*delta[:,:,0])/det[ids]
  height=t[ids,0,2]+s*u[ids,2]+r*v[ids,2]
  valid=(s>=-1e-5)&(r>=-1e-5)&(s+r<=1.00001)
  z=np.max(np.where(valid,height,-np.inf),axis=1);fallback+=int((~np.isfinite(z)).sum())
  p[rows,2]=np.where(np.isfinite(z),z,p[rows,2])
 p[:,2]+=.135
 # Triangles are planar. The worst gap is at a vertex of the intersection
 # polygon. Check all mesh-edge crossings and enclosed terrain vertices.
 ix=np.lib.stride_tricks.sliding_window_view(np.asarray(indices),3)
 ix=ix[(ix[:,0]!=ix[:,1])&(ix[:,1]!=ix[:,2])&(ix[:,0]!=ix[:,2])]
 F=p[ix]
 ll=F[:,:,:2].min(1);hh=F[:,:,:2].max(1)
 ta=t[:,:,:2].min(1);tb=t[:,:,:2].max(1)
 pairs=[]
 cells=defaultdict(list)
 m0=np.floor(ll/24).astype(int);m1=np.floor(hh/24).astype(int)
 for h,((x,y),(xx,yy)) in enumerate(zip(m0,m1)):
  for i in range(x,xx+1):
   for l in range(y,yy+1):cells[i,l].append(h)
 for keycell,rows in cells.items():
  ids=np.array(bins[keycell],int)
  af,bf=np.where(((ll[rows,None,:]<=tb[ids])&(hh[rows,None,:]>=ta[ids])).all(2))
  pairs.append(np.column_stack((np.asarray(rows)[af],ids[bf])))
 fi,ti=np.concatenate(pairs).T
 A=F[fi];B=t[ti]
 def cross(x,y):return x[...,0]*y[...,1]-y[...,0]*x[...,1]
 def ratio(x,y):return np.divide(x,y,out=np.full_like(x,-2.),where=abs(y)>1e-12)
 gap=np.full(len(fi),.135)
 for l in range(3):
  x=B[:,l];v0=A[:,0];va=A[:,1]-v0;vb=A[:,2]-v0
  det0=cross(va,vb)
  s=ratio(cross(x-v0,vb),det0);r=ratio(cross(va,x-v0),det0)
  valid=(s>=0)&(r>=0)&(s+r<=1)
  gap=np.minimum(gap,np.where(valid,v0[:,2]+s*va[:,2]+r*vb[:,2]-x[:,2],np.inf))
  dx=B[:,(l+1)%3]-x
  for k in range(3):
   y=A[:,k];dy=A[:,(k+1)%3]-y
   det0=cross(dx,dy)
   s=ratio(cross(y-x,dy),det0);r=ratio(cross(y-x,dx),det0)
   ok=(s>=0)&(s<=1)&(r>=0)&(r<=1)
   gap=np.minimum(gap,np.where(ok,y[:,2]+r*dy[:,2]-x[:,2]-s*dx[:,2],np.inf))
 lift=np.zeros(len(p))
 np.maximum.at(lift,ix[fi],(.070-gap)[:,None])
 print('corrected',np.count_nonzero(lift),'vertices',round(lift.max(),3),'ft')
 assert lift.max()<.6 and fallback==0
 p[:,2]+=lift

 assert len(p)<65535
 col=np.zeros(len(center))
 vb=b''.join(struct.pack('>5f2e',x,y,z,(col[m]+.5)/8,.5,.6875,.5) for (x,y,z),m in zip(p,j))
 ib=np.array(indices,dtype='>u2').tobytes()
 mesh=struct.pack('>I',len(p))+header[4:]+vb+struct.pack('>I',len(indices))+ib
 (root/'geo'/filename).write_bytes(struct.pack('>II',version,n+1)+data[8:a]+mesh+data[a:])
 obj=parse('game/data/geo/'+key+'_terrain.set.bin')
 obj['Node2']={k:v for k,v in obj['Node2'].items() if not k.startswith('ObjectType')}
 obj['Node2']['ObjectType']='4'
 obj['Node1']['numMaterials']=str(n+1)
 obj['Node1']['material'+str(n+1)]='guidelane'
 dest=root/'geo'/(key+'_terrain.set.bin')
 dest.write_bytes(packed(obj));assert parse(dest)==obj
 (Path('meshwork')/(key+'.vb')).write_bytes(vb)
 print(key,len(labels),len(p),len(indices),'fallback',fallback,flush=True)
texture()
with open('routes.dat','rb') as f,open('mesh.dat','wb') as out:
 assert f.read(4)==b'JMO1'
 for _ in range(7):
  key,n,loop=struct.unpack('<4sII',f.read(12));key=key.decode()
  q=np.frombuffer(f.read(n*16),'<f4').reshape(-1,4).astype(float)
  if len(sys.argv)<2 or key in sys.argv:
   geo(key,q,loop)
   vb=Path('meshwork',key+'.vb').read_bytes()
   out.write(key.encode()+struct.pack('<I',len(vb))+vb)
