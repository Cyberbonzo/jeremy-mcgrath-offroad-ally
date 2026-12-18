#pragma once
#include "feedback.h"
#include <thread>
#include <condition_variable>
namespace route {
class Rumble {
 using SetPad=DWORD(WINAPI*)(DWORD,XINPUT_VIBRATION*);
 SetPad send=nullptr;
 jmo_ff::Mixer mixer;
 Clock::time_point then{},expires{},next{};
 std::mutex guard;
 std::condition_variable changed;
 std::thread watchdog;
 XINPUT_VIBRATION current{};
 uint32_t owner=0;
 bool done=false;
 float gain=.80f;
 void silence(){
  if(send&&(current.wLeftMotorSpeed||current.wRightMotorSpeed)){
   current={};
   auto status=send(0,&current);note("rumble stop status=%lu\n",status);
  }
 }
 void timer(){
  std::unique_lock lock(guard);
  while(!done){
   changed.wait_for(lock,std::chrono::milliseconds(45));
   if(Clock::now()>=expires)silence();
  }
  silence();
 }
 void output(jmo_ff::Output o){
  auto now=Clock::now();
  auto motor=[&](float x){return WORD(std::lround(jmo_ff::drive(x,gain)*255)*257);};
  XINPUT_VIBRATION v{motor(o.heavy),motor(o.light)};
  std::lock_guard lock(guard);
  if(!v.wLeftMotorSpeed&&!v.wRightMotorSpeed){silence();return;}
  if(!send){
   send=(SetPad)GetProcAddress(GetModuleHandleW(L"xinput1_4.dll"),"XInputSetState");
   if(!send)return;
   watchdog=std::thread([this]{timer();});
  }
  expires=now+std::chrono::milliseconds(135);
  if((current.wLeftMotorSpeed||current.wRightMotorSpeed)&&now<next)return;
  next=now+std::chrono::milliseconds(28);
  if(current.wLeftMotorSpeed==v.wLeftMotorSpeed&&current.wRightMotorSpeed==v.wRightMotorSpeed)return;
  auto status=send(0,&v);
  if(status==ERROR_SUCCESS)current=v;
  note("rumble L=%u R=%u wheels=%d hit=%.2f bump=%.3f slip=%.2f status=%lu\n",
       unsigned(v.wLeftMotorSpeed),unsigned(v.wRightMotorSpeed),o.contacts,o.hit,o.bump,o.slip,status);
 }
 public:
 Rumble(){
  float v;
  if(std::ifstream("rumble.cfg")>>v && v>=0 && v<=100)gain=v*.01f;
 }
 ~Rumble(){
  {std::lock_guard lock(guard);done=true;}
  changed.notify_one();
  if(watchdog.joinable())watchdog.join();
 }
 void reset(){
  if(!owner)return;
  owner=0;mixer={};output({});
 }
 void update(const unsigned char* base,bool racing){
  if(!racing||gain==0){reset();return;}
  DWORD pid=0;GetWindowThreadProcessId(GetForegroundWindow(),&pid);
  if(pid!=GetCurrentProcessId()){reset();return;}
  auto u=[base](uint32_t a){return __builtin_bswap32(*reinterpret_cast<const volatile uint32_t*>(base+a));};
  auto f=[&](uint32_t a){return std::bit_cast<float>(u(a));};
  auto ok=[base](uint32_t a,size_t count){
   if(a<0x40000000||a>0x4fff0000||(a&3))return false;
   MEMORY_BASIC_INFORMATION m{};
   return VirtualQuery(base+a,&m,sizeof(m))&&m.State==MEM_COMMIT&&!(m.Protect&(PAGE_NOACCESS|PAGE_GUARD))
    &&uintptr_t(base+a)+count<=uintptr_t(m.BaseAddress)+m.RegionSize;
  };
  const auto manager=u(0x82516ad0);
  if(!ok(manager,0x1b4)){reset();return;}
  const auto car=u(manager+0x1b0); // slot array, independent of standings
  if(!ok(car,0x4fac)||!jmo_ff::vehicleClass(u(car))){reset();return;}
  auto a=car+0x4f80;
  jmo_ff::Limits lim{f(a),f(a+4),f(a+8),f(a+12),f(a+16),f(a+20),
                     f(a+24),f(a+28),f(a+32),f(a+36),f(a+40)};
  if(!lim.valid()){reset();return;}
  jmo_ff::Wheels wheels;
  for(unsigned i=0;i<4;++i){
   auto w=car+0x1df0+i*0x320;
   if(u(w)!=0x82013358){reset();return;}
   wheels[i]={f(w+0xa0),f(w+0xb4),f(w+0x190),f(w+0x170),f(w+0x174),
              f(w+0x184),f(w+0x1b4),f(w+0x160),f(w+0x164)};
  }
  auto now=Clock::now();
  if(owner!=car){
   reset();owner=car;then=now;
   note("rumble bound car=%08x impulse=%.1f:%.1f compression=%.2f:%.2f slip=%.2f:%.2f gain=%.2f\n",
        car,lim.minImpulse,lim.maxImpulse,lim.minCompression,lim.maxCompression,lim.minSlip,lim.maxSlip,gain);
   return;
  }
  float dt=std::chrono::duration<float>(now-then).count();then=now;
  output(mixer.mix(wheels,lim,dt));
 }
};
inline Rumble& rumble(){static Rumble pad;return pad;}
}
