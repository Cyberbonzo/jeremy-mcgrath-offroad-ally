from pathlib import Path
from struct import unpack_from
def table(p):
 b=Path(p).read_bytes()
 def dec(s):
  k=bytes.fromhex('396de9b4')
  x=bytes(a^k[i%4] for i,a in enumerate(s))
  return bytes(x[i+j] for i in range(0,len(x),4) for j in (2,1,3,0))
 size,_,ns,n=unpack_from('<4I',dec(b[:16]))
 strings=dec(b[16:16+size]+bytes(-size%4))
 d=dec(b[16+size:])
 st=lambda i: strings[i:].split(b'\0',1)[0].decode('latin1')
 return st,[unpack_from('<II',d,i*8) for i in range(ns+n)]
def parse(p):
 st,r=table(p); i=0;out={}
 while i<len(r):
  name,n=r[i];out[st(name)]={st(k):st(v) for k,v in r[i+1:i+1+n]};i+=n+1
 return out
