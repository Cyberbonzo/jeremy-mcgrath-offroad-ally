# JMO - ReXGlue Recompiled Project
#
# The SDK package provides rexglue_project and the rexglue_setup_* functions.

cmake_minimum_required(VERSION 3.25)
project(JMO LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

if (REXSDK_DIR)
  add_subdirectory("${REXSDK_DIR}" rexglue-sdk)
else ()
  find_package(rexglue 0.15.0 REQUIRED CONFIG)
endif ()
rexglue_project(JMO OUTPUT_DIR generated/default)

# Host sources. src/main.cpp stays on the executable.
set(JMO_HOST_SOURCES src/JMO_hooks.cpp)

# OBJECT and never STATIC, an archive drops the REX_EXPORT symbols.
add_library(JMO_common OBJECT ${JMO_HOST_SOURCES})
rexglue_setup_host_library(JMO_common)

if (WIN32)
  add_executable(JMO WIN32 src/main.cpp)
else ()
  add_executable(JMO src/main.cpp)
endif ()

rexglue_setup_target(JMO)
target_link_libraries(JMO PRIVATE JMO_common)
