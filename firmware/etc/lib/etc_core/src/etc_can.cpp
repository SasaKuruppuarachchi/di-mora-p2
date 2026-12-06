// DI-MORA P2 ETC CAN1 frames -- 2026 RECONSTRUCTION. Layout: daq/spec/can_dbc (generated dimora_can code);
// originally proposed in daq/spec/dbc_change_requests/etc.md.
#include "etc_can.h"

#include <string.h>

namespace etc {
namespace can {

// physical -> raw: round to nearest and saturate to 0..maxraw (the generated pack only masks).
static uint32_t rawU(float phys, float factor, uint32_t maxraw) {
  float r = phys / factor + 0.5f;
  if (r < 0) r = 0;
  if (r > (float)maxraw) r = (float)maxraw;
  return (uint32_t)r;
}

// GEAR_TORQUE_REQ (gear.md): Request [0|2] (0 none, 1 cut, 2 blip), IgnCutHw [2|1], ShiftId [4|4],
// BlipTarget [8|8, 0.5 %], BlipDuration [16|8, 2 ms] (remaining budget), Counter [24|8]
bool unpackTorqueReq(const uint8_t* d, uint8_t dlc, TorqueReq* o) {
  di_mora_p2_can1_gear_torque_req_t m;
  if (di_mora_p2_can1_gear_torque_req_unpack(&m, d, dlc) != 0) return false;  // dlc < 4
  o->kind = m.request;
  o->ign_cut_hw = m.ign_cut_hw;
  o->shift_id = m.shift_id;
  o->blip_pct = m.blip_target * 0.5f;
  o->remaining_ms = (uint16_t)(m.blip_duration * 2);
  o->counter = m.counter;
  return true;
}

void packTorqueReq(const TorqueReq& c, uint8_t d[8]) {
  di_mora_p2_can1_gear_torque_req_t m;
  m.request = c.kind;
  m.ign_cut_hw = c.ign_cut_hw;
  m.shift_id = c.shift_id;
  m.blip_target = (uint8_t)rawU(c.blip_pct, 0.5f, 200);
  m.blip_duration = (uint8_t)rawU((float)c.remaining_ms, 2.0f, 255);
  m.counter = c.counter;
  memset(d, 0, 8);
  di_mora_p2_can1_gear_torque_req_pack(d, &m, 8);
}

// ETC_CMD: MapSelect [0|4] (15 = keep), CalCommand [4|4], CalKey [8|16], Counter [24|8]
bool unpackEtcCmd(const uint8_t* d, uint8_t dlc, EtcCmd* o) {
  di_mora_p2_can1_etc_cmd_t m;
  if (di_mora_p2_can1_etc_cmd_unpack(&m, d, dlc) != 0) return false;  // dlc < 4
  o->map_select = m.map_select;
  o->cal_cmd = m.cal_command;
  o->key = m.cal_key;
  o->counter = m.counter;
  return true;
}

void packEtcCmd(const EtcCmd& c, uint8_t d[8]) {
  di_mora_p2_can1_etc_cmd_t m;
  m.map_select = c.map_select;
  m.cal_command = c.cal_cmd;
  m.cal_key = c.key;
  m.counter = c.counter;
  memset(d, 0, 8);
  di_mora_p2_can1_etc_cmd_pack(d, &m, 8);
}

// ETC_STATUS: bytes 0-3 keep the layout the gear controller already parses (gear.md):
// TorqueIntervention [0|2], BspdOk [2|1], BrakeActive [3|1], MotorEnabled [4|1], SdcClosed [5|1],
// ThrottleActual [8|8, 0.5 %], ThrottleTarget [16|8, 0.5 %], Counter [24|8],
// PedalPosition [32|8, 0.5 %], State [40|4], Map [44|4], FaultFlags [48|16]
void packStatus(const EtcController& c, uint8_t counter, uint8_t d[8]) {
  di_mora_p2_can1_etc_status_t m;
  m.torque_intervention = c.shiftActive();
  m.bspd_ok = (c.faults() & F_BSPD) == 0;
  m.brake_active = c.brakeActive();
  m.motor_enabled = c.outputs().motor_enable;
  m.sdc_closed = c.outputs().sdc_ok;
  m.throttle_actual = (uint8_t)rawU(c.position(), 0.5f, 200);
  m.throttle_target = (uint8_t)rawU(c.target(), 0.5f, 200);
  m.counter = counter;
  m.pedal_position = (uint8_t)rawU(c.pedal(), 0.5f, 200);
  m.state = (uint8_t)c.state();
  m.map = c.mapIndex();
  m.fault_flags = c.faults();
  di_mora_p2_can1_etc_status_pack(d, &m, 8);
}

// ETC_SENSORS: Apps1Voltage [0|12, 0.002 V], Apps2Voltage [12|12], Tps1Voltage [24|12],
// Tps2Voltage [36|12], MotorDuty [48|8 signed, 1 %], Counter [56|8]
void packSensors(const Inputs& in, float duty, uint8_t counter, uint8_t d[8]) {
  di_mora_p2_can1_etc_sensors_t m;
  m.apps1_voltage = (uint16_t)rawU(in.apps1_v, 0.002f, 4095);
  m.apps2_voltage = (uint16_t)rawU(in.apps2_v, 0.002f, 4095);
  m.tps1_voltage = (uint16_t)rawU(in.tps1_v, 0.002f, 4095);
  m.tps2_voltage = (uint16_t)rawU(in.tps2_v, 0.002f, 4095);
  int dp = (int)(duty * 100.0f + (duty >= 0 ? 0.5f : -0.5f));
  if (dp > 100) dp = 100;
  if (dp < -100) dp = -100;
  m.motor_duty = (int8_t)dp;
  m.counter = counter;
  di_mora_p2_can1_etc_sensors_pack(d, &m, 8);
}

// ETC_DIAG: BseVoltage [0|12, 0.002 V], MotorCurrent [12|12, 0.01 A], SupplyA [24|8, 0.025 V],
// SupplyB [32|8, 0.025 V], BatteryVoltage [40|8, 0.1 V], CalStep [48|4], reserved [52|4], Counter [56|8]
void packDiag(const Inputs& in, uint8_t cal_step, uint8_t counter, uint8_t d[8]) {
  di_mora_p2_can1_etc_diag_t m;
  m.bse_voltage = (uint16_t)rawU(in.bse_v, 0.002f, 4095);
  m.motor_current = (uint16_t)rawU(in.motor_current_a < 0 ? -in.motor_current_a : in.motor_current_a, 0.01f, 4095);
  m.supply_a = (uint8_t)rawU(in.supply_a_v, 0.025f, 255);
  m.supply_b = (uint8_t)rawU(in.supply_b_v, 0.025f, 255);
  m.battery_voltage = (uint8_t)rawU(in.battery_v, 0.1f, 255);
  m.cal_step = cal_step & 15;
  m.counter = counter;
  di_mora_p2_can1_etc_diag_pack(d, &m, 8);
}

}  // namespace can
}  // namespace etc
