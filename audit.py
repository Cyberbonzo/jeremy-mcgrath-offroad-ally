from pathlib import Path
import json, re, subprocess, ast
def git(*args):
    return subprocess.check_output(['git', *args])
def check(ok,message):
    if not ok:
        raise SystemExit(message)
allowed=set("""
.gitattributes .gitignore .recomp.json README.md audit.py build.cmd
datafmt.py jogar.sh mesh.py patch.py routes.py saveguard.py stage.py
test-road.py test-solid.py tuning.py unpack.py verify-mesh.py
port/CMakeLists.txt port/JMO_manifest.toml port/src/JMO_hooks.cpp
port/src/main.cpp port/src/route.h
port/src/feedback.h port/src/rumble.h feedback-test.cpp
""".split())
files=set(git('ls-files','-z').decode().strip('\0').split('\0'))
check(files==allowed, f'Unexpected or missing paths: {files^allowed}')
for path in sorted(files):
    data=git('show',':'+path)
    check(len(data)<40000 and b'\0' not in data, path)
    text=data.decode('utf-8-sig')
    if path.endswith('.py'):
        ast.parse(text,filename=path)
    if path=='.recomp.json':
        check(json.loads(text)['original']['serial']=='584111DA',path)
    check(not re.search(r'(?i)(?:[a-z]:[\\/]users[\\/]|192\.168\.\d+\.|gh[pousr]_[a-z0-9]{24,}|github_pat_[a-z0-9_]{20,}|-----BEGIN[ ][^\n]+PRIVATE KEY-----)',text),path)
    check(not re.search(r'[A-Za-z0-9+/]{200,}',text),path)
print('Source audit passed for',len(files),'staged files')
