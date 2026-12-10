# Host-side unit tests of clutch_core (supervisor, position loop on a motor/screw/spring plant, inputs, CAN frames via the generated
# dimora_can code).
#   make            build and run
#   make clean
CXX ?= g++
CC ?= gcc
SAN := -fsanitize=address,undefined
CXXFLAGS ?= -std=c++14 -O1 -g -Wall -Wextra -Werror -Wshadow -Wdouble-promotion
CFLAGS ?= -std=c99 -O1 -g -Wall
SRC_DIR := ../lib/clutch_core/src
CAN_DIR := ../../../daq/firmware/lib/dimora_can/src
SRCS := test_main.cpp $(wildcard $(SRC_DIR)/*.cpp)
BIN := build/test_clutch_core

.PHONY: all run clean
all: run

build/can1.o: $(CAN_DIR)/di_mora_p2_can1.c $(CAN_DIR)/di_mora_p2_can1.h
	@mkdir -p build
	$(CC) $(CFLAGS) $(SAN) -I$(CAN_DIR) -c $< -o $@

$(BIN): $(SRCS) $(wildcard $(SRC_DIR)/*.h) build/can1.o
	$(CXX) $(CXXFLAGS) $(SAN) -I$(SRC_DIR) -I$(CAN_DIR) $(SRCS) build/can1.o -o $@ -lm

run: $(BIN)
	./$(BIN)

clean:
	rm -rf build
