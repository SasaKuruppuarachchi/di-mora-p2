#include "dash_tx.h"
#include "di_mora_p2_can1.h"

namespace dash {

TxFrame make_dash_inputs(uint16_t input_state, const UiState& ui, uint8_t counter) {
  TxFrame f{DI_MORA_P2_CAN1_DASH_INPUTS_FRAME_ID, DI_MORA_P2_CAN1_DASH_INPUTS_LENGTH, {0}};
  di_mora_p2_can1_dash_inputs_t m;
  di_mora_p2_can1_dash_inputs_init(&m);
  m.buttons = (uint8_t)(input_state & 0xFF);
  m.rotary_switch = ui.wet_map ? 3 : 0;  // map index (etc.md: 3 = wet); no rotary on the 2018 dash
  m.display_page = (uint8_t)ui.page;
  m.log_marker_request = ui.log_marker ? 1 : 0;
  m.counter = counter;
  di_mora_p2_can1_dash_inputs_pack(f.data, &m, sizeof f.data);
  return f;
}

TxFrame make_gear_req(const UiState& ui, float clutch_v, uint8_t counter) {
  TxFrame f{DI_MORA_P2_CAN1_GEAR_REQ_FRAME_ID, DI_MORA_P2_CAN1_GEAR_REQ_LENGTH, {0}};
  di_mora_p2_can1_gear_req_t m;
  di_mora_p2_can1_gear_req_init(&m);
  m.gear_request = ui.gear_request;
  m.launch_arm = ui.launch_arm ? 1 : 0;
  float pct = 0.0f;
  if (clutch_v >= 0.3f) {  // same scaling as the GCU (0.5 V released, 4.5 V full)
    pct = (clutch_v - 0.5f) / 4.0f * 100.0f;
    pct = pct < 0.0f ? 0.0f : pct > 100.0f ? 100.0f : pct;
  }
  m.clutch_paddle = (uint8_t)(pct * 2.0f + 0.5f);
  m.counter = counter;
  di_mora_p2_can1_gear_req_pack(f.data, &m, sizeof f.data);
  return f;
}

}  // namespace dash
