#pragma once
#include <algorithm>
#include <cmath>
#include <array>
#include <cstdint>
namespace jmo_ff {
// Five car classes in the supported XEX share the same wheel and feedback layout.
// Reject other objects before reading the suspension or the tuning block.
inline constexpr bool vehicleClass(std::uint32_t table){
 switch(table){
  case 0x82002358u: case 0x82002958u: case 0x820030f0u:
  case 0x820036a0u: case 0x82003c28u: return true;
  default: return false;
 }
}
// Quantities read from the vehicle and wheel simulation, in the game's units.
struct Limits {
 float minImpulse,maxImpulse,minCompression,maxCompression,minMotor,maxMotor,
       duration,minSlip,maxSlip,minTire,maxTire;
 bool valid()const{
  return 0<=minImpulse && minImpulse<maxImpulse && maxImpulse<500 &&
    0<=minCompression && minCompression<maxCompression && maxCompression<10 &&
    0<=minMotor && minMotor<maxMotor && maxMotor<=1 && duration>0 && duration<=2 &&
    0<=minSlip && minSlip<maxSlip && maxSlip<=2 && 0<=minTire && minTire<maxTire && maxTire<=1;
 }
};
struct Wheel {
 float travel,load,shock,side,forward,angular,radius,vx,vy;
 bool valid() const {
  return travel>=0 && travel<=12 && std::abs(load)<1e6f && std::abs(shock)<5000 &&
    std::abs(side)<1500 && std::abs(forward)<1500 && std::abs(angular)<5000 &&
    radius>.1f && radius<8 && std::abs(vx)<1500 && std::abs(vy)<1500;
 }
};
using Wheels=std::array<Wheel,4>;
struct Output {float heavy=0,light=0,bump=0,slip=0,hit=0;int contacts=0;};
inline float unit(float x){return std::clamp(x,0.f,1.f);}
inline float scale(float x,float lo,float hi){return unit((x-lo)/(hi-lo));}
// Small requests on handheld actuators often fall below their starting torque.
// Compress the output range while preserving zero, full scale and user gain.
inline float drive(float x,float gain){
 return unit(gain)*std::sqrt(unit(x))*(.80f+.20f*unit(x));
}
struct Mixer {
 bool fresh=true;
 float age=0,major=0,life=0,light=0,road=0,vx=0,vy=0;
 float last[4]{};
 Output mix(const Wheels& wheels,const Limits& lim,float dt){
  Output out;
  if(!lim.valid()||!(dt>0 && dt<.12f)||!std::all_of(wheels.begin(),wheels.end(),
      [](const Wheel& w){return w.valid();})){*this={};return out;}
  float x=0,y=0,shock=0,slip=0,bump=0;
  for(int i=0;i<4;i++){
   const auto& w=wheels[i];
   x+=w.vx*.25f;y+=w.vy*.25f;
   if(w.travel>.001f && w.load>0){
    ++out.contacts;
    // Compare spring travel over a nominal 60 Hz physics step. Ignore constant sag.
    bump=std::max(bump,(w.travel-last[i])/std::max(.75f,dt*60.f));
    shock=std::max(shock,w.shock);
    const float edge=w.radius*w.angular;
    const float speed=std::hypot(w.forward,w.side);
    // Combine a locked/spinning wheel with lateral skid, suppress noise near rest.
    float tire=std::hypot(w.side,edge-w.forward)/std::max({speed,std::abs(edge),6.f});
    slip=std::max(slip,unit(tire));
   }
   last[i]=w.travel;
  }
  float prev=std::hypot(vx,vy),speed=std::hypot(x,y);
  const float loss=prev-speed;
  vx=x;vy=y;
  if(fresh||std::hypot(x,y)>460 || (speed<2 && prev<3)){
   fresh=false;major=road=light=life=age=0;return out;
  }
  // The wheel impulse covers suspension bottom-out. A sudden chassis velocity
  // loss also catches hits on walls without vertical spring movement.
  float hit=std::max(shock,std::max(0.f,loss-95.f*dt));
  float impact=scale(hit,lim.minImpulse,lim.maxImpulse);
  float surface=scale(bump,lim.minCompression,lim.maxCompression);
  float skid=scale(slip,lim.minSlip,lim.maxSlip)*unit(speed/15.f);
  out.hit=hit;out.bump=bump;out.slip=slip;
  age+=dt;
  float heavy=major*unit(1.f-age/std::max(life,.001f));
  if(impact>0){
   float force=std::lerp(lim.minMotor,lim.maxMotor,std::sqrt(impact));
   if(force>=heavy){heavy=major=force;life=lim.duration*(.19f+.57f*std::sqrt(impact));age=0;}
  }
  road=std::max(road-dt*2.95f,surface>0?.76f*std::lerp(lim.minMotor,lim.maxMotor,std::sqrt(surface)):0.f);
  float tire=skid>0?std::lerp(lim.minTire,lim.maxTire,skid):0.f;
  light=std::max(light-dt*4.75f,tire);
  out.heavy=std::max(heavy,road);
  out.light=std::max(.79f*light,.57f*road);
  return out;
 }
};
}
