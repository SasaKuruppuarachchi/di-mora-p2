// DI-MORA P2 ETC CAN1 frames -- 2026 RECONSTRUCTION.
//
// PROPOSED messages: they are not yet in daq/spec/can_dbc (see the change request
// daq/spec/dbc_change_requests/etc.md). Hand-written pack/unpack with the CAN1 conventions
// (11-bit IDs, Intel/little-endian signals, raw = (phys - offset) / factor). Once the DBC
// is updated, replace these with the cantools-generated functions from dimora_can.
#pragma once
#include <stdint.h>

#include "etc_core.h"

namespace etc {
namespace can {

static const uint32_t ID_GEAR_TORQUE_REQ = 0x0A2;  // GCU -> ETC (proposed by the gear controller, gear.md)
static const uint32_t ID_ETC_STATUS = 0x0B0;       // ETC, 50 Hz (bytes 0-3 as gear.md, extended to 8)
static const uint32_t ID_ETC_SENSORS = 0x0B1;      // ETC, 50 Hz
static const uint32_t ID_ETC_DIAG = 0x0B2;         // ETC, 10 Hz
static const uint32_t ID_ETC_CMD = 0x0B8;          // DASH / MCB / laptop -> ETC (proposed)

static const uint32_t PERIOD_STATUS_MS = 20;
static const uint32_t PERIOD_SENSORS_MS = 20;
static const uint32_t PERIOD_DIAG_MS = 100;

// little-endian bit field helpers (DBC Intel start bit = LSB)
void putBits(uint8_t* d, int start, int len, uint32_t v);
uint32_t getBits(const uint8_t* d, int start, int len);

struct TorqueReq { uint8_t kind; uint8_t ign_cut_hw; uint8_t shift_id; float blip_pct; uint16_t remaining_ms; uint8_t counter; };
struct EtcCmd { uint8_t map_select; uint8_t cal_cmd; uint16_t key; uint8_t counter; };

bool unpackTorqueReq(const uint8_t* d, uint8_t dlc, TorqueReq* out);
bool unpackEtcCmd(const uint8_t* d, uint8_t dlc, EtcCmd* out);
void packTorqueReq(const TorqueReq& c, uint8_t d[8]);   // for tests (the GCU owns this frame)
void packEtcCmd(const EtcCmd& c, uint8_t d[8]);

// ETC_STATUS (8 bytes)
void packStatus(const EtcController& c, uint8_t counter, uint8_t d[8]);
// ETC_SENSORS (8 bytes): sensor volts, duty
void packSensors(const Inputs& in, float duty, uint8_t counter, uint8_t d[8]);
// ETC_DIAG (8 bytes)
void packDiag(const Inputs& in, uint8_t cal_step, uint8_t counter, uint8_t d[8]);

}  // namespace can
}  // namespace etc
