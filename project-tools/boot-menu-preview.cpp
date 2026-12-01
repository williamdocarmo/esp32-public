#include "project_menu.hpp"
#include <fstream>
#include <vector>
int main() {
 std::vector<uint16_t> pixels(480*320);
 hg::Canvas canvas(pixels.data(),480,320,false);
 hg::draw_project_menu(canvas);
 std::ofstream out("/tmp/fnk-boot-menu.ppm",std::ios::binary);
 out<<"P6\n480 320\n255\n";
 for(auto p:pixels) {char rgb[3]={char(((p>>11)&31)*255/31),char(((p>>5)&63)*255/63),char((p&31)*255/31)};out.write(rgb,3);}
}
