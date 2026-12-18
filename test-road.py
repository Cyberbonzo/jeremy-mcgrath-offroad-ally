from pathlib import Path
s=Path('mesh.py').read_text()
s=s[:s.index(' groups=defaultdict')]+"""
 real=np.fromfile(Path('meshwork',key+'.vb'),'>f4').reshape(-1,6)[:,:3].astype(float)
 assert np.isfinite(real).all()
 assert abs(real[:,:2]-p[:,:2]).max()<.001
 ix=np.lib.stride_tricks.sliding_window_view(np.asarray(indices),3)
 ix=ix[(ix[:,0]!=ix[:,1])&(ix[:,1]!=ix[:,2])&(ix[:,0]!=ix[:,2])]
 assert len(ix)==len(labels)*16
 # Sample every face and every edge midpoint
 p=np.vstack([real[ix].mean(1),real[ix[:,[0,1]]].mean(1),real[ix[:,[0,2]]].mean(1),real[ix[:,[1,2]]].mean(1)])
 orig=p[:,2].copy()
"""+s[s.index(' groups=defaultdict'):s.index(' p[:,2]+=.135')]+"""
 dz=orig-p[:,2]
 assert not fallback
 print(key,len(labels),'samples',len(dz),'below',int((dz<=0).sum()),'min',round(dz.min(),3),'max',round(dz.max(),3),'near',int((dz<.03).sum()),flush=True)
"""+s[s.index("with open('routes.dat'"):s.index("   vb=Path('meshwork'")].replace(",open('mesh.dat','wb') as out","")
exec(s)
