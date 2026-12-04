// SD-card logger for the main control board (2026 reconstruction).
// Every CAN frame seen or sent is stored as a 16-byte record (dimora_proto.h).
// Frames are queued in RAM from the loop and written to the card in 512-byte
// sectors, so a slow SD write never drops CAN traffic (up to ~4 s of buffer).
#pragma once
#include <Arduino.h>
#include <SD.h>

#include "dimora_proto.h"

class SdLogger {
 public:
  enum State { OFF = 0, LOGGING = 1, SD_ERROR = 2, CARD_FULL = 3 };

  bool begin(const char* firmware);
  // Queue one record (loop context only). Returns false if the RAM ring is full.
  bool log(uint64_t t_us, uint8_t bus, uint16_t id, const uint8_t* data, uint8_t dlc);
  // Write full sectors to the card; call every loop iteration.
  void service();
  State state() const { return state_; }
  uint32_t dropped() const { return dropped_; }
  uint16_t fileIndex() const { return index_; }

 private:
  static const uint32_t RING_RECORDS = 4096;  // 64 KiB
  static const uint32_t SECTOR_RECORDS = 512 / sizeof(dimora::LogRecord);
  dimora::LogRecord ring_[RING_RECORDS];
  uint32_t head_ = 0, tail_ = 0;  // head = write position, tail = next record to flush
  uint32_t dropped_ = 0;
  uint32_t lastFlushMs_ = 0;
  uint16_t index_ = 0;
  File file_;
  State state_ = OFF;
};
