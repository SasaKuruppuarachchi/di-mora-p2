// Brake-disc IR thermometer driver (2026 reconstruction). Register maps from the
// TI TMP007 and Melexis MLX90614 datasheets.
#include "ir_brake.h"

namespace {
// TMP007
const uint8_t TMP007_VOBJ_DIE = 0x01;   // die temperature
const uint8_t TMP007_CONFIG = 0x02;
const uint8_t TMP007_TOBJ = 0x03;       // object temperature
const uint8_t TMP007_DEVID = 0x1F;      // reads 0x0078
const uint16_t TMP007_CFG_MODEON = 0x1000;  // continuous conversion, 1 sample (0.26 s)
// MLX90614 RAM
const uint8_t MLX_TA = 0x06;
const uint8_t MLX_TOBJ1 = 0x07;
}  // namespace

BrakeIr::Type BrakeIr::begin(TwoWire& wire, uint8_t tmp007_addr, uint8_t mlx_addr) {
  wire_ = &wire;
  type_ = NONE;
  // TMP007: check the device ID register.
  addr_ = tmp007_addr;
  wire_->beginTransmission(addr_);
  wire_->write(TMP007_DEVID);
  if (wire_->endTransmission(false) == 0 && wire_->requestFrom(addr_, (uint8_t)2) == 2) {
    uint16_t id = ((uint16_t)wire_->read() << 8) | wire_->read();
    if (id == 0x0078) {
      write16(TMP007_CONFIG, TMP007_CFG_MODEON);
      type_ = TMP007;
      return type_;
    }
  }
  // MLX90614: any successful ambient read.
  addr_ = mlx_addr;
  float ta;
  if (readMlx(MLX_TA, &ta) && ta > -40.0f && ta < 125.0f) type_ = MLX90614;
  return type_;
}

bool BrakeIr::read(float* object_c, float* die_c) {
  switch (type_) {
    case TMP007:
      return readTmp007(TMP007_TOBJ, object_c) && readTmp007(TMP007_VOBJ_DIE, die_c);
    case MLX90614:
      return readMlx(MLX_TOBJ1, object_c) && readMlx(MLX_TA, die_c);
    default:
      return false;
  }
}

bool BrakeIr::write16(uint8_t reg, uint16_t v) {
  wire_->beginTransmission(addr_);
  wire_->write(reg);
  wire_->write((uint8_t)(v >> 8));
  wire_->write((uint8_t)v);
  return wire_->endTransmission() == 0;
}

bool BrakeIr::readTmp007(uint8_t reg, float* out) {
  wire_->beginTransmission(addr_);
  wire_->write(reg);
  if (wire_->endTransmission(false) != 0) return false;
  if (wire_->requestFrom(addr_, (uint8_t)2) != 2) return false;
  int16_t raw = (int16_t)(((uint16_t)wire_->read() << 8) | wire_->read());
  if (reg == TMP007_TOBJ && (raw & 0x0001)) return false;  // data-invalid flag
  *out = (float)(raw >> 2) * 0.03125f;
  return true;
}

bool BrakeIr::readMlx(uint8_t reg, float* out) {
  wire_->beginTransmission(addr_);
  wire_->write(reg);
  if (wire_->endTransmission(false) != 0) return false;
  if (wire_->requestFrom(addr_, (uint8_t)3) != 3) return false;
  uint16_t raw = wire_->read();
  raw |= (uint16_t)wire_->read() << 8;
  (void)wire_->read();  // PEC, not checked
  if (raw & 0x8000) return false;  // error flag
  *out = (float)raw * 0.02f - 273.15f;
  return true;
}
