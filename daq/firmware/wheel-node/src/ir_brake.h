// Brake-disc IR thermometer driver: TI TMP007 (2018 design) or Melexis MLX90614
// (2026 drop-in substitute; the TMP007 is obsolete). Auto-detected at start-up.
#pragma once
#include <Arduino.h>
#include <Wire.h>

class BrakeIr {
 public:
  enum Type { NONE, TMP007, MLX90614 };

  // Probes the TMP007 address first, then the MLX90614 address.
  Type begin(TwoWire& wire, uint8_t tmp007_addr, uint8_t mlx_addr);

  // Reads object (disc) and die/ambient temperature in deg C. False on I2C error.
  bool read(float* object_c, float* die_c);

  Type type() const { return type_; }

 private:
  bool readTmp007(uint8_t reg, float* out);
  bool readMlx(uint8_t reg, float* out);
  bool write16(uint8_t reg, uint16_t v);
  TwoWire* wire_ = nullptr;
  uint8_t addr_ = 0;
  Type type_ = NONE;
};
