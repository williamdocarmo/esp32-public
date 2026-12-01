#pragma once
#include "port.hpp"
#include "hg/canvas.hpp"
#include "nvs.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "../../drivers/project_boot.hpp"
#include "../../drivers/project_menu.hpp"
#include <atomic>
namespace fnk {
inline std::atomic<bool> boot_menu{false};
inline std::atomic<int> boot_choice{0};
inline bool skip_menu() {
  uint32_t once = 0;
  nvs_handle_t h;
  if (nvs_open("project_boot", NVS_READWRITE, &h) == ESP_OK) {
    nvs_get_u32(h, "once", &once);
    nvs_erase_key(h, "once");
    nvs_commit(h);
    nvs_close(h);
  }
  const auto* running = esp_ota_get_running_partition();
  return running && hg::project_skip_menu(once, running->address, esp_reset_reason() == ESP_RST_SW);
}
inline bool handoff(const esp_partition_t* target) {
  nvs_handle_t h;
  if (!target || nvs_open("project_boot", NVS_READWRITE, &h) != ESP_OK) return false;
  const bool saved = nvs_set_u32(h, "once", target->address) == ESP_OK && nvs_commit(h) == ESP_OK;
  nvs_close(h);
  return saved && esp_ota_set_boot_partition(target) == ESP_OK;
}
inline void draw_menu(hg::Display& display, bool error = false) {
  auto info = display.info();
  int rows = display.framebuffer_rows();
  if (rows <= 0) rows = info.height;
  display.set_backlight(100);
  for (int y = 0; y < info.height; y += rows) {
    display.set_frame_origin(y);
    hg::Canvas c(display.framebuffer(), info.width, info.height, info.swap_bytes, 0, y, rows);
    hg::draw_project_menu(c, error);
    display.flush(y, std::min<int>(y + rows, info.height));
  }
  display.set_frame_origin(0);
}
}
