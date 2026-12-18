#!/usr/bin/env python3
"""Snapshot the native JMO save as a unit. Never replace a live profile with an older one."""
from pathlib import Path
import sys,os,time,json,hashlib,shutil,tempfile
root=Path(__file__).resolve().parent
save=root/'user/B13EBABEBABEBABE/584111DA'
vault=root/'backups'
required={'00000001/gamedata/profile':65536,'00000001/gamedata/gamestats.bin':15136,'Headers/00000001/gamedata.header':328}
def fetch(p):
 try:
  result={k:(p/k).read_bytes() for k in required}
  if all(len(result[k])==s and any(result[k]) for k,s in required.items()):return result
 except FileNotFoundError:pass
def digest(d):
 return hashlib.sha256(b''.join(d.values())).hexdigest()
def copies():
 return sorted([p for p in vault.glob('save-*') if p.is_dir() and p.name[5:].isdigit()],reverse=True)
def valid(p):
 data=fetch(p)
 if data and (p/'sha256').is_file() and digest(data)==(p/'sha256').read_text().strip():return data
def write(dest,d,marker):
 dest.parent.mkdir(exist_ok=True,parents=True)
 tmp=Path(tempfile.mkdtemp(dir=dest.parent,prefix='.jmo-'))
 try:
  for k,buf in d.items():
   f=tmp/k;f.parent.mkdir(parents=True,exist_ok=True)
   with f.open('wb') as stream:
    stream.write(buf);stream.flush();os.fsync(stream.fileno())
  if marker:(tmp/'sha256').write_text(digest(d))
  tmp.rename(dest)
 finally:
  if tmp.exists():shutil.rmtree(tmp)
def snapshot():
 d=fetch(save)
 if not d:return
 old=copies()
 if old and valid(old[0])==d:return
 time.sleep(.35)
 if d!=fetch(save):return
 write(vault/('save-'+str(time.time_ns())),d,True)
 for p in old[19:]:
  if valid(p):shutil.rmtree(p)
if __name__=='__main__':
 vault.mkdir(exist_ok=True)
 if sys.argv[1]=='start':
  if not save.exists():
   for p in copies():
    d=valid(p)
    if d:
     write(save,d,False);break
  snapshot()
 elif sys.argv[1]=='watch':
  pid=int(sys.argv[2])
  while Path('/proc/'+str(pid)).exists():
   snapshot();time.sleep(3)
  snapshot()
 else:snapshot()
