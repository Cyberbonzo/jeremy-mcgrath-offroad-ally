"""Build a local, private runtime folder. Never overwrite a deployed profile."""
from pathlib import Path
import shutil
target=Path('play')
target.mkdir()
for f in ['build/JMO.exe','jogar.sh','routes.dat','mesh.dat','saveguard.py','content-mask.txt']:
    shutil.copy2(f,target)
for dll in Path('build').glob('*.dll'):
    shutil.copy2(dll,target)
assert (target/'rexkernel.dll').exists()
for src in ['game','tune/game','meshwork/game']:
    shutil.copytree(src,target/'game',dirs_exist_ok=True)
print("Private runtime staged in play. Do not publish this directory.")
