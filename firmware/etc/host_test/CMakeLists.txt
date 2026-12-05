# Host unit tests for the ETC firmware core (2026 reconstruction).
#   cmake -S firmware/etc/host_test -B /tmp/etc-test && cmake --build /tmp/etc-test && ctest --test-dir /tmp/etc-test -V
cmake_minimum_required(VERSION 3.10)
project(etc_host_test CXX)
set(CMAKE_CXX_STANDARD 11)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CORE ${CMAKE_CURRENT_SOURCE_DIR}/../lib/etc_core/src)
add_executable(test_etc test_etc.cpp ${CORE}/etc_core.cpp ${CORE}/etc_can.cpp)
target_include_directories(test_etc PRIVATE ${CORE})
target_compile_options(test_etc PRIVATE -Wall -Wextra -Werror -O1 -fsanitize=address,undefined)
target_link_options(test_etc PRIVATE -fsanitize=address,undefined)
enable_testing()
add_test(NAME etc_core COMMAND test_etc)
