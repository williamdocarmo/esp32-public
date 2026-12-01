#include <initializer_list>
#include <utility>

#include "project_boot.hpp"
#include <cassert>
int main() {
 for(bool software : {false,true}) for(unsigned selected : {0u,0x10000u,0x310000u}) for(unsigned running : {0x10000u,0x310000u})
   assert(hg::project_skip_menu(selected,running,software)==(software && selected==running));
 assert(hg::project_button_at(24,112)==1);
 assert(hg::project_button_at(231,231)==1);
 assert(hg::project_button_at(248,112)==2);
 assert(hg::project_button_at(455,231)==2);
 for(auto p : {std::pair<int,int>{23,112},{232,112},{247,112},{456,112},{24,111},{24,232}})
   assert(hg::project_button_at(p.first,p.second)==0);
}
