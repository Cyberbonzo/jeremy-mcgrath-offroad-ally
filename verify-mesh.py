from pathlib import Path
import struct,hashlib
from datafmt import parse
base=Path('meshwork/game/data')
tracks=0
with open('mesh.dat','rb') as f,open('routes.dat','rb') as r:
 assert r.read(4)==b'JMO1'
 for i in range(7):
  tag,n,loop=struct.unpack('<4sII',r.read(12))
  r.seek(16*n,1)
  key=tag.decode()
  assert f.read(4)==tag
  size=struct.unpack('<I',f.read(4))[0]
  assert size==360*((n+2)//3-(0 if loop else 2))
  vb=f.read(size)
  geo=Path('geo',key+'_terrain.360.geo')
  src=Path('game/data',geo).read_bytes()
  data=(base/geo).read_bytes()
  assert data[:4]==src[:4]
  m=struct.unpack_from('>I',src,4)[0]
  assert struct.unpack_from('>I',data,4)[0]==m+1
  extra=data.index(vb)-108
  assert src[8:extra]==data[8:extra]
  assert data.endswith(src[extra:])
  assert len(vb)==size
  assert struct.unpack_from('>II',data,extra)==(size//24,24)
  at=extra+108+size
  count=struct.unpack_from('>I',data,at)[0]
  assert count==(size//360)*24-2
  assert max(struct.unpack_from('>'+str(count)+'H',data,at+4))<size//24
  assert data[at+4+count*2:]==src[extra:]
  meta=Path('geo',key+'_terrain.set.bin')
  info=parse(base/meta);old=parse(Path('game/data',meta))
  assert info['Node1'].pop('material'+str(m+1))=='guidelane'
  assert info['Node1'].pop('numMaterials')==str(m+1)
  assert old['Node1'].pop('numMaterials')==str(m)
  assert info['Node1']==old['Node1']
  print(key, size//360,count,'OK')
  tracks+=size//360
 assert not f.read(1) and not r.read(1)
print('Total',tracks)
with open('meshwork/new.sha256','w',newline='\n') as out:
 for p in [Path('build/JMO.exe'),Path('routes.dat'),Path('jogar.sh'),Path('mesh.dat'),*sorted(base.rglob('*'))]:
  if p.is_file():print(hashlib.sha256(p.read_bytes()).hexdigest(),p.relative_to('meshwork').as_posix() if 'meshwork' in p.parts else p.name,sep='  ',file=out)
