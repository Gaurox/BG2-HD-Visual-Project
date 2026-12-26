cmake_minimum_required(VERSION 3.20)

project(InfinityEngine-Enhancer LANGUAGES C CXX)
if(WIN32)
    enable_language(RC)
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(MSVC)
    # v143 is the native toolset for VS 2022.  Do not force it when a
    # supported older Visual Studio generator is selected for a local build.
    if(CMAKE_GENERATOR MATCHES "Visual Studio 17 2022")
        set(CMAKE_GENERATOR_TOOLSET "v143")
    endif()
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
endif()

option(IEE_BUILD_WINDOWS_DLL "Build the EEex DLL target" ${WIN32})
option(IEE_ENABLE_PVR_LIBDEFLATE "Build the optional libdeflate PVRZ decoder" OFF)
option(IEE_WARNINGS_AS_ERRORS "Treat project warnings as errors" OFF)
option(IEE_ENABLE_SANITIZERS "Enable AddressSanitizer and UndefinedBehaviorSanitizer" OFF)

if(IEE_BUILD_WINDOWS_DLL AND NOT WIN32)
    message(FATAL_ERROR "IEE_BUILD_WINDOWS_DLL requires a Windows toolchain")
endif()

include(CTest)
include(FetchContent)

function(iee_configure_target target)
    if(WIN32)
        # windows.h min/max macros break std::min/std::max/numeric_limits.
        target_compile_definitions(${target} PRIVATE NOMINMAX)
    endif()
    if(MSVC)
        target_compile_options(${target} PRIVATE /W4 /permissive-)
        if(IEE_WARNINGS_AS_ERRORS)
            target_compile_options(${target} PRIVATE /WX)
        endif()
    else()
        target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic)
        if(IEE_WARNINGS_AS_ERRORS)
            target_compile_options(${target} PRIVATE -Werror)
        endif()
    endif()

    if(IEE_ENABLE_SANITIZERS)
        if(WIN32 OR NOT CMAKE_CXX_COMPILER_ID MATCHES "Clang|GNU")
            message(FATAL_ERROR "IEE_ENABLE_SANITIZERS requires Clang or GCC on a non-Windows host")
        endif()
        target_compile_options(${target} PRIVATE -fsanitize=address,undefined -fno-omit-frame-pointer)
        target_link_options(${target} PRIVATE -fsanitize=address,undefined)
    endif()
endfunction()

set(FETCHCONTENT_UPDATES_DISCONNECTED ON CACHE BOOL "Disable FetchContent updates after the initial clone" FORCE)
set(SPDLOG_BUILD_EXAMPLE OFF CACHE BOOL "" FORCE)
set(SPDLOG_BUILD_EXAMPLE_HO OFF CACHE BOOL "" FORCE)
set(SPDLOG_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(SPDLOG_BUILD_BENCH OFF CACHE BOOL "" FORCE)

FetchContent_Declare(
    spdlog
    GIT_REPOSITORY https://github.com/gabime/spdlog.git
    # renovate: datasource=github-tags depName=gabime/spdlog versioning=semver
    GIT_TAG 6fa36017cfd5731d617e1a934f0e5ea9c4445b13 # v1.15.3
)
FetchContent_MakeAvailable(spdlog)

set(ZLIB_BUILD_TESTING OFF CACHE BOOL "" FORCE)
set(ZLIB_BUILD_SHARED OFF CACHE BOOL "" FORCE)
set(ZLIB_BUILD_STATIC ON CACHE BOOL "" FORCE)
set(ZLIB_INSTALL OFF CACHE BOOL "" FORCE)
FetchContent_Declare(
    zlib
    GIT_REPOSITORY https://github.com/madler/zlib.git
    # renovate: datasource=github-tags depName=madler/zlib versioning=semver
    GIT_TAG da607da739fa6047df13e66a2af6b8bec7c2a498 # v1.3.2
)
FetchContent_MakeAvailable(zlib)

set(IEE_VERSION "0.0.0-dev")
find_package(Git QUIET)
if(GIT_FOUND AND EXISTS "${CMAKE_SOURCE_DIR}/.git")
    execute_process(
        COMMAND "${GIT_EXECUTABLE}" describe --tags --always --dirty
        WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}"
        OUTPUT_VARIABLE IEE_VERSION
        OUTPUT_STRIP_TRAILING_WHITESPACE
        ERROR_QUIET
    )
endif()
if(IEE_VERSION STREQUAL "")
    set(IEE_VERSION "0.0.0-dev")
endif()

message(STATUS "InfinityEngine-Enhancer version: ${IEE_VERSION}")

set(IEE_GENERATED_DIR "${CMAKE_BINARY_DIR}/generated")
configure_file(
    "${CMAKE_SOURCE_DIR}/src/iee/core/version.h.in"
    "${IEE_GENERATED_DIR}/iee/core/version.h"
    @ONLY
)

add_library(iee_common STATIC
    src/iee/core/area_animation_clock_probe.cpp
    src/iee/core/area_animation_timeline.cpp
    src/iee/core/cache_budget_simulator.cpp
    src/iee/core/config.cpp
    src/iee/core/effect_frame_cache.cpp
    src/iee/core/creature_sprite_filter_math.cpp
    src/iee/core/shader_suite_config.cpp
    src/iee/core/shader_suite_math.cpp
    src/iee/core/logger.cpp
    src/iee/core/map_page_shadow.cpp
    src/iee/core/map_page_prepare_queue.cpp
    src/iee/core/map_page_preload_policy.cpp
    src/iee/core/map_texture_telemetry.cpp
    src/iee/core/map_view_burst_telemetry.cpp
    src/iee/core/native_occlusion_probe.cpp
    src/iee/core/pattern_scanner.cpp
    src/iee/core/process_resource_telemetry.cpp
    src/iee/core/sprite_p4_probe.cpp
    src/iee/core/pvr_demand_telemetry.cpp
    src/iee/creature_sprite_filter.cpp
    src/iee/shader_suite.cpp
    src/iee/game/area_texture.cpp
    src/iee/game/build_manifest.cpp
    src/iee/game/dds_texture.cpp
    src/iee/game/game_addrs.cpp
    src/iee/game/resref_runtime.cpp
    src/iee/game/shader_override.cpp
    src/iee/game/tile_liquid.cpp
    src/iee/game/tile_upscale.cpp
    src/iee/game/tis_palette.cpp
    src/iee/game/tis_runtime.cpp
    src/iee/game/wed_runtime.cpp
)

target_include_directories(iee_common
    PUBLIC
        "${CMAKE_SOURCE_DIR}/src"
        "${IEE_GENERATED_DIR}"
)

target_link_libraries(iee_common
    PUBLIC
        spdlog::spdlog
        ZLIB::ZLIBSTATIC
)

if(WIN32)
    target_link_libraries(iee_common PUBLIC version psapi)
endif()

target_compile_features(iee_common PUBLIC cxx_std_20)
iee_configure_target(iee_common)

if(IEE_BUILD_WINDOWS_DLL)
    if(CMAKE_VERSION VERSION_LESS 3.28)
        # EXCLUDE_FROM_ALL below keeps MinHook's unconditional install() rules
        # out of `cmake --install` (the CI layout check compares the install
        # tree against the release bundle).
        message(FATAL_ERROR "IEE_BUILD_WINDOWS_DLL requires CMake 3.28 or newer")
    endif()
    FetchContent_Declare(
        minhook
        GIT_REPOSITORY https://github.com/TsudaKageyu/minhook.git
        # renovate: datasource=github-tags depName=TsudaKageyu/minhook versioning=semver
        GIT_TAG c3fcafdc10146beb5919319d0683e44e3c30d537 # v1.3.4
        EXCLUDE_FROM_ALL
    )
    FetchContent_MakeAvailable(minhook)

    if(IEE_ENABLE_PVR_LIBDEFLATE)
      block(SCOPE_FOR VARIABLES)
        set(CMAKE_POLICY_DEFAULT_CMP0077 NEW)
        set(LIBDEFLATE_BUILD_STATIC_LIB ON)
        set(LIBDEFLATE_BUILD_SHARED_LIB OFF)
        set(LIBDEFLATE_COMPRESSION_SUPPORT OFF)
        set(LIBDEFLATE_DECOMPRESSION_SUPPORT ON)
        set(LIBDEFLATE_ZLIB_SUPPORT ON)
        set(LIBDEFLATE_GZIP_SUPPORT OFF)
        set(LIBDEFLATE_INSTALL OFF)
        FetchContent_Declare(
            libdeflate
            GIT_REPOSITORY https://github.com/ebiggers/libdeflate.git
            # renovate: datasource=github-tags depName=ebiggers/libdeflate versioning=semver
            GIT_TAG 92e6a0db9fa848d742f9eb286c92afc60f2c3dda # v1.26
            EXCLUDE_FROM_ALL
        )
        FetchContent_MakeAvailable(libdeflate)
      endblock()
    endif()

    find_package(Python3 REQUIRED COMPONENTS Interpreter)
    set(IEE_WATER_ROUTE2_REGISTRY
        "" CACHE FILEPATH "Water registry override; empty follows the current workspace registry")
    option(IEE_WATER_ROUTE2_ALLOW_REGISTRY_CHANGE "Explicit water-authoring build using a different registry" OFF)
    set(IEE_WATER_ROUTE2_ARGS)
    set(IEE_WATER_ROUTE2_POLICY_ARGS)
    if(IEE_WATER_ROUTE2_REGISTRY)
        list(APPEND IEE_WATER_ROUTE2_ARGS --input "${IEE_WATER_ROUTE2_REGISTRY}")
    endif()
    if(IEE_WATER_ROUTE2_ALLOW_REGISTRY_CHANGE)
        list(APPEND IEE_WATER_ROUTE2_ARGS --allow-registry-change)
        list(APPEND IEE_WATER_ROUTE2_POLICY_ARGS --allow-registry-change)
    endif()
    # Validate cached explicit overrides as well: an old cache must never
    # silently replace the current water namespace during an unrelated patch.
    execute_process(
        COMMAND "${Python3_EXECUTABLE}"
                "${CMAKE_SOURCE_DIR}/tools/generate_water_route2_registry.py"
                --print-default ${IEE_WATER_ROUTE2_ARGS}
        OUTPUT_VARIABLE IEE_WATER_ROUTE2_DEFAULT
        OUTPUT_STRIP_TRAILING_WHITESPACE
        COMMAND_ERROR_IS_FATAL ANY
    )
    string(JSON IEE_WATER_ROUTE2_REGISTRY GET "${IEE_WATER_ROUTE2_DEFAULT}" registry)
    string(JSON IEE_WATER_ROUTE2_POINTER GET "${IEE_WATER_ROUTE2_DEFAULT}" pointer)
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
        "${IEE_WATER_ROUTE2_POINTER}"
        "${CMAKE_SOURCE_DIR}/tools/generate_water_route2_registry.py")
    message(STATUS "Water route2 registry: ${IEE_WATER_ROUTE2_REGISTRY}")
    string(JSON IEE_WATER_ROUTE2_PARENT_REGISTRY GET "${IEE_WATER_ROUTE2_DEFAULT}" parent_registry)
    string(JSON IEE_WATER_ROUTE2_ACTIVE_REGISTRY GET "${IEE_WATER_ROUTE2_DEFAULT}" active_registry)
    set(IEE_WATER_ROUTE2_GENERATED
        "${IEE_GENERATED_DIR}/iee/water_route2_registry.generated.h")
    add_custom_command(
        OUTPUT "${IEE_WATER_ROUTE2_GENERATED}"
        COMMAND "${Python3_EXECUTABLE}"
                "${CMAKE_SOURCE_DIR}/tools/generate_water_route2_registry.py"
                --input "${IEE_WATER_ROUTE2_REGISTRY}"
                ${IEE_WATER_ROUTE2_POLICY_ARGS}
                --output "${IEE_WATER_ROUTE2_GENERATED}"
        DEPENDS
            "${CMAKE_SOURCE_DIR}/tools/generate_water_route2_registry.py"
            "${IEE_WATER_ROUTE2_REGISTRY}"
            "${IEE_WATER_ROUTE2_PARENT_REGISTRY}"
            "${IEE_WATER_ROUTE2_ACTIVE_REGISTRY}"
        VERBATIM
    )

    add_library(InfinityEngine-Enhancer SHARED
        src/iee/am0205e_animation_x4_test.cpp
        src/iee/am0700a_animation_x4_test.cpp
        src/iee/am3000a_frame_x4_test.cpp
        src/iee/area_animation_clock_diagnostics.cpp
        src/iee/area_animation_x4_registry.cpp
        src/iee/area_state.cpp
        src/iee/biglogo_ui_upscale.cpp
        src/iee/bridge_transition.cpp
        src/iee/parasite_video.cpp
        src/iee/creature_sprite_x2.cpp
        src/iee/diagnostics.cpp
        src/iee/dll_main.cpp
        src/iee/effect_animation_x4_registry.cpp
        src/iee/exports.cpp
        src/iee/features/tile_render.cpp
        src/iee/frame_hook.cpp
        src/iee/ground_icon_x2.cpp
        src/iee/item_description_x4.cpp
        src/iee/hooks.cpp
        src/iee/item_icon_x2.cpp
        src/iee/paperdoll_q3m.cpp
        src/iee/map_page_prewarm.cpp
        src/iee/map_page_prepare.cpp
        src/iee/map_page_preload.cpp
        src/iee/native_occlusion_bridge.cpp
        src/iee/post_process.cpp
        src/iee/shader_diagnostics.cpp
        src/iee/shader_probe.cpp
        src/iee/shader_uniform_bridge.cpp
        src/iee/startup_shell.cpp
        src/iee/supersample.cpp
        src/iee/water_textures.cpp
        src/iee/water_route2_registry.cpp
        src/iee/map_terrain.cpp
        "${IEE_WATER_ROUTE2_GENERATED}"
        src/iee/game/opengl_types.cpp
        src/iee/game/renderer.cpp
        src/iee/version.rc
    )

    target_link_libraries(InfinityEngine-Enhancer
        PRIVATE
            iee_common
            minhook
        psapi
        opengl32
        shell32
        Cabinet
        winmm
        bcrypt
        mfplat
        mfreadwrite
        mfuuid
        ole32
    )

    target_compile_definitions(InfinityEngine-Enhancer
        PRIVATE
            _WINDOWS
            _USRDLL
            WIN32_LEAN_AND_MEAN
            NOMINMAX
    )

    set_target_properties(InfinityEngine-Enhancer PROPERTIES OUTPUT_NAME "InfinityEngine-Enhancer")
    if(IEE_ENABLE_PVR_LIBDEFLATE)
        target_sources(InfinityEngine-Enhancer PRIVATE src/iee/core/pvr_fast_inflate.cpp)
        target_link_libraries(InfinityEngine-Enhancer PRIVATE libdeflate::libdeflate_static)
        target_compile_definitions(InfinityEngine-Enhancer PRIVATE IEE_ENABLE_PVR_LIBDEFLATE)
    endif()
    iee_configure_target(InfinityEngine-Enhancer)
    if(MSVC)
        # Keep optimized release binaries while emitting a separate linker PDB
        # for crash diagnosis. /DEBUG changes linker optimization defaults, so
        # preserve dead-code/data folding explicitly.
        target_compile_options(iee_common PRIVATE "$<$<CONFIG:Release>:/Zi>" "$<$<CONFIG:Release>:/guard:cf>")
        target_compile_options(InfinityEngine-Enhancer PRIVATE "$<$<CONFIG:Release>:/Zi>" "$<$<CONFIG:Release>:/guard:cf>")
        target_link_options(InfinityEngine-Enhancer PRIVATE
            "$<$<CONFIG:Release>:/DEBUG:FULL>"
            "$<$<CONFIG:Release>:/OPT:REF>"
            "$<$<CONFIG:Release>:/OPT:ICF>"
            # Record the PDB name only, not the build machine's folders.
            "$<$<CONFIG:Release>:/PDBALTPATH:%_PDB%>"
            # Control Flow Guard metadata and a valid PE checksum.
            "$<$<CONFIG:Release>:/guard:cf>"
            "$<$<CONFIG:Release>:/RELEASE>"
        )
    endif()

    set(IEE_RELEASE_BUNDLE_DIR "${CMAKE_BINARY_DIR}/release-bundle")
    set(IEE_SYMBOLS_DIR "${CMAKE_BINARY_DIR}/symbols")
    add_custom_target(release_bundle
        COMMAND "${CMAKE_COMMAND}" -E rm -rf "${IEE_RELEASE_BUNDLE_DIR}"
        COMMAND "${CMAKE_COMMAND}" -E rm -rf "${IEE_SYMBOLS_DIR}"
        COMMAND "${CMAKE_COMMAND}" -E make_directory "${IEE_RELEASE_BUNDLE_DIR}"
        COMMAND "${CMAKE_COMMAND}" -E make_directory "${IEE_SYMBOLS_DIR}"
        COMMAND "${CMAKE_COMMAND}" -E copy "${CMAKE_SOURCE_DIR}/LICENSE" "${IEE_RELEASE_BUNDLE_DIR}/LICENSE"
        COMMAND "${CMAKE_COMMAND}" -E copy "${CMAKE_SOURCE_DIR}/THIRD_PARTY_NOTICES.md" "${IEE_RELEASE_BUNDLE_DIR}/THIRD_PARTY_NOTICES.md"
        COMMAND "${CMAKE_COMMAND}" -E copy_directory "${CMAKE_SOURCE_DIR}/licenses" "${IEE_RELEASE_BUNDLE_DIR}/licenses"
        COMMAND "${CMAKE_COMMAND}" -E copy "$<TARGET_FILE:InfinityEngine-Enhancer>" "${IEE_RELEASE_BUNDLE_DIR}/InfinityEngine-Enhancer.dll"
        COMMAND "${CMAKE_COMMAND}" -E copy "$<TARGET_PDB_FILE:InfinityEngine-Enhancer>" "${IEE_SYMBOLS_DIR}/InfinityEngine-Enhancer.pdb"
        COMMAND "${CMAKE_COMMAND}" -E copy "${CMAKE_SOURCE_DIR}/tools/InfinityEngine-Enhancer.sample.ini" "${IEE_RELEASE_BUNDLE_DIR}/InfinityEngine-Enhancer.sample.ini"
        COMMAND "${CMAKE_COMMAND}" -E copy_directory "${CMAKE_SOURCE_DIR}/assets/override" "${IEE_RELEASE_BUNDLE_DIR}/override"
        COMMAND "${CMAKE_COMMAND}" -E copy "${CMAKE_SOURCE_DIR}/tools/M_IEEE.lua" "${IEE_RELEASE_BUNDLE_DIR}/override/M_IEEE.lua"
        COMMAND "${CMAKE_COMMAND}" -E copy_directory "${CMAKE_SOURCE_DIR}/assets/game-textures" "${IEE_RELEASE_BUNDLE_DIR}/iee-textures"
        COMMAND "${CMAKE_COMMAND}" -E copy_directory "${CMAKE_SOURCE_DIR}/assets/bridge-transition" "${IEE_RELEASE_BUNDLE_DIR}/iee-assets/bridge-transition"
        COMMAND "${CMAKE_COMMAND}" -E copy_directory "${CMAKE_SOURCE_DIR}/assets/effects" "${IEE_RELEASE_BUNDLE_DIR}/iee-assets/effects"
        DEPENDS InfinityEngine-Enhancer
        VERBATIM
    )

    install(TARGETS InfinityEngine-Enhancer RUNTIME DESTINATION . LIBRARY DESTINATION .)
    install(FILES "${CMAKE_SOURCE_DIR}/LICENSE" "${CMAKE_SOURCE_DIR}/THIRD_PARTY_NOTICES.md" DESTINATION .)
    install(DIRECTORY "${CMAKE_SOURCE_DIR}/licenses/" DESTINATION licenses)
    install(
        FILES
            "${CMAKE_SOURCE_DIR}/tools/InfinityEngine-Enhancer.sample.ini"
        DESTINATION .
    )
    install(FILES "${CMAKE_SOURCE_DIR}/tools/M_IEEE.lua" DESTINATION override)
    install(DIRECTORY "${CMAKE_SOURCE_DIR}/assets/override/" DESTINATION override)
    install(DIRECTORY "${CMAKE_SOURCE_DIR}/assets/game-textures/" DESTINATION iee-textures)
    install(DIRECTORY "${CMAKE_SOURCE_DIR}/assets/bridge-transition/" DESTINATION iee-assets/bridge-transition)
    install(DIRECTORY "${CMAKE_SOURCE_DIR}/assets/effects/" DESTINATION iee-assets/effects)
else()
    message(STATUS "Windows DLL target disabled on this host; building iee_common and tests only.")
endif()

if(BUILD_TESTING)
    add_executable(iee_effect_surface_owner_tests tests/effect_surface_owner_tests.cpp)
    target_include_directories(iee_effect_surface_owner_tests PRIVATE "${CMAKE_SOURCE_DIR}/src")
    iee_configure_target(iee_effect_surface_owner_tests)
    add_test(NAME iee_effect_surface_owner_tests COMMAND iee_effect_surface_owner_tests)
    add_executable(iee_effect_frame_cache_tests tests/effect_frame_cache_tests.cpp)
    target_link_libraries(iee_effect_frame_cache_tests PRIVATE iee_common)
    iee_configure_target(iee_effect_frame_cache_tests)
    add_test(NAME iee_effect_frame_cache_tests COMMAND iee_effect_frame_cache_tests)
    add_executable(iee_effect_presentation_trace_tests tests/effect_presentation_trace_tests.cpp)
    target_include_directories(iee_effect_presentation_trace_tests PRIVATE "${CMAKE_SOURCE_DIR}/src")
    iee_configure_target(iee_effect_presentation_trace_tests)
    add_test(NAME iee_effect_presentation_trace_tests COMMAND iee_effect_presentation_trace_tests)

    add_executable(iee_area_animation_lighting_tests tests/area_animation_lighting_tests.cpp)
    target_include_directories(iee_area_animation_lighting_tests PRIVATE "${CMAKE_SOURCE_DIR}/src")
    iee_configure_target(iee_area_animation_lighting_tests)
    add_test(NAME iee_area_animation_lighting_tests COMMAND iee_area_animation_lighting_tests)

    add_executable(iee_native_occlusion_feather_tests tests/native_occlusion_feather_tests.cpp)
    target_include_directories(iee_native_occlusion_feather_tests PRIVATE "${CMAKE_SOURCE_DIR}/src")
    iee_configure_target(iee_native_occlusion_feather_tests)
    add_test(NAME iee_native_occlusion_feather_tests COMMAND iee_native_occlusion_feather_tests)

    add_executable(iee_effect_occlusion_tests tests/effect_occlusion_tests.cpp)
    target_link_libraries(iee_effect_occlusion_tests PRIVATE iee_common)
    iee_configure_target(iee_effect_occlusion_tests)
    add_test(NAME iee_effect_occlusion_tests COMMAND iee_effect_occlusion_tests)

    add_executable(iee_map_page_shadow_preflight
        tools/map_page_shadow_preflight.cpp
    )
    target_link_libraries(iee_map_page_shadow_preflight PRIVATE iee_common)
    iee_configure_target(iee_map_page_shadow_preflight)

    add_executable(iee_tests
        tests/iee_tests.cpp
    )

    if(WIN32)
        # Exercise the production registry-v1/v2 parser without requiring a
        # live game or GL context. Texture creation remains outside the test.
        target_sources(iee_tests PRIVATE
            src/iee/area_animation_x4_registry.cpp
            src/iee/creature_sprite_x2.cpp
            src/iee/effect_animation_x4_registry.cpp
            src/iee/game/opengl_types.cpp
            src/iee/item_icon_x2.cpp
        )
        target_link_libraries(iee_tests PRIVATE opengl32 Cabinet bcrypt)
        add_executable(iee_menu_upscale_tests tests/menu_upscale_tests.cpp
            src/iee/biglogo_ui_upscale.cpp)
        target_link_libraries(iee_menu_upscale_tests PRIVATE iee_common)
        iee_configure_target(iee_menu_upscale_tests)
    endif()

    target_link_libraries(iee_tests PRIVATE iee_common)
    iee_configure_target(iee_tests)
    add_test(NAME iee_tests COMMAND iee_tests WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}")

    add_executable(iee_sprite_p4_probe_tests tests/sprite_p4_probe_tests.cpp)
    target_link_libraries(iee_sprite_p4_probe_tests PRIVATE iee_common)
    iee_configure_target(iee_sprite_p4_probe_tests)
    add_test(NAME iee_sprite_p4_probe_tests COMMAND iee_sprite_p4_probe_tests)

    if(WIN32)
        add_executable(iee_sprite_minification_tests tests/sprite_minification_tests.cpp)
        target_link_libraries(iee_sprite_minification_tests PRIVATE iee_common)
        iee_configure_target(iee_sprite_minification_tests)
        add_test(NAME iee_sprite_minification_tests COMMAND iee_sprite_minification_tests)

        add_executable(iee_paperdoll_q3m_tests tests/paperdoll_q3m_tests.cpp
            src/iee/paperdoll_q3m.cpp src/iee/game/opengl_types.cpp)
        target_link_libraries(iee_paperdoll_q3m_tests PRIVATE iee_common opengl32)
        iee_configure_target(iee_paperdoll_q3m_tests)
        # Invoked with the current pilot pack and measured-palette oracle.

        find_package(Python3 REQUIRED COMPONENTS Interpreter)
        set(IEE_PALETTE_FIXTURES "${IEE_GENERATED_DIR}/palette-fraction-fixtures")
        set(IEE_PALETTE_PIPELINE "${CMAKE_SOURCE_DIR}/../../../pipeline/scripts")
        add_custom_command(
            OUTPUT "${IEE_PALETTE_FIXTURES}/ready.txt"
            COMMAND "${Python3_EXECUTABLE}" -B "${IEE_PALETTE_PIPELINE}/palette_p2.py"
                    fixtures --output "${IEE_PALETTE_FIXTURES}"
            DEPENDS "${IEE_PALETTE_PIPELINE}/palette_p2.py"
                    "${IEE_PALETTE_PIPELINE}/palette_registry.py"
                    "${IEE_PALETTE_PIPELINE}/run_creature_sprite_x2.py"
                    "${IEE_PALETTE_PIPELINE}/palette_frac_encode.py"
                    "${CMAKE_SOURCE_DIR}/../../../sprite/families/playable-characters/6110-human-female-fighter/research/palette-q3m-p1-20260930-v1/decoder-golden.npz"
            VERBATIM)
        add_custom_target(iee_palette_fraction_fixtures DEPENDS "${IEE_PALETTE_FIXTURES}/ready.txt")
        add_executable(iee_palette_fraction_tests tests/palette_fraction_tests.cpp
            src/iee/creature_sprite_x2.cpp src/iee/game/opengl_types.cpp)
        add_dependencies(iee_palette_fraction_tests iee_palette_fraction_fixtures)
        target_link_libraries(iee_palette_fraction_tests PRIVATE iee_common opengl32 Cabinet bcrypt)
        iee_configure_target(iee_palette_fraction_tests)
        add_test(NAME iee_palette_fraction_tests COMMAND iee_palette_fraction_tests "${IEE_PALETTE_FIXTURES}")

        add_executable(iee_palette_monster_tests tests/palette_monster_tests.cpp
            src/iee/creature_sprite_x2.cpp src/iee/game/opengl_types.cpp)
        target_link_libraries(iee_palette_monster_tests PRIVATE iee_common opengl32 Cabinet bcrypt)
        iee_configure_target(iee_palette_monster_tests)
        add_executable(iee_palette_partner_tests tests/palette_partner_tests.cpp
            src/iee/creature_sprite_x2.cpp src/iee/game/opengl_types.cpp)
        target_link_libraries(iee_palette_partner_tests PRIVATE iee_common opengl32 Cabinet bcrypt)
        iee_configure_target(iee_palette_partner_tests)
        # 30 fps annex probe: run on a catalog fixture written by the asset builder.
        add_executable(iee_creature_interpolation_probe EXCLUDE_FROM_ALL tests/creature_interpolation_probe.cpp
            src/iee/creature_sprite_x2.cpp src/iee/game/opengl_types.cpp)
        target_link_libraries(iee_creature_interpolation_probe PRIVATE iee_common opengl32 Cabinet bcrypt)
        iee_configure_target(iee_creature_interpolation_probe)
        add_executable(iee_sprite_registry_v10_probe EXCLUDE_FROM_ALL
            tests/sprite_registry_v10_probe.cpp src/iee/game/opengl_types.cpp)
        target_link_libraries(iee_sprite_registry_v10_probe PRIVATE iee_common opengl32 Cabinet bcrypt)
        iee_configure_target(iee_sprite_registry_v10_probe)
        # Synthetic fixtures are generated explicitly by palette_monster_fixtures.py;
        # this target never starts production or regenerates Character evidence.

        add_executable(iee_effect_animation_x4_registry_tests
            tests/effect_animation_x4_registry_tests.cpp
            src/iee/effect_animation_x4_registry.cpp
            src/iee/game/opengl_types.cpp
        )
        target_link_libraries(iee_effect_animation_x4_registry_tests PRIVATE iee_common opengl32 Cabinet bcrypt)
        iee_configure_target(iee_effect_animation_x4_registry_tests)
        add_test(NAME iee_effect_animation_x4_registry_tests
            COMMAND iee_effect_animation_x4_registry_tests
            WORKING_DIRECTORY "${CMAKE_SOURCE_DIR}")
        add_executable(iee_effect_texture_cache_tests
            tests/effect_texture_cache_tests.cpp
            src/iee/effect_animation_x4_registry.cpp
            src/iee/game/opengl_types.cpp)
        target_link_libraries(iee_effect_texture_cache_tests PRIVATE iee_common opengl32 gdi32 user32 bcrypt)
        iee_configure_target(iee_effect_texture_cache_tests)
        add_test(NAME iee_effect_texture_cache_tests COMMAND iee_effect_texture_cache_tests)
    endif()

    if(WIN32 AND TARGET minhook)
        add_executable(iee_hook_preallocation_tests tests/hook_preallocation_tests.cpp)
        target_include_directories(iee_hook_preallocation_tests PRIVATE "${CMAKE_SOURCE_DIR}/src")
        target_link_libraries(iee_hook_preallocation_tests PRIVATE minhook)
        iee_configure_target(iee_hook_preallocation_tests)
        add_test(NAME iee_hook_preallocation_tests COMMAND iee_hook_preallocation_tests)
    endif()

    if(WIN32)
        # Isolated regression test for DLL worker ownership. It deliberately
        # does not link the renderer or registry so lifecycle failures remain
        # diagnosable even while those subsystems evolve.
        add_executable(iee_bridge_worker_tests
            tests/bridge_worker_lifecycle_tests.cpp
        )
        target_include_directories(iee_bridge_worker_tests PRIVATE "${CMAKE_SOURCE_DIR}/src")
        target_compile_features(iee_bridge_worker_tests PRIVATE cxx_std_20)
        iee_configure_target(iee_bridge_worker_tests)
        add_test(NAME iee_bridge_worker_tests COMMAND iee_bridge_worker_tests)

        add_executable(iee_startup_barrier_tests tests/startup_barrier_tests.cpp)
        target_include_directories(iee_startup_barrier_tests PRIVATE "${CMAKE_SOURCE_DIR}/src")
        iee_configure_target(iee_startup_barrier_tests)
        add_test(NAME iee_startup_barrier_tests COMMAND iee_startup_barrier_tests)
        set_tests_properties(iee_startup_barrier_tests PROPERTIES TIMEOUT 15)
    endif()
endif()
