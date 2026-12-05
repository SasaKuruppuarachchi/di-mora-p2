// DI-MORA P2 dashboard -- Teensy 3.5 pin map (2026 reconstruction).
// Source of truth: hardware/dashboard/generator/dashboard.py (Teensy pad -> net table). Keep in sync.
#pragma once
#include <stdint.h>

// CAN1 (FlexCAN0 on the MK64, MCP2562 transceiver)
constexpr uint8_t PIN_CAN_TX = 3, PIN_CAN_RX = 4;
constexpr uint8_t PIN_CAN_STBY = 7;        // HIGH = transceiver standby (10k pull-down = normal)

// outputs (all active HIGH through 2N7002 / ULN2803)
constexpr uint8_t PIN_LED_CAN = 5;         // green CAN activity LED (direct, 330R)
constexpr uint8_t PIN_WARN = 6;            // red 1206 warning LED (2N7002)
constexpr uint8_t PIN_NEO = 8;             // WS2812B chain via 74AHCT1G125 + 330R
constexpr uint8_t PIN_GEAR_PWM = 23;       // gear digit common anode (2N7002 -> Si2319), PWM = brightness
constexpr uint8_t PIN_WLED = 22;           // steering-wheel LED (J2.9, 2N7002 low-side)
// gear digit segments a, b, c, d, e, f, g, dp (ULN2803A inputs, HIGH = segment on)
constexpr uint8_t PIN_SEG[8] = {24, 25, 26, 27, 28, 29, 30, 31};

// inputs, switches to GND with pull-ups to +5V (Teensy 3.5 digital pins are 5 V tolerant): LOW = pressed
constexpr uint8_t PIN_PBTN1 = 9;           // panel push 1: page back
constexpr uint8_t PIN_PBTN2 = 10;          // panel push 2: page forward
constexpr uint8_t PIN_PBTN3 = 11;          // panel push 3: acknowledge / hold = brightness mode
constexpr uint8_t PIN_GREEN = 12;          // green button: launch arm
constexpr uint8_t PIN_MAP = 32;            // wet-map toggle switch
constexpr uint8_t PIN_WBTN_L = 16, PIN_WBTN_R = 17;  // steering-wheel buttons (J2.7 / J2.8)
// high-impedance taps of the GCU paddle lines (pulled up 2.2k to +5V_SENS at the GCU): LOW = pulled
constexpr uint8_t PIN_PAD_UP = 14, PIN_PAD_DN = 15, PIN_NBTN = 34;

// status inputs
constexpr uint8_t PIN_SDC = 2;             // shutdown circuit sense, HIGH = SDC energised (27k/10k divider)
constexpr uint8_t PIN_PG = 35;             // buck power-good, HIGH = 5 V rail OK

// analog
constexpr uint8_t PIN_VBAT = A6;           // 100k/10k: V = Vpin * 11
constexpr uint8_t PIN_CLUTCH = A7;         // 100k/200k: V = Vpin * 1.5 (clutch pot 0.5-4.5 V)
constexpr uint8_t PIN_ALS = A20;           // TEPT4400 into 10k (pin 39)
constexpr float K_VBAT = 11.0f, K_CLUTCH = 1.5f;

// I2C: Wire = 7-segment backpack (HT16K33, 0x70, pulled up to 5 V); Wire1 = SSD1309 OLED (3.3 V)
constexpr uint8_t ADDR_7SEG = 0x70, ADDR_OLED = 0x3C;
constexpr uint8_t PIN_OLED_RST = 36;       // Wire1 = SCL1 37 / SDA1 38

constexpr uint8_t NUM_NEOPIXELS = 32;      // 8 on the board + 24 on J6 (CAD: 4 x 8 sticks; set 8 if none)
