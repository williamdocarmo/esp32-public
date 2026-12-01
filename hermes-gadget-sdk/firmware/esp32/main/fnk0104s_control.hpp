#pragma once
// Local recovery controls for this deployment. All App calls go through its
// existing event queue, just like the USB console; HTTP never mutates the core.
#include "port.hpp"
#include "fnk0104s_boot.hpp"
#include "esp_http_server.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "freertos/task.h"
#include <cstring>
#include <string>
#if __has_include("fnk0104s_local.h")
#include "fnk0104s_local.h"
#endif
#ifndef FNK_CONTROL_KEY
#define FNK_CONTROL_KEY ""
#endif
#ifndef FNK_PANEL_SHA256
#define FNK_PANEL_SHA256 ""
#endif
#ifndef FNK_PANEL_NEXT_SHA256
#define FNK_PANEL_NEXT_SHA256 ""
#endif
#ifndef FNK_PANEL_PREVIOUS_SHA256
#define FNK_PANEL_PREVIOUS_SHA256 ""
#endif

namespace fnk {
inline esp_timer_handle_t recovery_timer = nullptr;
inline bool select_panel() {
  const esp_partition_t* target = esp_partition_find_first(ESP_PARTITION_TYPE_APP, ESP_PARTITION_SUBTYPE_APP_OTA_1, nullptr);
  esp_app_desc_t desc{};
  uint8_t hash[32]; char hex[65] = {};
  if (!target || esp_ota_get_partition_description(target, &desc) != ESP_OK ||
      std::strcmp(desc.project_name, "arduino-lib-builder") != 0 ||
      esp_partition_get_sha256(target, hash) != ESP_OK) return false;
  for (int i = 0; i < 32; ++i) sprintf(hex + i * 2, "%02x", hash[i]);
  return ((std::strlen(FNK_PANEL_SHA256) == 64 && std::strcmp(hex, FNK_PANEL_SHA256) == 0) ||
          (std::strlen(FNK_PANEL_NEXT_SHA256) == 64 && std::strcmp(hex, FNK_PANEL_NEXT_SHA256) == 0) ||
          (std::strlen(FNK_PANEL_PREVIOUS_SHA256) == 64 && std::strcmp(hex, FNK_PANEL_PREVIOUS_SHA256) == 0)) && handoff(target);
}
inline bool authorized(httpd_req_t* r) {
  char key[80] = {};
  if (std::strlen(FNK_CONTROL_KEY) == 64 &&
      httpd_req_get_hdr_value_str(r, "X-Backup-Key", key, sizeof(key)) == ESP_OK &&
      std::strcmp(key, FNK_CONTROL_KEY) == 0) return true;
  httpd_resp_send_err(r, HTTPD_403_FORBIDDEN, "forbidden");
  return false;
}
inline void start_recovery_timer() {
  esp_timer_create_args_t args{};
  args.name = "panel-fallback";
  args.callback = [](void*) { if (select_panel()) esp_restart(); };
  if (esp_timer_create(&args, &recovery_timer) == ESP_OK)
    esp_timer_start_once(recovery_timer, 300LL * 1000000);
}
inline void confirm_pairing() {
  if (recovery_timer) {
    esp_timer_stop(recovery_timer);
    esp_timer_delete(recovery_timer);
    recovery_timer = nullptr;
  }
}
inline esp_err_t console(httpd_req_t* r) {
  if (!authorized(r)) return ESP_OK;
  if (r->content_len < 1 || r->content_len > 1000) return httpd_resp_send_err(r, HTTPD_400_BAD_REQUEST, "invalid length");
  std::string command(r->content_len, '\0');
  size_t received = 0;
  while (received < command.size()) {
    int n = httpd_req_recv(r, command.data() + received, command.size() - received);
    if (n <= 0) return ESP_FAIL;
    received += n;
  }
  if (boot_menu && command == "status") return httpd_resp_sendstr(r, "@status {\"project\":\"hermes\",\"boot_menu\":true,\"microphone_open\":false}");
  if (boot_menu && command == "diag") {
    hg::json::Value d = hg::json::Value::object();
    hgp::diag::report(d);
    d.set("boot_menu", true).set("reset_code", static_cast<int>(esp_reset_reason()));
    auto reply = "@diag " + d.dump();
    return httpd_resp_send(r, reply.data(), reply.size());
  }
  if (command == "project hermes") {
    if (boot_menu) boot_choice = 2;
    return httpd_resp_sendstr(r, "starting Hermes");
  }
  if (command == "project menu") {
    httpd_resp_sendstr(r, "restarting project menu");
    vTaskDelay(pdMS_TO_TICKS(250));
    esp_restart();
  }
  if (boot_menu && command == "set tailnet off") {
    hgp::NvsStorage storage;
    if (!storage.begin() || !storage.set("tailnet", "off"))
      return httpd_resp_send_err(r, HTTPD_500_INTERNAL_SERVER_ERROR, "cannot save recovery setting");
    httpd_resp_sendstr(r, "@ok tailnet off");
    vTaskDelay(pdMS_TO_TICKS(250));
    esp_restart();
  }
  if (boot_menu) return httpd_resp_send_err(r, HTTPD_400_BAD_REQUEST, "choose a project first");
  // Authenticated local maintenance: narrow call controls and Tailnet provisioning.
  if (command != "status" && command != "diag" && command != "cancel" &&
      command != "screen on" && command != "screen off" && command != "projects" && command != "settings" &&
      command != "wifi-setup" && command != "wifi-setup close" &&
      command != "call on" && command != "call off" && command != "call interrupt" &&
      command != "mic-mute on" && command != "mic-mute off" && command != "cut" && command != "sound-test" &&
      command.rfind("say ", 0) != 0 && command.rfind("set ts_key ", 0) != 0 &&
      command.rfind("set screen_timeout ", 0) != 0 &&
      command != "set server ws://100.100.100.1:8765/gadget" &&
      command != "set tailnet on" && command != "set tailnet off") return httpd_resp_send_err(r, HTTPD_403_FORBIDDEN, "command not allowed");
  auto* request = hgp::ConsoleRequest::create();
  std::string reply;
  if (!hgp::events::post(hgp::EventType::Console, command.data(), command.size(), 0, request)) {
    request->release(); reply = "@error device busy";
  } else if (!request->wait(3000)) reply = "@error device busy";
  else reply = request->reply();
  request->release();
  httpd_resp_set_type(r, "text/plain");
  return httpd_resp_send(r, reply.data(), reply.size());
}
inline esp_err_t panel(httpd_req_t* r) {
  if (!authorized(r)) return ESP_OK;
  if (!select_panel()) return httpd_resp_send_err(r, HTTPD_500_INTERNAL_SERVER_ERROR, "panel image mismatch");
  httpd_resp_sendstr(r, "restarting preserved panel");
  vTaskDelay(pdMS_TO_TICKS(250));
  esp_restart();
  return ESP_OK;
}
inline esp_err_t install_panel(httpd_req_t* r) {
  if (!authorized(r)) return ESP_OK;
  const auto* target = esp_partition_find_first(ESP_PARTITION_TYPE_APP, ESP_PARTITION_SUBTYPE_APP_OTA_1, nullptr);
  if (!target || target == esp_ota_get_running_partition() || r->content_len < 1024 ||
      r->content_len > target->size || std::strlen(FNK_PANEL_NEXT_SHA256) != 64)
    return httpd_resp_send_err(r, HTTPD_400_BAD_REQUEST, "invalid panel upload");
  esp_ota_handle_t handle;
  if (esp_ota_begin(target, r->content_len, &handle) != ESP_OK)
    return httpd_resp_send_err(r, HTTPD_500_INTERNAL_SERVER_ERROR, "cannot begin panel update");
  char buffer[4096]; int left = r->content_len;
  while (left > 0) {
    int n = httpd_req_recv(r, buffer, std::min<int>(sizeof(buffer), left));
    if (n <= 0 || esp_ota_write(handle, buffer, n) != ESP_OK) {
      esp_ota_abort(handle);
      return httpd_resp_send_err(r, HTTPD_500_INTERNAL_SERVER_ERROR, "panel upload interrupted");
    }
    left -= n;
  }
  if (esp_ota_end(handle) != ESP_OK) return httpd_resp_send_err(r, HTTPD_400_BAD_REQUEST, "invalid panel image");
  uint8_t hash[32]; char hex[65] = {}; esp_app_desc_t desc{};
  if (esp_partition_get_sha256(target, hash) != ESP_OK || esp_ota_get_partition_description(target, &desc) != ESP_OK)
    return httpd_resp_send_err(r, HTTPD_400_BAD_REQUEST, "panel verification failed");
  for (int i = 0; i < 32; ++i) sprintf(hex + i * 2, "%02x", hash[i]);
  if (std::strcmp(hex, FNK_PANEL_NEXT_SHA256) || std::strcmp(desc.project_name, "arduino-lib-builder"))
    return httpd_resp_send_err(r, HTTPD_400_BAD_REQUEST, "unexpected panel fingerprint; boot target unchanged");
  return httpd_resp_sendstr(r, "panel installed and verified; boot target unchanged");
}
inline esp_err_t crash_dump(httpd_req_t* r) {
  if (!authorized(r)) return ESP_OK;
  const auto* p = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_COREDUMP, nullptr);
  if (!p) return httpd_resp_send_err(r, HTTPD_404_NOT_FOUND, "no crash partition");
  httpd_resp_set_type(r, "application/octet-stream");
  char buffer[2048];
  for (size_t at = 0; at < p->size; at += sizeof(buffer)) {
    size_t len = std::min<size_t>(sizeof(buffer), p->size - at);
    if (esp_partition_read(p, at, buffer, len) != ESP_OK || httpd_resp_send_chunk(r, buffer, len) != ESP_OK) return ESP_FAIL;
  }
  return httpd_resp_send_chunk(r, nullptr, 0);
}
inline void start() {
  if (std::strlen(FNK_CONTROL_KEY) != 64) return;
  httpd_config_t cfg = HTTPD_DEFAULT_CONFIG();
  cfg.server_port = 8088;
  cfg.ctrl_port = 32769;
  cfg.max_uri_handlers = 4;
  cfg.stack_size = 8192;
  cfg.recv_wait_timeout = 30;
  httpd_handle_t server = nullptr;
  if (httpd_start(&server, &cfg) != ESP_OK) return;
  httpd_uri_t route{};
  route.uri = "/console"; route.method = HTTP_POST; route.handler = &console;
  httpd_register_uri_handler(server, &route);
  route.uri = "/panel"; route.handler = &panel;
  httpd_register_uri_handler(server, &route);
  route.uri = "/install-panel"; route.handler = &install_panel;
  httpd_register_uri_handler(server, &route);
  route.uri = "/crash-dump"; route.method = HTTP_GET; route.handler = &crash_dump;
  httpd_register_uri_handler(server, &route);
}
}  // namespace fnk
