cmake_minimum_required(VERSION 3.20)
project(BG2HDStartupSplash LANGUAGES CXX RC)

set(BG2HD_ICON "${CMAKE_CURRENT_SOURCE_DIR}/BG2HD.ico")
configure_file(startup_splash.rc.in startup_splash.rc @ONLY)
set_source_files_properties("${CMAKE_CURRENT_BINARY_DIR}/startup_splash.rc" PROPERTIES
    OBJECT_DEPENDS "${BG2HD_ICON}")
add_executable(BG2HD-Splash WIN32 startup_splash.cpp "${CMAKE_CURRENT_BINARY_DIR}/startup_splash.rc"
    startup_splash.manifest)
target_include_directories(BG2HD-Splash PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
target_compile_features(BG2HD-Splash PRIVATE cxx_std_17)
target_compile_definitions(BG2HD-Splash PRIVATE UNICODE _UNICODE WIN32_LEAN_AND_MEAN NOMINMAX)
target_link_libraries(BG2HD-Splash PRIVATE gdiplus shell32 dwmapi ole32)
target_compile_options(BG2HD-Splash PRIVATE $<$<COMPILE_LANG_AND_ID:CXX,MSVC>:/utf-8>)
set_property(TARGET BG2HD-Splash PROPERTY MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>DLL")
target_link_options(BG2HD-Splash PRIVATE /Brepro /guard:cf /CETCOMPAT)
target_compile_options(BG2HD-Splash PRIVATE $<$<COMPILE_LANG_AND_ID:CXX,MSVC>:/guard:cf>)
