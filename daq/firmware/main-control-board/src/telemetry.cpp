#include "telemetry.h"

#include <string.h>

void Telemetry::begin(HardwareSerial& port, uint32_t baud, uint8_t shdnPin) {
  pinMode(shdnPin, OUTPUT);
  digitalWrite(shdnPin, HIGH);  // radio on
  port_ = &port;
  port_->begin(baud);
  // The default 64-byte UART TX buffer is smaller than one packet.
  static uint8_t txExtra[1024];
  port_->addMemoryForWrite(txExtra, sizeof(txExtra));
  memset(slots_, 0, sizeof(slots_));
  enabled_ = true;
}

void Telemetry::offer(uint8_t bus, uint16_t id, const uint8_t* data, uint8_t dlc) {
  for (unsigned i = 0; i < dimora::TELEMETRY_SCHEDULE_LEN; ++i) {
    const dimora::TlmRate& r = dimora::TELEMETRY_SCHEDULE[i];
    if (r.bus == bus && r.id == id) {
      if (dlc > 8) dlc = 8;
      memcpy(slots_[i].data, data, dlc);
      slots_[i].dlc = dlc;
      slots_[i].fresh = true;
      return;
    }
  }
}

void Telemetry::service(uint32_t nowMs) {
  if (!enabled_ || nowMs - lastPacketMs_ < 100) return;
  lastPacketMs_ = nowMs;
  packer_.begin(nowMs);
  for (unsigned i = 0; i < dimora::TELEMETRY_SCHEDULE_LEN; ++i) {
    Slot& s = slots_[i];
    const dimora::TlmRate& r = dimora::TELEMETRY_SCHEDULE[i];
    if (!s.fresh || nowMs - s.lastSentMs < r.period_ms) continue;
    if (!packer_.add(r.bus, r.id, s.data, s.dlc)) break;  // full: rest goes next time
    s.fresh = false;
    s.lastSentMs = nowMs;
  }
  const uint16_t n = packer_.finish(frame_);
  // Never block the loop: drop the packet if the UART buffer cannot take it.
  if (n && port_->availableForWrite() >= (int)n) {
    port_->write(frame_, n);
    bytes_ += n;
  }
}

void Telemetry::text(const char* s) {
  if (!enabled_) return;
  const size_t len = strnlen(s, dimora::TLM_MAX_PAYLOAD);
  const uint16_t n = packer_.frame(dimora::TLM_TYPE_TEXT, (const uint8_t*)s, (uint8_t)len, frame_);
  port_->write(frame_, n);
}
