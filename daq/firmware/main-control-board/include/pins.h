// Main control board (Teensy 3.6) pin map -- 2026 reconstruction.
// Source of truth: daq/spec/pinmap.yaml, boards.main_control_board (v1).
// The pytest test_pins_match_pinmap.py checks every PIN_/CFG_ value below
// against that file; edit the YAML first, then this header.
#pragma once
#include <stdint.h>

constexpr uint8_t PIN_CAN0_TX = 29;       // FlexCAN0 ALT pins (2018 schematic)
constexpr uint8_t PIN_CAN0_RX = 30;
constexpr uint8_t PIN_CAN0_RS = 28;       // SN65HVD230 Rs, LOW = high speed
constexpr uint8_t PIN_CAN1_TX = 33;       // FlexCAN1 default pins (2018 schematic)
constexpr uint8_t PIN_CAN1_RX = 34;
constexpr uint8_t PIN_CAN1_RS = 35;
constexpr uint8_t PIN_XTEND_RX = 0;       // Serial1
constexpr uint8_t PIN_XTEND_TX = 1;
constexpr uint8_t PIN_XTEND_SHDN = 24;    // HIGH = radio on
constexpr uint8_t PIN_GPS_RX = 9;         // Serial2 (2026: moved off Serial1 ALT pins)
constexpr uint8_t PIN_GPS_TX = 10;
constexpr uint8_t PIN_GPS_FIX = 25;
constexpr uint8_t PIN_GPS_PPS = 26;
constexpr uint8_t PIN_IMU_SDA = 18;       // Wire
constexpr uint8_t PIN_IMU_SCL = 19;
constexpr uint8_t PIN_IMU_INT = 20;
constexpr uint8_t PIN_IMU_RST = 21;       // active low
constexpr uint8_t PIN_ADC_ALT_CURRENT = 14;  // A0, ACS713-30A via 10k/20k
constexpr uint8_t PIN_ADC_TOT_CURRENT = 15;  // A1
constexpr uint8_t PIN_ADC_VBAT = 16;         // A2, 47k/10k
constexpr uint8_t PIN_ALT_CUT = 2;        // HIGH = open alternator relay
constexpr uint8_t PIN_LED_HEARTBEAT = 13;
constexpr uint8_t PIN_LED_CAN0 = 5;
constexpr uint8_t PIN_LED_CAN1 = 6;
constexpr uint8_t PIN_LED_LOG = 36;

constexpr uint32_t CFG_XTEND_BAUD = 9600;   // XTend factory default
constexpr uint32_t CFG_GPS_BAUD = 9600;     // MTK3339 power-on default (firmware switches to 115200)
constexpr uint8_t CFG_IMU_I2C_ADDR = 0x28;  // BNO055, ADR low
constexpr uint32_t CFG_CAN0_BITRATE = 1000000;
constexpr uint32_t CFG_CAN1_BITRATE = 500000;
constexpr uint8_t CFG_ADC_BITS = 12;
