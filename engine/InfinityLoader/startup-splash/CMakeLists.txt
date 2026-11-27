cmake_minimum_required(VERSION 3.20)
project(BG2HDStartupSplash LANGUAGES CXX)

add_executable(BG2HD-Splash WIN32 startup_splash.cpp)
target_compile_features(BG2HD-Splash PRIVATE cxx_std_17)
target_compile_definitions(BG2HD-Splash PRIVATE UNICODE _UNICODE WIN32_LEAN_AND_MEAN NOMINMAX)
target_link_libraries(BG2HD-Splash PRIVATE gdiplus shell32 dwmapi)
target_compile_options(BG2HD-Splash PRIVATE $<$<CXX_COMPILER_ID:MSVC>:/utf-8>)
set_property(TARGET BG2HD-Splash PROPERTY MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
