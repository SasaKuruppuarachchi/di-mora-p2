// DI-MORA P2 ETC CAN1 frames -- 2026 RECONSTRUCTION.
//
// These messages are defined in daq/spec/can_dbc (merged from dbc_change_requests/etc.md).
// The bit layout comes from the cantools-generated dimora_can code (di_mora_p2_can1_*_pack/unpack,
// daq/firmware/lib/dimora_can); this file only maps the ETC's app-level structs to the raw signals
// (physical -> raw with rounding and saturation). firmware/can_conformance (CI) round-trips that
// mapping against the generated code.
#pragma once
#include <stdint.h>

#include "di_mora_p2_can1.h"
#include "etc_core.h"

namespace etc {
namespace can {

static const uint32_t ID_GEAR_TORQUE_REQ = DI_MORA_P2_CAN1_GEAR_TORQUE_REQ_FRAME_ID;  // 0x0A2 GCU -> ETC
static const uint32_t ID_ETC_STATUS = DI_MORA_P2_CAN1_ETC_STATUS_FRAME_ID;    // 0x0B0 ETC, 50 Hz
static const uint32_t ID_ETC_SENSORS = DI_MORA_P2_CAN1_ETC_SENSORS_FRAME_ID;  // 0x0B1 ETC, 50 Hz
static const uint32_t ID_ETC_DIAG = DI_MORA_P2_CAN1_ETC_DIAG_FRAME_ID;        // 0x0B2 ETC, 10 Hz
static const uint32_t ID_ETC_CMD = DI_MORA_P2_CAN1_ETC_CMD_FRAME_ID;          // 0x0B8 DASH / MCB / laptop -> ETC

static const uint32_t PERIOD_STATUS_MS = DI_MORA_P2_CAN1_ETC_STATUS_CYCLE_TIME_MS;    // 20
static const uint32_t PERIOD_SENSORS_MS = DI_MORA_P2_CAN1_ETC_SENSORS_CYCLE_TIME_MS;  // 20
static const uint32_t PERIOD_DIAG_MS = DI_MORA_P2_CAN1_ETC_DIAG_CYCLE_TIME_MS;        // 100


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
