#pragma once
#include <atomic>
#include <windows.h>
#include <Xinput.h>
#include <chrono>
#include <mutex>
#include <cmath>
#include <algorithm>
#include <fstream>
#include <bit>
#include <cstdio>
#include <vector>
namespace route {
struct P { float x,y,z,v; };
struct Track {char key[4];int n,loop;std::vector<P> nodes; std::vector<uint32_t> mesh;};
static std::vector<Track> tracks;
static std::atomic<int> track{-1};
using Clock=std::chrono::steady_clock;
struct Box{P lo,hi;};
struct Frame {bool lights;Box cars[8];int count;P eye; float m[16],speed; int id; Clock::time_point t;float fov;};
static Frame last{};
static std::atomic<bool> paused{false},enabled{true};
static void controls(bool active){
 paused.store(active);
 using ReadPad=DWORD(WINAPI*)(DWORD,XINPUT_STATE*);
 static auto poll=(ReadPad)GetProcAddress(GetModuleHandleW(L"xinput1_4.dll"),"XInputGetState");
 static bool held=false;
 if(!poll)return;
 XINPUT_STATE pad{};bool pressed=false;
 for(int i=0;i<4;i++)if(poll(i,&pad)==ERROR_SUCCESS && (pad.Gamepad.wButtons & XINPUT_GAMEPAD_LEFT_THUMB)){pressed=true;break;}
 if(active && pressed && !held){
   bool on=!enabled.load();
   std::ofstream w("line.tmp",std::ios::trunc);w<<(on?1:0);w.close();
   if(w && MoveFileExW(L"line.tmp",L"line.cfg",MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH))enabled=on;
 }
 held=pressed;
}
static std::mutex mut;
static float dist2(P a,P b){float x=a.x-b.x,y=a.y-b.y,z=a.z-b.z;return x*x+y*y+z*z;}
static void init(){
 int state=1;if(std::ifstream("line.cfg")>>state)enabled=state!=0;
 std::ifstream in("routes.dat",std::ios::binary);char sig[4];
 if(!in.read(sig,4)||memcmp(sig,"JMO1",4))return;
 std::ifstream geom("mesh.dat",std::ios::binary);
 for(int j=0;j<7;++j){
  Track t{};
  if(!in.read(t.key,4)||!in.read((char*)&t.n,4)||!in.read((char*)&t.loop,4)||t.n<100||t.n>30000)break;
  t.nodes.resize(t.n);
  if(!in.read((char*)t.nodes.data(),t.n*sizeof(P)))break;
  char id[4]; uint32_t bytes=0;
  if(!geom.read(id,4)||memcmp(id,t.key,4)||!geom.read((char*)&bytes,4)||bytes!=360*((t.n+2)/3-(t.loop?0:2)))break;
  t.mesh.resize(bytes/4);
  if(!geom.read((char*)t.mesh.data(),bytes))break;
  tracks.emplace_back(std::move(t));
 }
}
static void note(const char* fmt,...){
 static bool debug=std::getenv("JMO_PERF");
 if(debug)if(auto f=std::fopen("logs/guide.log","a")){va_list a;va_start(a,fmt);std::vfprintf(f,fmt,a);va_end(a);std::fclose(f);}
}

// One material and one strip per track. The renderer writes the real depth buffer,
// so cars, dust, shadows and scenery participate in normal game rendering.
struct Lane {
 volatile uint32_t* vb=nullptr;
 int trackId=-1,retry=0,nearest=-1,tick=0;
 bool visible=true;
 std::vector<float> level;
 float pace=0;
 void reset(){vb=nullptr;retry=0;nearest=trackId=-1;pace=0;tick=0;}
 static uint32_t be(float x){return __builtin_bswap32(std::bit_cast<uint32_t>(x));}
 static bool match(const uint32_t* a,const Track& tr) {
  for(auto i:{size_t(0),tr.mesh.size()/12*6,tr.mesh.size()-6})
   if(a[i]!=tr.mesh[i]||a[i+1]!=tr.mesh[i+1]||a[i+4]!=tr.mesh[i+4]||a[i+5]!=tr.mesh[i+5])return false;
  return true;
 }
 static bool readable(uintptr_t a,size_t length){
  for(uintptr_t i=a;i<a+length;){
   MEMORY_BASIC_INFORMATION m{};
   if(!VirtualQuery((void*)i,&m,sizeof(m))||m.State!=MEM_COMMIT||(m.Protect&(PAGE_NOACCESS|PAGE_GUARD)))return false;
   i=(uintptr_t)m.BaseAddress+m.RegionSize;
  }
  return true;
 }
 void find(const unsigned char* base,const Track& tr) {
  // The engine allocates terrain streams as page-aligned physical resources.
  uintptr_t end=uintptr_t(base)+0x100000000ull;
  auto bytes=tr.mesh.size()*4;
  for(uintptr_t pos=end-0x20000000;pos<end;){
   MEMORY_BASIC_INFORMATION m{};
   if(!VirtualQuery((void*)pos,&m,sizeof(m)))break;
   auto next=std::min(end,uintptr_t(m.BaseAddress)+m.RegionSize);
   if(next<=pos)break;
   if(m.State==MEM_COMMIT&&(m.Protect&(PAGE_READONLY|PAGE_READWRITE))&&!(m.Protect&PAGE_GUARD)){
    for(auto a=pos;a<next&&a+bytes<=end;a+=4096){
     auto p=(uint32_t*)a;
     if(p[0]!=tr.mesh[0]||p[1]!=tr.mesh[1]||!readable(a,bytes)||!match(p,tr))continue;
     bool ok=true;
     for(size_t j=0;j<tr.mesh.size();j+=6)if(p[j]!=tr.mesh[j]||p[j+1]!=tr.mesh[j+1]){ok=false;break;}
     if(!ok)continue;
     vb=p;visible=p[2]==tr.mesh[2];level.assign(tr.mesh.size()/90,0);
     note("bound %.4s %llx visible %d\n",tr.key,a-uintptr_t(base),visible);return;
    }
   }
   pos=next;
  }
  note("lane not bound %.4s\n",tr.key);
 }
 void update(const unsigned char* base,const Frame& f,bool menu){
  if(f.id<0||f.id>=int(tracks.size()))return;
  auto& tr=tracks[f.id];
  if(trackId!=f.id){reset();trackId=f.id;}
  if(!vb){if(retry-->0)return;retry=90;find(base,tr);if(!vb)return;}
  if(menu&&visible==enabled.load())return;
  if(!readable(uintptr_t(vb),24)||!readable(uintptr_t(vb+tr.mesh.size()-6),24)||
     !readable(uintptr_t(vb+tr.mesh.size()/12*6),24)||!match(const_cast<uint32_t*>(vb),tr)){reset();return;}
  if(visible!=enabled.load()){
   visible=enabled.load();
   for(size_t i=2;i<tr.mesh.size();i+=6)vb[i]=visible?tr.mesh[i]:be(-30000.f);
   note("visibility %d\n",visible);
  }
  if(!visible||menu)return;
  P car=f.eye;
  if(f.count==8){
    auto a=f.cars[0].lo,b=f.cars[0].hi;
    car={(a.x+b.x)*.5f,(a.y+b.y)*.5f,(a.z+b.z)*.5f};
  }
  float best=1e12f;int ix=0;
  auto test=[&](int j){float d=dist2(car,tr.nodes[j]);if(d<best){best=d;ix=j;}};
  if(nearest>=0)for(int k=-18;k<=22;k++){
   int j=nearest+k;
   if(tr.loop)j=(j+tr.n)%tr.n;
   if(j>=0&&j<tr.n)test(j);
  }
  if(best>6400)for(int j=0;j<tr.n;++j)test(j);
  nearest=ix;
  if(!((tick++)%120))note("draw %d ix %d speed %.1f target %.1f\n",f.id,ix,pace,tr.nodes[ix].v);
  // Low-pass the measured speed. Only the approach changes the colour of a
  // fixed road marker. No animation phase, scroll offset or blinking.
  pace+=std::clamp((f.speed-pace)*.105f,-1.4f,1.4f);
  if(tick%3)return;
  const int count=int(level.size());
  for(int step=-3;step<65;step++){
   int i=ix/3+step-(tr.loop?0:1);
   if(tr.loop)i=(i+count)%count;
   if(i<0||i>=count)continue;
   int node=3*(i+(tr.loop?0:1));
   float target=tr.nodes[node].v;
   float dist=std::max(0.f,float(step)*12.f);
   float look=std::min(1.f,dist/120.f);
   float excess=pace+look*9.f-target;
   float goal=std::clamp((excess+9.f)/34.f,0.f,1.f)*std::clamp((670.f-dist)/200.f,0.f,1.f);
   float& k=level[i];
   if(std::abs(goal-k)>.045f)k+=std::clamp((goal-k)*.36f,-.085f,.085f);
   uint32_t u=be((16.f+std::round(k*108.f))/256.f);
   if(vb[i*90+3]!=u)for(int v=0;v<15;++v)vb[i*90+6*v+3]=u;
  }
 }
};
static Lane lane;
}
extern "C" void jmo_asset(const char* path){
 using namespace route;
 if(!path||!*path)return;
 std::string str(path,strnlen(path,260));
 for(auto& c:str){if(c=='\\')c='/';else if(c>='A'&&c<='Z')c+=32;}
 auto k=str.find("env/");
 if(k!=str.npos&&str.size()>=k+9){
  for(int i=0;i<(int)tracks.size();i++)if(!memcmp(str.data()+k+4,tracks[i].key,4)){
    if(track.exchange(i)!=i)note("course %d %s\n",i,str.c_str());return;
  }
 }
}
#include "rumble.h"
extern "C" void jmo_frame(const unsigned char* base){
 using namespace route;
 auto get=[&](uint32_t a){return __builtin_bswap32(*(const volatile uint32_t*)(base+a));};
 auto fl=[&](uint32_t a){return std::bit_cast<float>(get(a));};
 uint32_t ui=get(0x825139b0);
 auto ptr=[](uint32_t addr){return addr>=0x40000000 && addr<0x50000000;};
 if(!ptr(ui)||!ptr(get(ui+8))||get(ui+4)<24){paused=false;rumble().reset();return;}
 auto active=[&](int id){auto p=get(get(ui+8)+4*id);return ptr(p)&&base[p+160]==1;};
 bool menu=active(11);
 controls(menu);
 rumble().update(base,!menu&&(active(22)||active(23))&&!active(13));
 if(!menu&&!active(22)&&!active(23)){lane.reset();return;}
 if(menu&&!lane.vb)return;
 uint32_t g=get(0x825138d0);
 if(g<0x40000000||g>0x5ffff000)return;
 uint32_t proj=g+0x350;
 if(fl(proj+44)!=-1 || !(fl(proj)>.4f&&fl(proj)<4.f))return;
 Frame s{};s.lights=active(13);s.fov=fl(proj+256);s.t=Clock::now();s.id=track.load();
 auto eye=[&](int j){uint32_t a=proj-64+4*j;return -fl(a)*fl(proj-16)-fl(a+4)*fl(proj-12)-fl(a+8)*fl(proj-8);};
 s.eye={eye(0),eye(4),eye(8),0};
 for(int i=0;i<16;i++)s.m[i]=fl(proj+64+i*4);
 // The last contiguous group of dynamic bounds is the vehicle set.
 uint32_t boxes=get(0x82517560);
 if(ptr(boxes)&&!(boxes&15)){
  MEMORY_BASIC_INFORMATION info{};
  if(VirtualQuery(base+boxes,&info,sizeof(info))&&info.State==MEM_COMMIT&&!(info.Protect&(PAGE_NOACCESS|PAGE_GUARD))){
   auto bytes=uintptr_t(info.BaseAddress)+info.RegionSize-uintptr_t(base+boxes);
   int lim=int(std::min<size_t>(bytes/48,3072)),run=0;
   for(int i=0;i<lim;i++){
    auto a=boxes+i*48;
    if(base[a+32]!=1){run=0;continue;}
    if(++run<8)continue;
    auto first=a-7*48;
    P lo{fl(first),fl(first+4),fl(first+8)},hi{fl(first+16),fl(first+20),fl(first+24)};
    if(!(dist2(lo,s.eye)<3600 && hi.z-lo.z>3.4f && hi.z-lo.z<24))continue;
    for(int j=0;j<8;j++){
     auto addr=first+j*48;
     s.cars[j]={{fl(addr),fl(addr+4),fl(addr+8)},{fl(addr+16),fl(addr+20),fl(addr+24)}};
    }
    s.count=8;
   }
  }
 }
 std::lock_guard lock(mut);
 float dt=std::chrono::duration<float>(s.t-last.t).count();
 if(dt>0.002f && dt<.25f && s.id==last.id){
  float speed=std::sqrt(dist2(s.eye,last.eye))/dt;
  s.speed=std::lerp(last.speed,speed<260?speed:last.speed,1-std::exp(-6*dt));
 }
 last=s;
 lane.update(base,s,menu);
 static int n=0;if((n++%120)==0)note("camera %d %.2f %.2f %.2f speed %.1f\n",s.id,s.eye.x,s.eye.y,s.eye.z,s.speed);
}
struct RaceGuide : rex::ui::DialogBase {

 RaceGuide(){route::init();route::note("courses %zd\n",route::tracks.size());}
 bool Draw(ImGuiIO& io)override{
 using namespace route;
 if(paused){
   auto d=ImGui::GetForegroundDrawList();
   bool on=enabled.load(); float h=io.DisplaySize.y/1080.f,w=io.DisplaySize.x/2;
   auto pt=[&](float x,float y){return ImVec2(w+x*h,y*h);};
   d->AddRectFilled(pt(-282,925),pt(282,998),IM_COL32(10,14,19,228),11*h);
   d->AddRectFilled(pt(-263,938),pt(-178,985),IM_COL32(228,234,238,255),12*h);
   auto text=[&](float x,float y,float size,ImU32 c,const char* t){d->AddText(ImGui::GetFont(),size*h,pt(x,y),c,t);};
   text(-239,945,31,IM_COL32(18,27,33,255),"L3");
   text(-142,943,34,IM_COL32_WHITE,"RACING LINE");
   text(158,943,34,on?IM_COL32(88,249,169,255):IM_COL32(245,197,116,255),on?"ON":"OFF");
   return true;
 }
 return true;
 }
};
