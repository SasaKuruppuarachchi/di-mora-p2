#include "sd_logger.h"

bool SdLogger::begin(const char* firmware) {
  if (!SD.begin(BUILTIN_SDCARD)) {
    state_ = SD_ERROR;
    return false;
  }
  char name[16];
  for (index_ = 1; index_ < 65000; ++index_) {
    snprintf(name, sizeof(name), "LOG%05u.DPL", index_);
    if (!SD.exists(name)) break;
  }
  file_ = SD.open(name, FILE_WRITE);
  if (!file_) {
    state_ = SD_ERROR;
    return false;
  }
  dimora::LogHeader h;
  dimora::make_log_header(&h, index_, millis(), firmware);
  file_.write((const uint8_t*)&h, sizeof(h));
  file_.flush();
  state_ = LOGGING;
  lastFlushMs_ = millis();
  return true;
}

bool SdLogger::log(uint64_t t_us, uint8_t bus, uint16_t id, const uint8_t* data, uint8_t dlc) {
  if (state_ != LOGGING) return false;
  const uint32_t next = (head_ + 1) % RING_RECORDS;
  if (next == tail_) {
    ++dropped_;
    return false;
  }
  dimora::make_log_record(&ring_[head_], t_us, bus, id, data, dlc);
  head_ = next;
  return true;
}

void SdLogger::service() {
  if (state_ != LOGGING) return;
  const uint32_t used = (head_ + RING_RECORDS - tail_) % RING_RECORDS;
  // RING_RECORDS is a multiple of SECTOR_RECORDS and tail_ only advances by whole
  // sectors, so a full sector never wraps around the end of the ring.
  if (used >= SECTOR_RECORDS) {
    const size_t n = file_.write((const uint8_t*)&ring_[tail_], 512);
    if (n != 512) {
      state_ = CARD_FULL;  // most likely out of space
      file_.close();
      return;
    }
    tail_ = (tail_ + SECTOR_RECORDS) % RING_RECORDS;
  }
  // Flush the directory entry once a second so a power cut loses at most ~1 s.
  if (millis() - lastFlushMs_ >= 1000) {
    lastFlushMs_ = millis();
    file_.flush();
  }
}
