# CAN1 conformance: round-trip of the ETC / gear-controller / clutch-controller app-struct <-> generated-codec mapping (cantools
# code generated from the DBC, daq/firmware/lib/dimora_can).
#   make          build and run
CXX ?= g++
CC ?= gcc
SAN := -fsanitize=address,undefined
CXXFLAGS ?= -std=c++14 -O1 -g -Wall -Wextra -Werror
CFLAGS ?= -std=c99 -O1 -g -Wall
CAN_DIR := ../../daq/firmware/lib/dimora_can/src
GEAR_DIR := ../gear-controller/lib/gear_core/src
CLUTCH_DIR := ../clutch-controller/lib/clutch_core/src
ETC_DIR := ../etc/lib/etc_core/src
BIN := build/test_conformance

.PHONY: all run clean
all: run

build/can1.o: $(CAN_DIR)/di_mora_p2_can1.c $(CAN_DIR)/di_mora_p2_can1.h
	@mkdir -p build
	$(CC) $(CFLAGS) $(SAN) -I$(CAN_DIR) -c $< -o $@

$(BIN): test_conformance.cpp build/can1.o $(ETC_DIR)/etc_can.cpp $(ETC_DIR)/etc_can.h $(ETC_DIR)/etc_core.cpp \
  $(GEAR_DIR)/can_proposed.h $(CLUTCH_DIR)/ccu_can.h
	$(CXX) $(CXXFLAGS) $(SAN) -I$(CAN_DIR) -I$(GEAR_DIR) -I$(CLUTCH_DIR) -I$(ETC_DIR) test_conformance.cpp \
	  $(ETC_DIR)/etc_can.cpp $(ETC_DIR)/etc_core.cpp build/can1.o -o $@ -lm

run: $(BIN)
	./$(BIN)

clean:
	rm -rf build
