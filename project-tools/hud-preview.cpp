#include "hg/ui.hpp"
#include <vector>
#include <fstream>
struct Display: hg::Display {
 std::vector<uint16_t> pixels=std::vector<uint16_t>(480*320);
 hg::DisplayInfo info() const override {return {480,320,false,true};}
 uint16_t* framebuffer() override {return pixels.data();}
 void flush(uint16_t,uint16_t) override {}
};
void save(Display& d,const char* path){std::ofstream f(path,std::ios::binary);f<<"P6\n480 320\n255\n";for(auto p:d.pixels){unsigned char rgb[]={static_cast<unsigned char>(((p>>11)&31)*255/31),static_cast<unsigned char>(((p>>5)&63)*255/63),static_cast<unsigned char>((p&31)*255/31)};f.write(reinterpret_cast<char*>(rgb),3);}}
int main(){Display d;hg::Ui ui(d,true);hg::UiModel m;m.futuristic=true;m.call_available=true;m.link=hg::Link::Online;m.screen=hg::Screen::Ready;m.hud_status="EM ESPERA";m.hud_detail="Pronto para conversar";m.hud_label="CONVERSA";m.hud_text="Ligue a chamada e fale com o Hermes.";m.battery=15;m.volume=70;m.frame=7;ui.render(m);save(d,"/tmp/fnk-hud-off.ppm");m.call_active=true;m.microphone_open=true;m.screen=hg::Screen::Listening;m.hud_status="A OUVIR";m.hud_detail="Fale naturalmente";m.level=18;m.hud_label="HERMES";m.hud_text="Ola Will! Estou pronto para conversar consigo.";ui.render(m);save(d,"/tmp/fnk-hud-on.ppm");m.microphone_open=false;m.microphone_muted=true;m.screen=hg::Screen::Ready;m.hud_status="MIC MUTADO";m.hud_detail="Microfone fechado por si";ui.render(m);save(d,"/tmp/fnk-hud-muted.ppm");m.microphone_muted=false;m.screen=hg::Screen::Thinking;m.researching=true;m.hud_status="A PESQUISAR";m.hud_detail="A consultar fontes na web";m.hud_label="VOCE";m.hud_text="Como vai estar o tempo em cidade no fim de semana?";ui.render(m);save(d,"/tmp/fnk-hud-search.ppm");}
