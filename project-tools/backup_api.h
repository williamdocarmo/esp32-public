#pragma once
#include <WebServer.h>
#include <esp_flash.h>
#include <esp_ota_ops.h>
#include <esp_partition.h>
#include "backup_key.h"

// Only built into the temporary recovery image, never the original sketch.
static WebServer backupServer(8088);
static bool backupAuthorized() {
  if (backupServer.header("X-Backup-Key") == BACKUP_KEY) return true;
  backupServer.send(403, "text/plain", "forbidden");
  return false;
}
static void backupBegin() {
  const char* headers[] = {"X-Backup-Key"};
  backupServer.collectHeaders(headers, 1);
  backupServer.on("/info", HTTP_GET, [] {
    if (!backupAuthorized()) return;
    const esp_partition_t* running = esp_ota_get_running_partition();
    const esp_partition_t* previous = esp_ota_get_next_update_partition(nullptr);
    uint8_t sha[32]; char hex[65] = {};
    if (!previous || esp_partition_get_sha256(previous, sha) != ESP_OK) {
      backupServer.send(500, "text/plain", "previous image invalid"); return;
    }
    for (int i = 0; i < 32; ++i) sprintf(hex + i * 2, "%02x", sha[i]);
    String body = "{\"flash_size\":" + String(ESP.getFlashChipSize()) +
      ",\"running_offset\":" + String(running->address) +
      ",\"previous_offset\":" + String(previous->address) +
      ",\"previous_size\":" + String(previous->size) +
      ",\"previous_image_sha256\":\"" + hex + "\"}";
    backupServer.send(200, "application/json", body);
  });
  backupServer.on("/flash", HTTP_GET, [] {
    if (!backupAuthorized()) return;
    uint32_t offset = strtoul(backupServer.arg("offset").c_str(), nullptr, 10);
    uint32_t size = strtoul(backupServer.arg("size").c_str(), nullptr, 10);
    if (!size || size > 65536 || offset > ESP.getFlashChipSize() ||
        size > ESP.getFlashChipSize() - offset) {
      backupServer.send(400, "text/plain", "invalid range"); return;
    }
    // Read before sending the header so a flash error is never a valid dump.
    uint8_t* data = static_cast<uint8_t*>(malloc(size));
    if (!data) { backupServer.send(503, "text/plain", "no memory"); return; }
    if (esp_flash_read(nullptr, data, offset, size) != ESP_OK) {
      free(data); backupServer.send(500, "text/plain", "read error"); return;
    }
    backupServer.setContentLength(size);
    backupServer.send(200, "application/octet-stream", "");
    auto client = backupServer.client();
    size_t done = 0;
    while (done < size && client.connected()) {
      size_t n = client.write(data + done, size - done);
      if (!n) break;
      done += n;
    }
    free(data);
  });
  backupServer.on("/restore-original", HTTP_POST, [] {
    if (!backupAuthorized()) return;
    const esp_partition_t* previous = esp_ota_get_next_update_partition(nullptr);
    uint8_t sha[32]; char hex[65] = {};
    if (previous && esp_partition_get_sha256(previous, sha) == ESP_OK) {
      for (int i = 0; i < 32; ++i) sprintf(hex + i * 2, "%02x", sha[i]);
    }
    if (!previous || backupServer.arg("sha256") != hex ||
        esp_ota_set_boot_partition(previous) != ESP_OK) {
      backupServer.send(409, "text/plain", "image mismatch or boot selection failed"); return;
    }
    backupServer.send(200, "text/plain", "restarting original image");
    delay(250); ESP.restart();
  });
  backupServer.begin();
}
static void backupTick() { backupServer.handleClient(); }
