from datafmt import *
import struct
def patch(p,edits):
 st,r=table(p);i=0
 old=p.read_bytes();buf=bytearray(old);base=len(buf)-8*len(r)
 def encode(k):
  b=struct.pack('<I',k)
  return bytes(b[j]^q for j,q in zip((3,1,0,2),bytes.fromhex('396de9b4')))
 d=parse(p)
 done=set()
 while i<len(r):
  name,n=r[i]
  for j in range(i+1,i+n+1):
   key,val=r[j];item=(st(name),st(key))
   if item in edits:
    new=edits[item];off=next(v for k,v in r if st(v)==new)
    ix=base+j*8+4;assert buf[ix:ix+4]==encode(val)
    buf[ix:ix+4]=encode(off)
    d[item[0]][item[1]]=new
    done.add(item)
  i+=1+n
 dest=Path('tune')/p;dest.parent.mkdir(parents=True,exist_ok=True)
 dest.write_bytes(buf);assert parse(dest)==d and done==set(edits)
for p in Path('game/data/vehicles').glob('*_?.ini.bin'):
 patch(p,{('FollowCamera1_Single','Pitch'):'30',('FollowCamera2_Single','Pitch'):'30',('FollowCamera1_Single','FollowDistance1'):'24'})
patch(Path('game/data/appstart/settings.ini.bin'),{('Graphics','LodStartDistanceScale'):'2.0'})
