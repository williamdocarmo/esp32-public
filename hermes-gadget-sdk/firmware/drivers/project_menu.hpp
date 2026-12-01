#pragma once
#include "hg/canvas.hpp"
namespace hg {
inline void draw_project_menu(Canvas& c, bool error = false) {
    c.fill_rect(0, 0, 480, 320, 0x0862);
    c.text(24, 24, "Painel // HERMES", 2, 0x4eff);
    c.text(24, 65, "CHOOSE PROJECT", 3, 0xffff);
    c.text(24, 92, "Tap to start. No automatic selection.", 1, 0x9d35);
    for (int i = 0; i < 2; ++i) {
      int x = i ? 248 : 24;
      uint16_t accent = i ? 0xbaff : 0x4eff;
      c.fill_round_rect(x, 112, 208, 120, 12, 0x1126);
      c.rect(x, 112, 208, 120, accent);
      c.text(x + 16, 132, i ? "02 // VOICE" : "01 // PANEL", 1, accent);
      c.text(x + 16, 160, i ? "HERMES" : "Painel", 2, 0xffff);
      c.text(x + 16, 202, i ? "Live assistant" : "Project monitor", 1, 0x9d35);
    }
    c.text(24, 264, error ? "Image unavailable. Choose another project." : "Microphone off while choosing.", 1, error ? 0xfca0 : 0x9d35);
    c.text(24, 290, "BOOT: start Hermes", 1, 0x4eff);
}
}
