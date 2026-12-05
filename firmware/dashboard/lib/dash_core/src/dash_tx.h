// CAN1 transmit side: DASH_INPUTS 0x410 (20 Hz) and GEAR_REQ 0x0A0 (50 Hz), packed with the generated code.
#pragma once
#include <stdint.h>
#include "dash_ui.h"

namespace dash {

struct TxFrame { uint32_t id; uint8_t len; uint8_t data[8]; };

// buttons: debounced input state (bits 0..7 = DASH_INPUTS.Buttons, bit7 = SDC closed)
TxFrame make_dash_inputs(uint16_t input_state, const UiState& ui, uint8_t counter);
// clutch_v: clutch paddle sensor voltage (0.5-4.5 V); < 0.3 V = not fitted -> 0
TxFrame make_gear_req(const UiState& ui, float clutch_v, uint8_t counter);

}  // namespace dash
