// Gear-shift controller (Teensy 3.2) pin map -- 2026 reconstruction.
// Must match hardware/gear-shift-controller (schematic A1 nets) and connectors.yaml.
#pragma once
#include <stdint.h>

constexpr uint8_t PIN_PAD_UP = 0;      // J2.1 via 2.2k pull-up / 10k / 20k+100n, LOW = pressed
constexpr uint8_t PIN_PAD_DN = 1;      // J2.2
constexpr uint8_t PIN_NBTN = 2;        // J2.3 neutral button
constexpr uint8_t PIN_CAN_TX = 3;      // FlexCAN0 -> MCP2562 TXD
constexpr uint8_t PIN_CAN_RX = 4;
constexpr uint8_t PIN_GATE_UP = 5;     // UCC27524 INA (FTM0), Q1, J6.2
constexpr uint8_t PIN_GATE_DN = 6;     // UCC27524 INB (FTM0), Q2, J6.4
constexpr uint8_t PIN_NSW = 7;         // J3.4 neutral switch, LOW = neutral
constexpr uint8_t PIN_IGN_CUT = 8;     // TLP291 LED via 330R, HIGH = cut (J4)
constexpr uint8_t PIN_GATE_CLU = 9;    // 2nd UCC27524 INA (FTM0, PWM), Q3, J7.2 (DNP option)
constexpr uint8_t PIN_GATE_AUX = 10;   // 2nd UCC27524 INB (FTM0), Q4, J7.4 (DNP option)
constexpr uint8_t PIN_DRV_EN = 11;     // UCC27524 ENA/ENB, HIGH = armed (via R45 0R), 4k7 pull-down to PGND
constexpr uint8_t PIN_CAN_STBY = 12;   // MCP2562 STBY, LOW = normal
constexpr uint8_t PIN_LED_HEARTBEAT = 13;
constexpr uint8_t PIN_I_UP = 14;       // A0  ACS724 VIOUT x 2/3
constexpr uint8_t PIN_I_DN = 15;       // A1
constexpr uint8_t PIN_I_CLU = 16;      // A2
constexpr uint8_t PIN_I_AUX = 17;      // A3
constexpr uint8_t PIN_GEAR_POS = 18;   // A4  sensor x 0.625 (12k/20k)
constexpr uint8_t PIN_CLUTCH_PAD = 19; // A5  x 0.625
constexpr uint8_t PIN_V48 = 20;        // A6  x 4.7/104.7
constexpr uint8_t PIN_V12 = 21;        // A7  x 10/57
constexpr uint8_t PIN_SENS5 = 22;      // A8  +5V_SENS x 0.625
constexpr uint8_t PIN_LED_FAULT = 23;

constexpr float ADC_VREF = 3.3f;
constexpr float ADC_FS = 4095.0f;      // 12-bit
constexpr float K_ACS = 1.5f;          // 10k/20k divider: V_out = V_adc * 1.5
constexpr float ACS_ZERO_V = 0.5f;     // ACS724LLCTR-20AU at 5 V: 0.5 V + 200 mV/A
constexpr float ACS_V_PER_A = 0.2f;
constexpr float K_SENS = 1.0f / 0.625f;
constexpr float K_V48 = 104.7f / 4.7f;
constexpr float K_V12 = 57.0f / 10.0f;
constexpr uint32_t CAN1_BITRATE = 500000;
