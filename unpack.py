from pathlib import Path
from collections import Counter
import sys,struct
import hashlib
if not __debug__ or len(sys.argv)!=2:
 raise SystemExit("Usage: python unpack.py PATH_TO_ORIGINAL_LIVE_PACKAGE")
d=Path(sys.argv[1]).read_bytes()
if hashlib.sha256(d).hexdigest()!="bf55698b97b84478440656cff03b33902fa4cc919a59c554c38051ac612e039a":
 raise SystemExit("Unsupported package. Expected the original World XBLA release.")
if Path('game').exists():raise SystemExit("Use a fresh workspace with no game directory")

dst=Path('game')
assert d[:4]==b'LIVE' and d[0x360:0x364].hex()=='584111da' and d[0x37b]==1
def offset(i):
 return 0xb000+4096*(i+1+i//170+(1+i//28900 if i>=170 else 0)+(1+i//4913000 if i>=28900 else 0))
def data(i):
 o=offset(i)
 return d[o:o+4096]
def chain(i,n):
 for k in range(n):
  yield i
  base=offset(i-i%170)-4096+24*(i%170)
  i=int.from_bytes(d[base+21:base+24],'big')
def u(b):return int.from_bytes(b,'little')
entries={-1:dst}
rows=[]
for j,idx in enumerate(chain(u(d[0x37e:0x381]),u(d[0x37c:0x37e]))):
 block=data(idx)
 for k in range(64):
  f=block[k*64:k*64+64]
  if not f[0]:continue
  flags=f[40];name=f[:flags&63].decode('ascii')
  assert 0<len(name)<=40 and name not in ['.','..'] and not any(x in name for x in '/\\:')
  p=entries[int.from_bytes(f[50:52],'big',signed=True)]/name
  assert p.resolve().is_relative_to(dst.resolve())
  entries[j*64+k]=p
  if flags&128:continue
  rows.append((p,u(f[47:50]),int.from_bytes(f[52:56],'big'),flags))
print(len(rows),Counter(f>>6 for p,i,s,f in rows),sum(s for p,i,s,f in rows))
for p,i,size,flags in rows:

 n=(size+4095)//4096
 blocks=range(i,i+n) if flags&64 else chain(i,n)
 b=b''.join(data(j) for j in blocks)[:size];assert len(b)==size
 p.parent.mkdir(exist_ok=True,parents=True)
 p.write_bytes(b)

assert hashlib.sha256((dst/'default.xex').read_bytes()).hexdigest()=="48c9dc01dabd8d48c341aaa988ed2dedb8a18089c1eb67fb12d9ebe04175a0d0"
# Preserve the local content mask from this verified package.
Path('content-mask.txt').write_text(str(int.from_bytes(d[0x234:0x238],'big')))
