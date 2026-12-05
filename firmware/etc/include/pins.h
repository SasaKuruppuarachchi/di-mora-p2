// DI-MORA P2 ETC board rev 2026 -- Teensy 3.2 pin map (2026 RECONSTRUCTION).
// Must match hardware/etc-bspd/rev-2026 (schematic section 3, A1 Teensy 3.2).
#pragma once

// digital
static const int PIN_CAN_STBY = 2;      // MCP2562 STBY, LOW = normal (10k pull-down)
static const int PIN_CAN_TX = 3;        // FlexCAN TX (erratum 1: the 2018 board used UART1 pins)
static const int PIN_CAN_RX = 4;        // FlexCAN RX
static const int PIN_MOTOR_RPWM = 5;    // -> 74AHCT1G08 (AND IBT_EN) -> IBT-2 RPWM (opens the throttle)
static const int PIN_MOTOR_LPWM = 6;    // -> 74AHCT1G08 -> IBT-2 LPWM (closes); 5 and 6 share FTM0
static const int PIN_MOTOR_EN = 7;      // MCU_EN, AND-ed with BSPD_OK -> IBT-2 R_EN/L_EN (10k pull-down)
static const int PIN_SDC_OK = 8;        // K2 relay driver: HIGH = shutdown circuit may close
static const int PIN_BSPD_OK = 9;       // BSPD latch read-back (5 V via 10k; Teensy 3.2 pins are 5 V tolerant)
static const int PIN_CAL_BTN = 10;      // CAL push button to GND
static const int PIN_LED_FAULT = 11;    // amber LED
static const int PIN_LED_HEARTBEAT = 13;

// analog (sensor volts = ADC volts x 1.5, see etc_config.h)
static const int PIN_APPS1 = A0;        // 14
static const int PIN_APPS2 = A1;        // 15
static const int PIN_TPS1 = A2;         // 16
static const int PIN_TPS2 = A3;         // 17
static const int PIN_BSE = A4;          // 18
static const int PIN_SUPPLY_A = A5;     // 19  +5V_SA x 2/3
static const int PIN_SUPPLY_B = A6;     // 20  +5V_SB x 2/3
static const int PIN_IS_R = A7;         // 21  IBT-2 R_IS x 2/3
static const int PIN_IS_L = A8;         // 22  IBT-2 L_IS x 2/3
static const int PIN_VBAT = A9;         // 23  +12V x 22/122
