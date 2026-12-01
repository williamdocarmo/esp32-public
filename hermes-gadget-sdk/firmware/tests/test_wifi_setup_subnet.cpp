#include "check.hpp"
#include "wifi_setup_subnet.hpp"

TEST("Wi-Fi setup subnet: avoid the owner's 192.168.4 LAN without dropping its station connection") {
  CHECK_EQ(hg::wifi_setup_address(0xc0a80467,0xffffff00),0xc0a83201u);
  CHECK_EQ(hg::wifi_setup_address(0xc0a80167,0xffffff00),0xc0a80401u);
  CHECK_EQ(hg::wifi_setup_address(0,0),0xc0a80401u);
}

TEST("Wi-Fi setup subnet: broad and narrow station prefixes cannot overlap the AP") {
  CHECK_EQ(hg::wifi_setup_address(0xc0a80467,0xffff0000),0xac1fef01u);
  CHECK_EQ(hg::wifi_setup_address(0xc0a80467,0xffffffff),0xc0a83201u);
  CHECK_EQ(hg::wifi_setup_address(0x0a010203,0xff000000),0xc0a80401u);
  CHECK_EQ(hg::wifi_setup_address(0xc0a80467,0),0u);
  CHECK(hg::setup_subnets_overlap(0xc0a80467,0xffffffff,0xc0a80401,0xffffff00));
  CHECK(!hg::setup_subnets_overlap(0xc0a80467,0xffffff00,0xc0a83201,0xffffff00));
}
