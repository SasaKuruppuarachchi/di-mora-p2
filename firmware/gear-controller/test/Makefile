# Host-side unit tests of gear_core (state machine, thermal model, inputs, proposed CAN frames).
#   make            build and run
#   make clean
CXX ?= g++
CXXFLAGS ?= -std=c++14 -O1 -g -Wall -Wextra -Werror -Wshadow -Wdouble-promotion -fsanitize=address,undefined
SRC_DIR := ../lib/gear_core/src
SRCS := test_main.cpp $(wildcard $(SRC_DIR)/*.cpp)
BIN := build/test_gear_core

.PHONY: all run clean
all: run

$(BIN): $(SRCS) $(wildcard $(SRC_DIR)/*.h)
	@mkdir -p build
	$(CXX) $(CXXFLAGS) -I$(SRC_DIR) $(SRCS) -o $@ -lm

run: $(BIN)
	./$(BIN)

clean:
	rm -rf build
