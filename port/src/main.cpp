#include <rex/app/title_app.h>
#include <rex/ui/ui_system.h>
#include <imgui.h>
#include "generated/default/JMO_init.h"
#include "route.h"
class JmoApp : public rex::app::TitleApp {
 public:
  JmoApp() : TitleApp("JMO", GetRecompiledModule()) {}
  void OnRun() override {
    GetUI().AddDialog(std::make_unique<RaceGuide>());
    TitleApp::OnRun();
  }
};
REX_TITLE_APP(JmoApp)
