from pathlib import Path
from hashlib import sha256

if not __debug__:
    raise RuntimeError('Run without Python -O')
expected='48c9dc01dabd8d48c341aaa988ed2dedb8a18089c1eb67fb12d9ebe04175a0d0'
assert sha256(Path('game/default.xex').read_bytes()).hexdigest()==expected, 'Wrong XEX revision'
# Locate functions by address. ReXGlue can distribute them across translation units differently on each run.
changes={
 '820F8E50':[(286,720,540),(288,1280,960)],
 '8213DCC8':[(74,1280,960),(97,720,540),(78,256,540),(82,512,540),(90,3,1),(130,3,1)],
 '8213DFA0':[(422,3,1),(442,2,0),(478,2,0),(514,1024,256),(516,1024,256),(544,1024,256),(546,1024,256)]
}
hooks={'frame','driver','asset','arcade','local'}
pending={}
for p in Path('port/generated/default').glob('JMO_recomp.*.cpp'):
    s=p.read_text()
    if 'jmo_driver_alias' in s or 'jmo_frame(' in s or 'jmo_asset(' in s:
        raise ValueError('Regenerate clean code before applying patches')
    old=s
    for addr,items in list(changes.items()):
        key='DEFINE_REX_FUNC(sub_'+addr+')'
        if key not in s:continue
        i=s.index(key)
        block=s[i:].splitlines(True)
        for n,a,b in items:
            assert block[n].strip().endswith('= '+str(a)+';'), (addr,n)
            block[n]=block[n].replace('= '+str(a)+';', '= '+str(b)+';')
        if addr=='820F8E50':
            assert '396,' in block[1005] and 'ctx.r3.u8' in block[1005]
            block[1005]=block[1005].replace('ctx.r3.u8','1')
            hooks.remove('arcade')
        s=s[:i]+''.join(block)
        del changes[addr]
    if 'DEFINE_REX_FUNC(sub_820F4578)' in s:
        i=s.index('DEFINE_REX_FUNC(sub_820F4578)')
        block=s[i:].splitlines(True)
        assert '396' in block[31] and 'REX_LOAD_U8' in block[31]
        block[31]='if(ctx.r11.u32==7 && REX_LOAD_U8(REX_LOAD_U32(0x82511170)+56)==0) REX_STORE_U8(ctx.r10.u32+396,1);\n'+block[31]
        s=s[:i]+''.join(block)
        hooks.remove('local')
    if 'DEFINE_REX_FUNC(sub_8212ED20)' in s:
        slot=s.index('\n',s.index('REX_FUNC_PROLOGUE();',s.index('DEFINE_REX_FUNC(sub_8212ED20)')))
        s='extern "C" void jmo_asset(const char*);\n'+s[:slot]+'\n if(ctx.r4.u32) jmo_asset((const char*)REX_RAW_ADDR(ctx.r4.u32));'+s[slot:]
        hooks.remove('asset')
    if '0x82138798;' in s and 'sub_821F89C8(ctx, base);' in s:
        slot=s.index('\n',s.index('sub_821F89C8(ctx, base);',s.index('0x82138798;')))
        s='#include <cstdio>\n'+s[:slot]+r'''
    // jmo_driver_alias: locally override only the 16-byte display name.
    if (ctx.r3.u32 == 0 && REX_LOAD_U32(ctx.r31.u32+32)==0) {
      if (auto* fp = std::fopen("driver.txt","rb")) {
        char name[17]{};
        int c=0,n=0;
        while ((c=std::fgetc(fp))!=EOF && c!=10 && c!=13 && n<16) {
          if (c<32 || c>126) {n=16;break;}
          name[n++]=char(c);
        }
        std::fclose(fp);
        if (n>0 && n<=15) {
          for(unsigned i=0;i<16;++i) REX_STORE_U8(ctx.r1.u32+104+i,static_cast<unsigned char>(name[i]));
        }
      }
    }'''+s[slot:]
        hooks.remove('driver')
    swap='__imp__VdSwap(ctx, base);'
    if swap in s:
        assert s.count(swap)==1
        s='extern "C" void jmo_frame(const unsigned char*);\n#include <cstdlib>\n#include <cstdio>\n#include <chrono>\n'+s.replace(swap,r'''
    {
      jmo_frame((const unsigned char*)base);
      static const bool measure = std::getenv("JMO_PERF")!=nullptr;
      if(measure) {
        using clock=std::chrono::steady_clock;
        static auto start=clock::now();
        static unsigned frames=0;
        auto now=clock::now();
        double t=std::chrono::duration<double>(now-start).count();
        if(t>=1.0) {
          auto width=REX_STACK_LOAD_U32(ctx.r1.u32 + 96);
          auto height=REX_STACK_LOAD_U32(ctx.r1.u32 + 100);
          if(FILE* f=std::fopen("logs/frames.csv","a")){
            std::fprintf(f,"%lld,%u,%u,%u,%.5f,%.3f\n",(long long)std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::system_clock::now().time_since_epoch()).count(),width,height,frames,t,frames/t);
            std::fclose(f);
          }
          frames=0; start=now;
        }
        ++frames;
      }
    }
    '''+swap)
        hooks.remove('frame')
    if old!=s:pending[p]=s
assert not changes and not hooks,(changes,hooks)
for p,s in pending.items():p.write_text(s)
print('Updated',len(pending),'translation units')
