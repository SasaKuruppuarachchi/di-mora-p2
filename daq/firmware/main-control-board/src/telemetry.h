// XTend 900 MHz telemetry downlink (2026 reconstruction).
// Keeps the latest copy of each scheduled frame and, every 100 ms, sends the
// ones that are due and fresh as one CAN_BATCH packet (dimora_proto.h).
#pragma once
#include <Arduino.h>

#include "dimora_proto.h"

class Telemetry {
 public:
  void begin(HardwareSerial& port, uint32_t baud, uint8_t shdnPin);
  // Offer a frame; it is stored only if it is in TELEMETRY_SCHEDULE.
  void offer(uint8_t bus, uint16_t id, const uint8_t* data, uint8_t dlc);
  // Build and send a packet when due; call every loop iteration.
  void service(uint32_t nowMs);
  // Send a short text message (TYPE_TEXT), e.g. boot banner.
  void text(const char* s);
  bool enabled() const { return enabled_; }
  uint32_t bytesSent() const { return bytes_; }

 private:
  struct Slot {
    uint8_t data[8];
    uint8_t dlc;
    bool fresh;
    uint32_t lastSentMs;
  };
  Slot slots_[dimora::TELEMETRY_SCHEDULE_LEN];
  dimora::TelemetryPacker packer_;
  uint8_t frame_[dimora::TLM_MAX_PAYLOAD + dimora::TLM_OVERHEAD];
  HardwareSerial* port_ = nullptr;
  uint32_t lastPacketMs_ = 0;
  uint32_t bytes_ = 0;
  bool enabled_ = false;
};
