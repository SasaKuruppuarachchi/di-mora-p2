// Wheel sensor board (Teensy 3.2) pin map -- 2026 reconstruction.
// Source of truth: daq/spec/pinmap.yaml, boards.wheel_sensor_board (v1).
// The pytest test_pins_match_pinmap.py checks every PIN_/CFG_ value below
// against that file; edit the YAML first, then this header.
#pragma once
#include <stdint.h>

constexpr uint8_t PIN_CAN_TX = 3;         // FlexCAN0 (2026: 2018 board used UART pins 0/1)
constexpr uint8_t PIN_CAN_RX = 4;
constexpr uint8_t PIN_CAN_STBY = 5;       // MCP2562 STBY, LOW = normal
constexpr uint8_t PIN_WHEEL_SPEED = 2;    // 2018 WS_OUT, Cherry GS101201, FALLING edges
constexpr uint8_t PIN_DAMPER_POS = 14;    // A0, ratiometric pot on 3V3A
constexpr uint8_t PIN_I2C_SDA = 18;       // Wire: Grid-EYE (AMG8834, 2018: AMG8833) + TMP007/MLX90614
constexpr uint8_t PIN_I2C_SCL = 19;
constexpr uint8_t PIN_AMG8833_INT = 22;
constexpr uint8_t PIN_AUX_A1 = 15;
constexpr uint8_t PIN_AUX_A2 = 16;
constexpr uint8_t PIN_AUX_A6 = 20;
constexpr uint8_t PIN_AUX_A7 = 21;
constexpr uint8_t PIN_BOARD_ID0 = 11;     // INPUT_PULLUP, jumper to GND
constexpr uint8_t PIN_BOARD_ID1 = 12;     // ID = (!ID1 << 1) | !ID0 ; 0 FL 1 FR 2 RL 3 RR
constexpr uint8_t PIN_LED_HEARTBEAT = 13;
constexpr uint8_t PIN_LED_STATUS = 6;

constexpr uint8_t CFG_AMG8833_ADDR = 0x69;
constexpr uint8_t CFG_BRAKE_IR_ADDR = 0x40;     // TMP007
constexpr uint8_t CFG_BRAKE_IR_ALT_ADDR = 0x5A; // MLX90614 substitute (pinmap note)
constexpr uint32_t CFG_CAN1_BITRATE = 500000;   // pinmap can_buses.CAN1.bitrate_bps
constexpr uint8_t CFG_ADC_BITS = 12;
