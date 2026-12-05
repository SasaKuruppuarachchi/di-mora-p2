// DI-MORA P2 dashboard firmware -- 2026 reconstruction (the 2018 firmware is lost).
//
// Teensy 3.5 on CAN1 (500 kbit/s) only. The main control board bridges the Haltech data in DASH_DISPLAY 0x400
// and DASH_DISPLAY2 0x401; the GCU sends GEAR_STATUS 0x0A1; the ETC sends ETC_STATUS 0x0B0 (proposed).
//   rx: 0x400, 0x401, 0x0A1, 0x0B0
//   tx: DASH_INPUTS 0x410 at 20 Hz, GEAR_REQ 0x0A0 at 50 Hz (MONITOR mode: GearRequest always 0)
// Outputs: 32 WS2812B shift lights, 1.5 in gear digit, 4-digit 7-segment (rpm / warning text),
// 2.42 in SSD1309 OLED (pages), red warning LED, green CAN LED, steering-wheel LED.
// All logic lives in lib/dash_core (host-tested, test/); this file only does I/O.
#include <Arduino.h>
#include <Wire.h>
#include <FlexCAN_T4.h>
#include <Adafruit_NeoPixel.h>
#include <Adafruit_LEDBackpack.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

#include "pins.h"
#include "dash_config.h"
#include "dash_model.h"
#include "dash_tx.h"
#include "dash_ui.h"
#include "shift_lights.h"
#include "warnings.h"

using namespace dash;

static FlexCAN_T4<CAN0, RX_SIZE_256, TX_SIZE_16> can;  // pins 3/4
static Adafruit_NeoPixel strip(NUM_NEOPIXELS, PIN_NEO, NEO_GRB + NEO_KHZ800);
static Adafruit_7segment seg7;
static Adafruit_SSD1306 oled(128, 64, &Wire1, PIN_OLED_RST);
static bool oledOk = false, segOk = false;

static Config cfg = default_config();
static DashState st;
static WarningManager warnings(cfg.warn);
static Inputs inputs(cfg.debounce_ms, cfg.long_press_ms);
static Brightness bright(cfg.bright);
static UiState ui;
static Warn shownWarn = Warn::None;
static uint8_t level = 255;
static float vbatLocal = 0, clutchV = 0, alsV = 0;
static uint8_t txInputsCounter = 0, txGearCounter = 0;
static uint32_t canLedUntil = 0;

static void onCan(const CAN_message_t& m) {
  const uint32_t now = millis();
  if (dash_rx(st, m.id, m.buf, m.len, now)) canLedUntil = now + 20;
}

static void send(const TxFrame& f) {
  CAN_message_t m;
  m.id = f.id;
  m.len = f.len;
  memcpy(m.buf, f.data, f.len);
  can.write(m);
}

static float adcVolts(uint8_t pin) { return analogRead(pin) * (3.3f / 4095.0f); }

static uint16_t readRaw() {
  uint16_t r = 0;
  auto lo = [](uint8_t pin) { return digitalReadFast(pin) == LOW; };
  if (lo(PIN_WBTN_L)) r |= 1u << IN_WBTN_L;
  if (lo(PIN_WBTN_R)) r |= 1u << IN_WBTN_R;
  if (lo(PIN_PBTN1)) r |= 1u << IN_PBTN1;
  if (lo(PIN_PBTN2)) r |= 1u << IN_PBTN2;
  if (lo(PIN_PBTN3)) r |= 1u << IN_PBTN3;
  if (lo(PIN_GREEN)) r |= 1u << IN_GREEN;
  if (lo(PIN_MAP)) r |= 1u << IN_MAP;
  if (digitalReadFast(PIN_SDC) == HIGH) r |= 1u << IN_SDC;
  if (lo(PIN_PAD_UP)) r |= 1u << IN_PAD_UP;
  if (lo(PIN_PAD_DN)) r |= 1u << IN_PAD_DN;
  if (lo(PIN_NBTN)) r |= 1u << IN_NBTN;
  return r;
}

// ----------------------------------------------------------------------------------------------- outputs
static void drawShiftLights(uint32_t now) {
  const bool rpmOk = fresh(st.disp_ms, st.disp_seen, now, cfg.warn.stale_ms);
  const ShiftOut s = shift_lights(cfg.shift, st.rpm, display_gear(st, now, cfg.warn.stale_ms), rpmOk,
                                  st.mcb_shift_lights == 15, now);
  const uint8_t n = cfg.shift.num_leds < NUM_NEOPIXELS ? cfg.shift.num_leds : NUM_NEOPIXELS;
  // the bar fills from both ends towards the middle of the row
  for (uint8_t i = 0; i < n; i++) {
    const uint8_t k = i < n / 2 ? i : (uint8_t)(n - 1 - i);
    const uint8_t idx = (uint8_t)(k * 2);  // position along the bar of this LED (0 = first lit)
    strip.setPixelColor(i, colour_rgb(led_colour(s, idx, n)));
  }
  strip.setBrightness(level < 8 ? 8 : level);
  strip.show();
}

static void drawGear(uint32_t now) {
  const uint8_t pat = gear_segments(display_gear(st, now, cfg.warn.stale_ms));
  for (uint8_t b = 0; b < 8; b++) digitalWriteFast(PIN_SEG[b], (pat >> b) & 1u);
  analogWrite(PIN_GEAR_PWM, level < 10 ? 10 : level);
}

static void draw7seg(uint32_t now) {
  if (!segOk) return;
  seg7.setBrightness((uint8_t)(level >> 4));
  if (shownWarn != Warn::None && ((now / 400) & 1u)) {
    const char* t = warn_text4(shownWarn);
    const uint8_t pos[4] = {0, 1, 3, 4};
    for (uint8_t i = 0; i < 4; i++) seg7.writeDigitAscii(pos[i], t[i]);
    seg7.drawColon(false);
  } else if (fresh(st.disp_ms, st.disp_seen, now, cfg.warn.stale_ms)) {
    seg7.print((int)st.rpm);
  } else {
    seg7.print(10000);  // shows "----"
  }
  seg7.writeDisplay();
}

static void drawOled(uint32_t now) {
  if (!oledOk) return;
  oled.ssd1306_command(SSD1306_SETCONTRAST);
  oled.ssd1306_command(level);
  oled.clearDisplay();
  oled.setTextColor(SSD1306_WHITE);
  oled.setTextSize(1);
  if (shownWarn != Warn::None) {
    if ((now / 300) & 1u) oled.fillRect(0, 0, 128, 64, SSD1306_WHITE), oled.setTextColor(SSD1306_BLACK);
    oled.setCursor(0, 4);
    oled.print(warn_critical(shownWarn) ? "!! STOP / CHECK !!" : "WARNING");
    oled.setTextSize(2);
    oled.setCursor(0, 24);
    oled.print(warn_text(shownWarn));
    oled.setTextSize(1);
    oled.setCursor(0, 56);
    oled.print("PB3 / wheel L = ack");
    oled.display();
    return;
  }
  oled.setCursor(0, 0);
  oled.print(page_name(ui.page));
  oled.setCursor(80, 0);
  oled.print(bright_mode_name(bright.mode()));
  oled.drawFastHLine(0, 9, 128, SSD1306_WHITE);
  oled.setCursor(0, 14);
  switch (ui.page) {
    case Page::Race:
      oled.setTextSize(2);
      oled.printf("%3d km/h\n", (int)(st.speed_kmh + 0.5f));
      oled.setTextSize(1);
      oled.printf("\nH2O %3d C  OIL %.1f b\nTPS %3d %%  LAM %.2f\n", st.coolant_c, st.oil_bar, (int)st.tps_pct,
                  st.lambda);
      break;
    case Page::Temps:
      oled.printf("Coolant %4d C\nOil     %4d C\nAir     %4d C\nTyre max%4d C\n", st.coolant_c, st.oil_c,
                  st.air_c, st.tyre_c);
      break;
    case Page::Electrical:
      oled.printf("Battery (ECU) %5.1f V\nDash input    %5.1f V\n5V rail %s\nSDC %s\n", st.batt_v, vbatLocal,
                  digitalReadFast(PIN_PG) ? "OK" : "LOW", (inputs.state() >> IN_SDC) & 1u ? "closed" : "OPEN");
      break;
    case Page::Inputs:
      oled.printf("Buttons 0x%02X\nPaddles %c%c%c\nClutch %4.2f V\nLaunch %s  Map %s\n",
                  inputs.state() & 0xFF, (inputs.state() >> IN_PAD_UP) & 1u ? 'U' : '-',
                  (inputs.state() >> IN_PAD_DN) & 1u ? 'D' : '-', (inputs.state() >> IN_NBTN) & 1u ? 'N' : '-',
                  clutchV, ui.launch_arm ? "ARM" : "off", ui.wet_map ? "WET" : "dry");
      break;
    default:
      oled.printf("CAN rx %lu\nWarn mask 0x%03lX\nGCU flt 0x%02X ETC 0x%04X\nALS %.2f V lvl %u\n",
                  (unsigned long)st.rx_count, (unsigned long)warnings.active_mask(), st.gs_faults, st.etc_faults,
                  alsV, level);
      break;
  }
  oled.display();
}

// ----------------------------------------------------------------------------------------------- setup/loop
void setup() {
  Serial.begin(115200);
  pinMode(PIN_CAN_STBY, OUTPUT);
  digitalWriteFast(PIN_CAN_STBY, LOW);  // transceiver on
  for (uint8_t p : {PIN_LED_CAN, PIN_WARN, PIN_GEAR_PWM, PIN_WLED}) { pinMode(p, OUTPUT); digitalWriteFast(p, LOW); }
  for (uint8_t b = 0; b < 8; b++) { pinMode(PIN_SEG[b], OUTPUT); digitalWriteFast(PIN_SEG[b], LOW); }
  // external pull-ups to +5V on the board; the internal ones are left off (they pull to 3.3 V)
  for (uint8_t p : {PIN_PBTN1, PIN_PBTN2, PIN_PBTN3, PIN_GREEN, PIN_MAP, PIN_WBTN_L, PIN_WBTN_R, PIN_PAD_UP,
                    PIN_PAD_DN, PIN_NBTN, PIN_SDC, PIN_PG})
    pinMode(p, INPUT);
  analogReadResolution(12);
  analogWriteResolution(8);
  analogWriteFrequency(PIN_GEAR_PWM, 1000);

  strip.begin();
  strip.clear();
  strip.show();
  Wire.begin();
  Wire.setClock(400000);
  segOk = seg7.begin(ADDR_7SEG);
  Wire1.begin();
  Wire1.setClock(400000);
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, ADDR_OLED);
  if (oledOk) {
    oled.clearDisplay();
    oled.setTextColor(SSD1306_WHITE);
    oled.setCursor(0, 20);
    oled.print("DI-MORA P2  dash R1-2026");
    oled.display();
  }

  can.begin();
  can.setBaudRate(500000);
  can.setMaxMB(16);
  can.enableFIFO();
  can.enableFIFOInterrupt();
  can.onReceive(onCan);

  // power-on lamp test: all segments and LEDs for 300 ms
  for (uint8_t b = 0; b < 8; b++) digitalWriteFast(PIN_SEG[b], HIGH);
  analogWrite(PIN_GEAR_PWM, 128);
  digitalWriteFast(PIN_WARN, HIGH);
  for (uint8_t i = 0; i < NUM_NEOPIXELS; i++) strip.setPixelColor(i, 0x202020);
  strip.show();
  delay(300);
  digitalWriteFast(PIN_WARN, LOW);
}

void loop() {
  static uint32_t lastTick = 0, lastLed = 0, lastSeg = 0, lastOled = 0, lastGearReq = 0, lastInputs = 0;
  can.events();
  const uint32_t now = millis();
  if (now == lastTick) return;
  const uint32_t dt = now - lastTick;
  lastTick = now;

  // 1 kHz: inputs and UI
  const InputEvents ev = inputs.update(now, readRaw());
  ui_apply(ui, bright, ev, cfg.gear_req_mode, now);
  if (ui.ack_request) warnings.acknowledge(now);

  // analog (cheap enough at 1 kHz; the RC filters are on the board)
  vbatLocal = adcVolts(PIN_VBAT) * K_VBAT;
  clutchV = adcVolts(PIN_CLUTCH) * K_CLUTCH;
  alsV = adcVolts(PIN_ALS);
  level = bright.update(alsV, dt);

  const LocalInputs li{(bool)((inputs.state() >> IN_SDC) & 1u),
                       fresh(st.disp_ms, st.disp_seen, now, cfg.warn.stale_ms) && st.rpm > 500};
  shownWarn = warnings.update(st, li, now);

  // CAN tx
  if (now - lastGearReq >= 20) { lastGearReq = now; send(make_gear_req(ui, clutchV, txGearCounter++)); }
  if (now - lastInputs >= 50 || ui.log_marker) {
    lastInputs = now;
    send(make_dash_inputs(inputs.state(), ui, txInputsCounter++));
    ui.log_marker = false;
  }

  // indicators
  digitalWriteFast(PIN_LED_CAN, (int32_t)(canLedUntil - now) > 0);
  const bool warnLed = warnings.any_critical() || (shownWarn != Warn::None && ((now / 500) & 1u));
  digitalWriteFast(PIN_WARN, warnLed);
  digitalWriteFast(PIN_WLED, warnings.any_critical() || ui.launch_arm);  // wheel LED: critical or launch armed

  if (now - lastLed >= 20) { lastLed = now; drawShiftLights(now); drawGear(now); }
  if (now - lastSeg >= 50) { lastSeg = now; draw7seg(now); }
  if (now - lastOled >= 100) { lastOled = now; drawOled(now); }
}
