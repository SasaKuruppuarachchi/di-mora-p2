// DI-MORA P2 ETC CAN1 frames -- 2026 RECONSTRUCTION. Layout: daq/spec/dbc_change_requests/etc.md
#include "etc_can.h"

#include <string.h>

namespace etc {
namespace can {

void putBits(uint8_t* d, int start, int len, uint32_t v) {
  for (int i = 0; i < len; ++i) {
    const int b = start + i;
    if (v & (1u << i)) d[b >> 3] |= (uint8_t)(1u << (b & 7));
    else d[b >> 3] &= (uint8_t)~(1u << (b & 7));
  }
}

uint32_t getBits(const uint8_t* d, int start, int len) {
  uint32_t v = 0;
  for (int i = 0; i < len; ++i) {
    const int b = start + i;
    if (d[b >> 3] & (1u << (b & 7))) v |= 1u << i;
  }
  return v;
}

static uint32_t rawU(float phys, float factor, uint32_t maxraw) {
  float r = phys / factor + 0.5f;
  if (r < 0) r = 0;
  if (r > (float)maxraw) r = (float)maxraw;
  return (uint32_t)r;
}

// GEAR_TORQUE_REQ (gear.md): Request [0|2] (0 none, 1 cut, 2 blip), IgnCutHw [2|1], ShiftId [4|4],
// BlipTarget [8|8, 0.5 %], BlipDuration [16|8, 2 ms] (remaining budget), Counter [24|8]
bool unpackTorqueReq(const uint8_t* d, uint8_t dlc, TorqueReq* o) {
  if (dlc < 4) return false;
  o->kind = (uint8_t)getBits(d, 0, 2);
  o->ign_cut_hw = (uint8_t)getBits(d, 2, 1);
  o->shift_id = (uint8_t)getBits(d, 4, 4);
  o->blip_pct = getBits(d, 8, 8) * 0.5f;
  o->remaining_ms = (uint16_t)(getBits(d, 16, 8) * 2);
  o->counter = (uint8_t)getBits(d, 24, 8);
  return true;
}

void packTorqueReq(const TorqueReq& c, uint8_t d[8]) {
  memset(d, 0, 8);
  putBits(d, 0, 2, c.kind);
  putBits(d, 2, 1, c.ign_cut_hw);
  putBits(d, 4, 4, c.shift_id);
  putBits(d, 8, 8, rawU(c.blip_pct, 0.5f, 200));
  putBits(d, 16, 8, rawU((float)c.remaining_ms, 2.0f, 255));
  putBits(d, 24, 8, c.counter);
}

// ETC_CMD: MapSelect [0|4] (15 = keep), CalCommand [4|4], CalKey [8|16], Counter [24|8]
bool unpackEtcCmd(const uint8_t* d, uint8_t dlc, EtcCmd* o) {
  if (dlc < 4) return false;
  o->map_select = (uint8_t)getBits(d, 0, 4);
  o->cal_cmd = (uint8_t)getBits(d, 4, 4);
  o->key = (uint16_t)getBits(d, 8, 16);
  o->counter = (uint8_t)getBits(d, 24, 8);
  return true;
}

void packEtcCmd(const EtcCmd& c, uint8_t d[8]) {
  memset(d, 0, 8);
  putBits(d, 0, 4, c.map_select);
  putBits(d, 4, 4, c.cal_cmd);
  putBits(d, 8, 16, c.key);
  putBits(d, 24, 8, c.counter);
}

// ETC_STATUS: bytes 0-3 keep the layout the gear controller already parses (gear.md):
// TorqueIntervention [0|2], BspdOk [2|1], BrakeActive [3|1], MotorEnabled [4|1], SdcClosed [5|1],
// ThrottleActual [8|8, 0.5 %], ThrottleTarget [16|8, 0.5 %], Counter [24|8],
// PedalPosition [32|8, 0.5 %], State [40|4], Map [44|4], FaultFlags [48|16]
void packStatus(const EtcController& c, uint8_t counter, uint8_t d[8]) {
  memset(d, 0, 8);
  putBits(d, 0, 2, c.shiftActive());
  putBits(d, 2, 1, (c.faults() & F_BSPD) == 0);
  putBits(d, 3, 1, c.brakeActive());
  putBits(d, 4, 1, c.outputs().motor_enable);
  putBits(d, 5, 1, c.outputs().sdc_ok);
  putBits(d, 8, 8, rawU(c.position(), 0.5f, 200));
  putBits(d, 16, 8, rawU(c.target(), 0.5f, 200));
  putBits(d, 24, 8, counter);
  putBits(d, 32, 8, rawU(c.pedal(), 0.5f, 200));
  putBits(d, 40, 4, c.state());
  putBits(d, 44, 4, c.mapIndex());
  putBits(d, 48, 16, c.faults());
}

// ETC_SENSORS: Apps1Voltage [0|12, 0.002 V], Apps2Voltage [12|12], Tps1Voltage [24|12],
// Tps2Voltage [36|12], MotorDuty [48|8 signed, 1 %], Counter [56|8]
void packSensors(const Inputs& in, float duty, uint8_t counter, uint8_t d[8]) {
  memset(d, 0, 8);
  putBits(d, 0, 12, rawU(in.apps1_v, 0.002f, 4095));
  putBits(d, 12, 12, rawU(in.apps2_v, 0.002f, 4095));
  putBits(d, 24, 12, rawU(in.tps1_v, 0.002f, 4095));
  putBits(d, 36, 12, rawU(in.tps2_v, 0.002f, 4095));
  int dp = (int)(duty * 100.0f + (duty >= 0 ? 0.5f : -0.5f));
  if (dp > 100) dp = 100;
  if (dp < -100) dp = -100;
  putBits(d, 48, 8, (uint32_t)(uint8_t)(int8_t)dp);
  putBits(d, 56, 8, counter);
}

// ETC_DIAG: BseVoltage [0|12, 0.002 V], MotorCurrent [12|12, 0.01 A], SupplyA [24|8, 0.025 V],
// SupplyB [32|8, 0.025 V], BatteryVoltage [40|8, 0.1 V], CalStep [48|4], reserved [52|4], Counter [56|8]
void packDiag(const Inputs& in, uint8_t cal_step, uint8_t counter, uint8_t d[8]) {
  memset(d, 0, 8);
  putBits(d, 0, 12, rawU(in.bse_v, 0.002f, 4095));
  putBits(d, 12, 12, rawU(in.motor_current_a < 0 ? -in.motor_current_a : in.motor_current_a, 0.01f, 4095));
  putBits(d, 24, 8, rawU(in.supply_a_v, 0.025f, 255));
  putBits(d, 32, 8, rawU(in.supply_b_v, 0.025f, 255));
  putBits(d, 40, 8, rawU(in.battery_v, 0.1f, 255));
  putBits(d, 48, 4, cal_step & 15);
  putBits(d, 56, 8, counter);
}

}  // namespace can
}  // namespace etc
