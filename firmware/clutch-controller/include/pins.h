// Clutch control unit (Teensy 3.2) pin map -- 2026 addition, not built.
// Must match hardware/clutch-control-unit/README.md (MCU pin table) and connectors.yaml.
#pragma once
#include <stdint.h>

constexpr uint8_t PIN_CAN_TX = 3;       // FlexCAN0 -> MCP2562 TXD (as every Teensy 3.2 node)
constexpr uint8_t PIN_CAN_RX = 4;
constexpr uint8_t PIN_PWM_A = 5;        // FTM0, half-bridge driver A IN (HIGH = high side on, LOW = low side on)
constexpr uint8_t PIN_PWM_B = 6;        // FTM0, half-bridge driver B IN
constexpr uint8_t PIN_DRV_FAULT = 7;    // LOW = fault: HW cycle-by-cycle limit latched (30 A) or gate-supply UVLO
constexpr uint8_t PIN_DRV_EN = 11;      // both drivers' enable, HIGH = enabled; 10k pull-down (off at reset)
constexpr uint8_t PIN_CAN_STBY = 12;    // MCP2562 STBY, LOW = normal
constexpr uint8_t PIN_LED_HEARTBEAT = 13;
constexpr uint8_t PIN_I_MOTOR = 14;     // A0  ACS724-30AB Hall sensor in series with the motor, x 0.625 (12k/20k)
constexpr uint8_t PIN_POS = 15;         // A1  J3.2 CLUTCH_POS x 0.625 (12k/20k)
constexpr uint8_t PIN_CLUTCH_PAD = 16;  // A2  J3.4 CLUTCH_PAD x 0.625
constexpr uint8_t PIN_SENS5 = 17;       // A3  J3.5 +5V_SENS x 0.625
constexpr uint8_t PIN_VBRIDGE = 18;     // A4  J2.1 +12V_PWR (bridge supply after F17), x 10/57
constexpr uint8_t PIN_V12 = 19;         // A5  J1.4 +12V_IN (logic), x 10/57
constexpr uint8_t PIN_NTC = 20;         // A6  10k NTC (B 3435) on the bridge heatsink, 10k pull-up to 3.3 V
constexpr uint8_t PIN_LED_FAULT = 23;

constexpr float ADC_VREF = 3.3f;
constexpr float ADC_FS = 4095.0f;       // 12-bit
constexpr float K_SENS = 1.0f / 0.625f; // 5 V signals
constexpr float K_VBRIDGE = 57.0f / 10.0f;  // 0..18.8 V at the pin's full scale
constexpr float K_V12 = 57.0f / 10.0f;
// ACS724-30AB on the board's 5 V: 2.5 V + 66 mV/A (ratiometric), +-30 A -> 0.52..4.48 V; after the 0.625 divider
// 1.5625 V + 41.25 mV/A at the pin (0.33..2.80 V). The zero is re-measured at power-up with the bridge off.
constexpr float I_ZERO_V = 2.5f * 0.625f;
constexpr float I_V_PER_A = 0.066f * 0.625f;
constexpr float I_ZERO_TOL_V = 0.15f;   // auto-zero accepted within +-3.6 A of the nominal zero
constexpr float NTC_R25 = 10000.0f, NTC_B = 3435.0f, NTC_RPU = 10000.0f;
constexpr uint32_t PWM_HZ = 20000;      // above hearing; 40 V FETs on 12 V, switching loss well under 1 %
constexpr uint32_t CAN1_BITRATE = 500000;
