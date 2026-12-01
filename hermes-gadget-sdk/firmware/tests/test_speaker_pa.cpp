#include <deque>
#include "check.hpp"
#include "speaker_pa.hpp"

namespace {
struct FakeSpeaker {
  std::deque<int16_t> queue;
  bool pa = false;
  hg::SpeakerPa gate{
      [this](void* chunk, size_t bytes) {
        auto* out = static_cast<int16_t*>(chunk);
        size_t n = 0;
        for (; n < bytes / sizeof(int16_t) && !queue.empty(); ++n) {
          out[n] = queue.front();
          queue.pop_front();
        }
        return n * sizeof(int16_t);
      },
      [this] { queue.clear(); },
      [this](bool on) { pa = on; }};
};
}  // namespace

TEST("SpeakerPa: abort empties the queue at once and keeps audio queued after it") {
  FakeSpeaker s;
  s.queue = {1, 1, 1, 1};
  int16_t chunk[2] = {};
  uint32_t generation = 0;
  CHECK_EQ(s.gate.receive(chunk, sizeof(chunk), generation), sizeof(chunk));
  CHECK(s.gate.enable(generation));
  CHECK(s.pa);
  s.gate.abort();
  CHECK(!s.pa);
  CHECK(s.queue.empty());
  // A reply that starts before the speaker task runs again must play in full.
  s.queue = {2, 2, 2};
  CHECK_EQ(s.gate.receive(chunk, sizeof(chunk), generation), sizeof(chunk));
  CHECK_EQ(chunk[0], int16_t(2));
  CHECK(s.gate.enable(generation));
  CHECK_EQ(s.queue.size(), size_t(1));
}

TEST("SpeakerPa: a chunk taken before abort cannot turn the amplifier back on") {
  FakeSpeaker s;
  s.queue = {1, 1};
  int16_t chunk[2] = {};
  uint32_t generation = 0;
  CHECK_EQ(s.gate.receive(chunk, sizeof(chunk), generation), sizeof(chunk));
  s.gate.abort();
  CHECK(!s.gate.enable(generation));
  CHECK(!s.pa);
  CHECK_EQ(s.gate.receive(chunk, sizeof(chunk), generation), size_t(0));
  CHECK(s.gate.enable(generation));
  s.gate.disable();
  CHECK(!s.pa);
}

TEST("SpeakerPa: active-LOW GPIO stays off between playback and after stale abort") {
  bool pin_high = hg::speaker_pa_level(false, true);  // FNK0104S idle level
  std::deque<int16_t> queue{7, 8};
  hg::SpeakerPa gate{
      [&queue](void* data, size_t bytes) {
        auto* out = static_cast<int16_t*>(data);
        size_t count = 0;
        while (!queue.empty() && (count + 1) * sizeof(int16_t) <= bytes) {
          out[count++] = queue.front();
          queue.pop_front();
        }
        return count * sizeof(int16_t);
      },
      [&queue] { queue.clear(); },
      [&pin_high](bool on) { pin_high = hg::speaker_pa_level(on, true); }};
  CHECK(pin_high);  // codec initialization must not enable the amplifier
  int16_t chunk[2] = {};
  uint32_t generation = 0;
  CHECK_EQ(gate.receive(chunk, sizeof(chunk), generation), sizeof(chunk));
  CHECK(gate.enable(generation));
  CHECK(!pin_high);  // LOW only while actually playing
  gate.disable();   // normal end-of-audio tail has drained
  CHECK(pin_high);
  queue = {9, 10};
  CHECK_EQ(gate.receive(chunk, sizeof(chunk), generation), sizeof(chunk));
  gate.abort();
  CHECK(pin_high);
  CHECK(!gate.enable(generation));
  CHECK(pin_high);  // previously queued audio cannot re-enable it after cancellation
  queue = {11, 12};
  CHECK_EQ(gate.receive(chunk, sizeof(chunk), generation), sizeof(chunk));
  CHECK(gate.enable(generation));
  CHECK(!pin_high);  // next reply still plays
  gate.disable();
  CHECK(pin_high);
  CHECK_EQ(hg::speaker_pa_level(true, false), true);   // existing active-HIGH boards
  CHECK_EQ(hg::speaker_pa_level(false, false), false);
}
