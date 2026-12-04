// DI-MORA P2 DAQ -- telemetry framing, SD log format, CRC (2026 reconstruction).
//
// Plain C++11, no Arduino dependency, so it builds on the Teensy and on a PC
// (the Python tests compile it with g++). The byte layouts here are specified in
// daq/spec/protocol.md and mirrored in daq/software/src/dimora_daq/protocol.py.
#pragma once
#include <stdint.h>
#include <string.h>

namespace dimora {

// ---------------------------------------------------------------- buses
enum Bus : uint8_t {
  BUS_CAN0 = 0,      // ECU bus (Haltech)
  BUS_CAN1 = 1,      // auxiliary / DAQ bus
  BUS_INTERNAL = 2,  // main-board pseudo-bus (log markers etc.)
};

// ---------------------------------------------------------------- CRC
// CRC-16/CCITT-FALSE: poly 0x1021, init 0xFFFF, no reflection, xorout 0.
// Check value for "123456789" is 0x29B1.
inline uint16_t crc16_ccitt(const uint8_t* data, uint32_t len, uint16_t crc = 0xFFFF) {
  for (uint32_t i = 0; i < len; ++i) {
    crc ^= (uint16_t)data[i] << 8;
    for (int b = 0; b < 8; ++b) crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
  }
  return crc;
}

inline void put_u16(uint8_t* p, uint16_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
inline void put_u32(uint8_t* p, uint32_t v) {
  p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24);
}

// ---------------------------------------------------------------- telemetry
// Frame: A5 5A | type | seq | len | payload[len] | crc16 (LE) over type..payload.
static const uint8_t TLM_SYNC0 = 0xA5;
static const uint8_t TLM_SYNC1 = 0x5A;
static const uint8_t TLM_TYPE_CAN_BATCH = 0x01;
static const uint8_t TLM_TYPE_TEXT = 0x02;
static const uint8_t TLM_MAX_PAYLOAD = 240;
static const uint8_t TLM_OVERHEAD = 7;  // 2 sync + type + seq + len + 2 crc

// Packs CAN records into CAN_BATCH frames.
// Payload: u32 t_ms (LE) then records of [u16 id|bus<<11 (LE)][u8 dlc][dlc bytes].
class TelemetryPacker {
 public:
  TelemetryPacker() : seq_(0), len_(0), open_(false) {}

  // Start a batch stamped with the main-board time in ms.
  void begin(uint32_t t_ms) {
    put_u32(payload_, t_ms);
    len_ = 4;
    open_ = true;
  }
  bool empty() const { return !open_ || len_ <= 4; }
  bool fits(uint8_t dlc) const { return open_ && (uint32_t)len_ + 3u + dlc <= TLM_MAX_PAYLOAD; }

  // Returns false if the record does not fit (caller should finish() and begin()).
  bool add(uint8_t bus, uint16_t id, const uint8_t* data, uint8_t dlc) {
    if (dlc > 8) dlc = 8;
    if (!fits(dlc)) return false;
    put_u16(payload_ + len_, (uint16_t)((id & 0x7FF) | ((uint16_t)(bus & 0x3) << 11)));
    payload_[len_ + 2] = dlc;
    memcpy(payload_ + len_ + 3, data, dlc);
    len_ = (uint8_t)(len_ + 3 + dlc);
    return true;
  }

  // Writes the complete frame into out (needs TLM_MAX_PAYLOAD + TLM_OVERHEAD bytes).
  // Returns the frame length, or 0 if nothing to send.
  uint16_t finish(uint8_t* out) {
    if (empty()) { open_ = false; return 0; }
    uint16_t n = frame(TLM_TYPE_CAN_BATCH, payload_, len_, out);
    open_ = false;
    return n;
  }

  uint16_t frame(uint8_t type, const uint8_t* payload, uint8_t len, uint8_t* out) {
    out[0] = TLM_SYNC0;
    out[1] = TLM_SYNC1;
    out[2] = type;
    out[3] = seq_++;
    out[4] = len;
    memcpy(out + 5, payload, len);
    put_u16(out + 5 + len, crc16_ccitt(out + 2, 3u + len));
    return (uint16_t)(TLM_OVERHEAD + len);
  }

 private:
  uint8_t seq_;
  uint8_t len_;
  bool open_;
  uint8_t payload_[TLM_MAX_PAYLOAD];
};

// ---------------------------------------------------------------- SD log
// File = 64-byte header + N x 16-byte records (32 records per 512-byte sector).
static const char LOG_MAGIC[8] = {'D', 'M', 'P', '2', 'L', 'O', 'G', 0};
static const uint16_t LOG_VERSION = 1;
static const uint16_t LOG_HEADER_SIZE = 64;
static const uint16_t LOG_RECORD_SIZE = 16;

struct LogHeader {          // little-endian, packed to exactly 64 bytes
  char magic[8];            // "DMP2LOG\0"
  uint16_t version;         // 1
  uint16_t header_size;     // 64
  uint16_t record_size;     // 16
  uint16_t file_index;      // LOGnnnnn number
  uint32_t open_ms;         // millis() when the file was opened
  char firmware[16];        // NUL-padded firmware version string
  uint8_t reserved[28];
} __attribute__((packed));
static_assert(sizeof(LogHeader) == 64, "LogHeader must be 64 bytes");

struct LogRecord {          // little-endian, packed to exactly 16 bytes
  uint32_t t_us_lo;         // bits 0..31 of the 40-bit microsecond timestamp
  uint8_t t_us_hi;          // bits 32..39
  uint8_t bus_dlc;          // bus << 4 | dlc
  uint16_t can_id;          // 11-bit identifier (bits 11..15 zero)
  uint8_t data[8];          // zero-padded
} __attribute__((packed));
static_assert(sizeof(LogRecord) == 16, "LogRecord must be 16 bytes");

inline void make_log_header(LogHeader* h, uint16_t file_index, uint32_t open_ms, const char* fw) {
  memset(h, 0, sizeof(*h));
  memcpy(h->magic, LOG_MAGIC, 8);
  h->version = LOG_VERSION;
  h->header_size = LOG_HEADER_SIZE;
  h->record_size = LOG_RECORD_SIZE;
  h->file_index = file_index;
  h->open_ms = open_ms;
  strncpy(h->firmware, fw, sizeof(h->firmware) - 1);
}

inline void make_log_record(LogRecord* r, uint64_t t_us, uint8_t bus, uint16_t id, const uint8_t* data,
                            uint8_t dlc) {
  if (dlc > 8) dlc = 8;
  r->t_us_lo = (uint32_t)t_us;
  r->t_us_hi = (uint8_t)(t_us >> 32);
  r->bus_dlc = (uint8_t)((bus << 4) | dlc);
  r->can_id = (uint16_t)(id & 0x7FF);
  memset(r->data, 0, 8);
  memcpy(r->data, data, dlc);
}

// Extends a wrapping 32-bit micros() counter to 64 bits. Call at least every 71 minutes.
class Micros64 {
 public:
  Micros64() : last_(0), high_(0) {}
  uint64_t update(uint32_t now) {
    if (now < last_) high_ += (uint64_t)1 << 32;
    last_ = now;
    return high_ | now;
  }
 private:
  uint32_t last_;
  uint64_t high_;
};

// ---------------------------------------------------------------- telemetry schedule
// Which frames are forwarded over the XTend link, and at what rate. The budget
// (~57 records/s, ~0.7 kB/s) fits the XTend factory default of 9600 baud.
// Mirrored in dimora_daq.protocol.TELEMETRY_SCHEDULE.
struct TlmRate { uint8_t bus; uint16_t id; uint16_t period_ms; };
static const TlmRate TELEMETRY_SCHEDULE[] = {
  {BUS_CAN1, 0x130, 200}, {BUS_CAN1, 0x131, 200}, {BUS_CAN1, 0x132, 1000},
  {BUS_CAN1, 0x200, 200}, {BUS_CAN1, 0x201, 200}, {BUS_CAN1, 0x202, 200}, {BUS_CAN1, 0x203, 200},
  {BUS_CAN1, 0x210, 1000}, {BUS_CAN1, 0x211, 1000}, {BUS_CAN1, 0x212, 1000}, {BUS_CAN1, 0x213, 1000},
  {BUS_CAN1, 0x220, 1000}, {BUS_CAN1, 0x221, 1000}, {BUS_CAN1, 0x222, 1000}, {BUS_CAN1, 0x223, 1000},
  {BUS_CAN1, 0x112, 500}, {BUS_CAN1, 0x120, 1000}, {BUS_CAN1, 0x121, 500},
  {BUS_CAN1, 0x300, 500}, {BUS_CAN1, 0x0A1, 500}, {BUS_CAN1, 0x100, 1000},
  {BUS_CAN0, 0x360, 200}, {BUS_CAN0, 0x368, 500}, {BUS_CAN0, 0x3E0, 1000},
};
static const unsigned TELEMETRY_SCHEDULE_LEN = sizeof(TELEMETRY_SCHEDULE) / sizeof(TELEMETRY_SCHEDULE[0]);

}  // namespace dimora
