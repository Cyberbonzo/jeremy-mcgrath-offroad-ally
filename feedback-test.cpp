#include "port/src/feedback.h"
#include <cassert>
#include <cstdio>
using namespace jmo_ff;
int main(){
 assert(drive(0,1)==0 && drive(1,1)==1 && drive(.75f,0)==0);
 assert(drive(.15f,1)>.30f);
 for(int i=0;i<100;i++){
  auto a=drive(i*.01f,.8f);
  assert(a<=.8f && a<=drive((i+1)*.01f,.8f));
 }
 Limits L{1,60,.1f,.5f,.25f,1,.75f,.8f,1,0,1};
 Wheels w;
 for(auto& t:w)t={.7f,110,0,0,96,96,1,96,0};
 for(auto table:{0x82002358u,0x82002958u,0x820030f0u,0x820036a0u,0x82003c28u}){
  assert(vehicleClass(table));
  assert(!vehicleClass(table+4));
  Mixer check;auto sample=w;
  check.mix(sample,L,1.f/60);
  sample[0].travel+=.25f;
  auto pulse=check.mix(sample,L,1.f/60);
  assert(pulse.heavy>0 && pulse.light>0);
 }
 assert(!vehicleClass(0) && !vehicleClass(0x82013358u));
 Mixer pad;
 auto tick=[&]{return pad.mix(w,L,1.f/60);};
 auto silent=[](Output o){return !o.heavy&&!o.light;};
 for(int i=0;i<60;i++)assert(silent(tick()));
 w[0].travel=.94f;
 auto rough=tick();assert(rough.heavy>0&&rough.light>0);
 for(int j=0;j<60;++j)tick();
 assert(silent(tick()));
 w[2].angular=0;
 auto skid=tick();assert(skid.light>.5f && !skid.heavy);
 for(auto& t:w)t.travel=t.load=0;
 for(int j=0;j<60;++j)tick();
 assert(silent(tick()));
 w[1].travel=.5f;w[1].load=500;w[1].shock=18;
 assert(tick().heavy>rough.heavy);
 w[1].shock=0;
 for(int i=0;i<60;i++)tick();
 assert(silent(tick()));
 for(auto& t:w)t.vx=10;
 assert(tick().heavy==1);
 assert(silent(pad.mix(w,L,.3f)));
 assert(silent(tick()));
 w[0].travel=NAN;
 assert(silent(tick()));
 assert(silent(pad.mix(w,{},.01f)));
 puts("OK: five class IDs, adjacent and invalid IDs, steady, compression, skid, airborne, landing, impact, timeout, malformed data");
}
