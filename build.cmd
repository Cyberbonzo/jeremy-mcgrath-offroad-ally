@echo off
setlocal
if not defined REXSDK exit /b 1
set "CMAKE_PREFIX_PATH=%REXSDK%"
cmake -S port -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_CXX_COMPILER_TARGET=x86_64-pc-windows-msvc "-DCMAKE_CXX_FLAGS=--no-default-config -fms-runtime-lib=dll -fuse-ld=lld -D_CRT_SECURE_NO_WARNINGS" -DREXGLUE_RECOMP_OPTIMIZATION=O2 ||exit /b 1
cmake --build build --parallel 8
