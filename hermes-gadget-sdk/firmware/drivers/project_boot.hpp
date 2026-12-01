#pragma once
#include <cstdint>
namespace hg {
// A deliberate software hand-off skips exactly one menu. A power cycle never does.
constexpr bool project_skip_menu(uint32_t selected, uint32_t running, bool software_reset) {
  return software_reset && selected != 0 && selected == running;
}
constexpr int project_button_at(int x, int y) {
  return y >= 112 && y < 232 ? (x >= 24 && x < 232 ? 1 : x >= 248 && x < 456 ? 2 : 0) : 0;
}
}
