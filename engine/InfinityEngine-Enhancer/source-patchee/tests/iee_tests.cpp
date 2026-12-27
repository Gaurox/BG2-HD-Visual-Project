#include <algorithm>
#include <array>
#include <cmath>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <memory>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <thread>
#include <utility>
#include <vector>

#include <zlib.h>

#ifdef _WIN32
#include <windows.h>
#include <compressapi.h>
#endif

#include "iee/core/config.h"
#include "iee/core/water_overlay_policy.h"
#include "iee/core/area_animation_clock_probe.h"
#include "iee/core/area_animation_archive.h"
#include "iee/core/area_animation_timeline.h"
#include "iee/core/cache_budget_simulator.h"
#include "iee/core/creature_interpolation_clock.h"
#include "iee/core/creature_pose_prefetch.h"
#include "iee/core/creature_sprite_filter_math.h"
#include "iee/core/shader_suite_math.h"
#include "iee/area_animation_x4_registry.h"
#include "iee/creature_sprite_x2.h"
#include "iee/creature_sprite_filter.h"
#include "iee/core/logger.h"
#include "iee/core/map_page_shadow.h"
#include "iee/core/map_page_prepare_queue.h"
#include "iee/core/map_page_preload_policy.h"
#include "iee/core/map_texture_telemetry.h"
#include "iee/core/map_view_burst_telemetry.h"
#include "iee/core/native_occlusion_probe.h"
#include "iee/core/pattern_scanner.h"
#include "iee/core/performance_samples.h"
#include "iee/core/process_resource_telemetry.h"
#include "iee/core/pvr_demand_telemetry.h"
#include "iee/features/tile_render.h"
#include "iee/game/active_area_runtime.h"
#include "iee/game/area_redraw_runtime.h"
#include "iee/game/area_texture.h"
#include "iee/game/build_manifest.h"
#include "iee/game/dds_texture.h"
#include "iee/game/eeex_doc_layouts_x64.h"
#include "iee/game/file_formats.h"
#include "iee/game/opengl_types.h"
#include "iee/game/runtime_types_x64.h"
#include "iee/game/shader_override.h"
#include "iee/game/tile_upscale.h"
#include "iee/game/tile_liquid.h"
#include "iee/game/tis_palette.h"
#include "iee/game/wed_runtime.h"
#include "iee/item_icon_x2.h"
#include "iee/shader_probe.h"
#include "iee/shader_suite.h"
#include "iee/water_route2_registry.h"

namespace iee::probe {
void record_creature_texture_trace(unsigned, int, int, int, int, int,
                                   std::string_view) noexcept {}
}  // namespace iee::probe

namespace {
int g_failures = 0;
std::uint32_t g_writableSectionProbe = 0x13579BDFu;
std::vector<int> g_creatureTextureLifecycle;

#ifdef _WIN32
std::array<std::byte, 32> test_sha256(const std::vector<std::byte>& bytes) {
  constexpr std::array<std::uint32_t, 64> constants{{
      0x428A2F98u, 0x71374491u, 0xB5C0FBCFu, 0xE9B5DBA5u, 0x3956C25Bu,
      0x59F111F1u, 0x923F82A4u, 0xAB1C5ED5u, 0xD807AA98u, 0x12835B01u,
      0x243185BEu, 0x550C7DC3u, 0x72BE5D74u, 0x80DEB1FEu, 0x9BDC06A7u,
      0xC19BF174u, 0xE49B69C1u, 0xEFBE4786u, 0x0FC19DC6u, 0x240CA1CCu,
      0x2DE92C6Fu, 0x4A7484AAu, 0x5CB0A9DCu, 0x76F988DAu, 0x983E5152u,
      0xA831C66Du, 0xB00327C8u, 0xBF597FC7u, 0xC6E00BF3u, 0xD5A79147u,
      0x06CA6351u, 0x14292967u, 0x27B70A85u, 0x2E1B2138u, 0x4D2C6DFCu,
      0x53380D13u, 0x650A7354u, 0x766A0ABBu, 0x81C2C92Eu, 0x92722C85u,
      0xA2BFE8A1u, 0xA81A664Bu, 0xC24B8B70u, 0xC76C51A3u, 0xD192E819u,
      0xD6990624u, 0xF40E3585u, 0x106AA070u, 0x19A4C116u, 0x1E376C08u,
      0x2748774Cu, 0x34B0BCB5u, 0x391C0CB3u, 0x4ED8AA4Au, 0x5B9CCA4Fu,
      0x682E6FF3u, 0x748F82EEu, 0x78A5636Fu, 0x84C87814u, 0x8CC70208u,
      0x90BEFFFAu, 0xA4506CEBu, 0xBEF9A3F7u, 0xC67178F2u,
  }};
  std::array<std::uint32_t, 8> state{{
      0x6A09E667u, 0xBB67AE85u, 0x3C6EF372u, 0xA54FF53Au,
      0x510E527Fu, 0x9B05688Cu, 0x1F83D9ABu, 0x5BE0CD19u,
  }};
  const auto rotateRight = [](std::uint32_t value, unsigned count) {
    return (value >> count) | (value << (32u - count));
  };
  const auto transform = [&](const std::uint8_t* block) {
    std::array<std::uint32_t, 64> words{};
    for (std::size_t index = 0; index < 16; ++index) {
      const auto offset = index * 4;
      words[index] = (static_cast<std::uint32_t>(block[offset]) << 24u) |
                     (static_cast<std::uint32_t>(block[offset + 1]) << 16u) |
                     (static_cast<std::uint32_t>(block[offset + 2]) << 8u) |
                     static_cast<std::uint32_t>(block[offset + 3]);
    }
    for (std::size_t index = 16; index < words.size(); ++index) {
      const auto s0 = rotateRight(words[index - 15], 7) ^
                      rotateRight(words[index - 15], 18) ^
                      (words[index - 15] >> 3u);
      const auto s1 = rotateRight(words[index - 2], 17) ^
                      rotateRight(words[index - 2], 19) ^
                      (words[index - 2] >> 10u);
      words[index] = words[index - 16] + s0 + words[index - 7] + s1;
    }
    auto a = state[0];
    auto b = state[1];
    auto c = state[2];
    auto d = state[3];
    auto e = state[4];
    auto f = state[5];
    auto g = state[6];
    auto h = state[7];
    for (std::size_t index = 0; index < words.size(); ++index) {
      const auto sum1 = rotateRight(e, 6) ^ rotateRight(e, 11) ^ rotateRight(e, 25);
      const auto temporary1 = h + sum1 + ((e & f) ^ (~e & g)) +
                              constants[index] + words[index];
      const auto temporary2 =
          (rotateRight(a, 2) ^ rotateRight(a, 13) ^ rotateRight(a, 22)) +
          ((a & b) ^ (a & c) ^ (b & c));
      h = g;
      g = f;
      f = e;
      e = d + temporary1;
      d = c;
      c = b;
      b = a;
      a = temporary1 + temporary2;
    }
    for (std::size_t index = 0; index < state.size(); ++index) {
      state[index] += std::array<std::uint32_t, 8>{{a, b, c, d, e, f, g, h}}[index];
    }
  };
  const auto* data = reinterpret_cast<const std::uint8_t*>(bytes.data());
  std::size_t offset = 0;
  while (bytes.size() - offset >= 64) {
    transform(data + offset);
    offset += 64;
  }
  std::array<std::uint8_t, 128> tail{};
  const auto remaining = bytes.size() - offset;
  if (remaining != 0) std::memcpy(tail.data(), data + offset, remaining);
  tail[remaining] = 0x80u;
  const std::size_t tailBytes = remaining < 56 ? 64 : 128;
  const auto bitLength = static_cast<std::uint64_t>(bytes.size()) * 8u;
  for (unsigned index = 0; index < 8; ++index) {
    tail[tailBytes - 1 - index] =
        static_cast<std::uint8_t>(bitLength >> (index * 8u));
  }
  transform(tail.data());
  if (tailBytes == 128) transform(tail.data() + 64);
  std::array<std::byte, 32> digest{};
  for (std::size_t index = 0; index < state.size(); ++index) {
    for (unsigned byte = 0; byte < 4; ++byte) {
      digest[index * 4 + byte] =
          static_cast<std::byte>(state[index] >> (24u - byte * 8u));
    }
  }
  return digest;
}
#endif

void executable_section_probe() {}

void record_creature_texture_bind(int textureId) {
  g_creatureTextureLifecycle.push_back(textureId);
}

void record_creature_texture_delete(int textureId) {
  g_creatureTextureLifecycle.push_back(-textureId);
}

void expect_true(bool condition, std::string_view message) {
  if (!condition) {
    std::cerr << "FAIL: " << message << '\n';
    ++g_failures;
  }
}

template <typename T, typename U>
void expect_eq(const T& actual, const U& expected, std::string_view message) {
  if (!(actual == expected)) {
    std::cerr << "FAIL: " << message << " (actual=" << actual << ", expected=" << expected << ")\n";
    ++g_failures;
  }
}

void expect_near(double actual, double expected, double tolerance,
                 std::string_view message) {
  if (!std::isfinite(actual) || std::abs(actual - expected) > tolerance) {
    std::cerr << "FAIL: " << message << " (actual=" << actual << ", expected=" << expected
              << ", tolerance=" << tolerance << ")\n";
    ++g_failures;
  }
}

void write_rel32_instruction(std::byte* instruction, std::uint8_t opcode,
                             std::size_t displacementOffset, std::size_t instructionSize,
                             const std::byte* target) {
  instruction[0] = static_cast<std::byte>(opcode);
  const auto displacement = static_cast<std::intptr_t>(target - (instruction + instructionSize));
  const auto rel32 = static_cast<std::int32_t>(displacement);
  std::memcpy(instruction + displacementOffset, &rel32, sizeof(rel32));
}

void test_parse_ida_pattern() {
  std::vector<std::byte> bytes;
  std::vector<bool> mask;
  expect_true(iee::core::parse_ida_pattern("48 8B ? ? 89 54 24 ??", bytes, mask),
              "IDA patterns should support wildcards");
  expect_eq(bytes.size(), std::size_t{8}, "Parsed pattern size should match token count");
  expect_true(
      mask[0] && mask[1] && !mask[2] && !mask[3] && mask[4] && mask[5] && mask[6] && !mask[7],
      "Pattern mask should mark wildcard positions");
}

void test_unique_pattern_matching() {
  const std::array<std::byte, 8> haystack{
      std::byte{0x48}, std::byte{0x8B}, std::byte{0x01}, std::byte{0x90},
      std::byte{0x48}, std::byte{0x8B}, std::byte{0x02}, std::byte{0x90},
  };
  const std::array<std::byte, 3> needle{
      std::byte{0x48},
      std::byte{0x8B},
      std::byte{0x00},
  };
  const std::vector<bool> wildcardMask{true, true, false};

  const auto ambiguous = iee::core::find_pattern_unique(haystack, needle, wildcardMask);
  expect_eq(ambiguous.count, std::size_t{2},
            "Ambiguous signatures should report two-or-more matches");
  expect_true(!ambiguous.unique(), "Ambiguous signatures must not be accepted as hook targets");

  const std::array<std::byte, 3> exactNeedle{
      std::byte{0x48},
      std::byte{0x8B},
      std::byte{0x01},
  };
  const std::vector<bool> exactMask{true, true, true};
  const auto unique = iee::core::find_pattern_unique(haystack, exactNeedle, exactMask);
  expect_eq(unique.count, std::size_t{1}, "A single signature occurrence should be reported once");
  expect_true(unique.unique() && unique.address == haystack.data(),
              "A unique signature should return its exact address");
}

void test_indirect_call_slot() {
  // mov ecx, eax; call [rip+0x10]
  std::array<std::byte, 32> code{std::byte{0x8B}, std::byte{0xC8}, std::byte{0xFF},
                                 std::byte{0x15}, std::byte{0x10}};
  expect_true(iee::core::indirect_call_slot(code.data() + 2) == code.data() + 24,
              "An indirect call should resolve its pointer slot after the instruction");
  expect_true(iee::core::indirect_call_slot(code.data()) == nullptr,
              "Another instruction must not resolve to a slot");
  code[3] = std::byte{0x25};
  expect_true(iee::core::indirect_call_slot(code.data() + 2) == nullptr,
              "An indirect jump must not be accepted as a call");
}

void test_eeex_frame_pacing_signatures() {
  const auto manifest = iee::game::find_manifest("BG2EE 2.7.3.x");
  expect_true(manifest.has_value(), "BG2EE 2.7.3 should be a known build");
  if (!manifest) return;
  const auto& pacing = manifest->get().eeexFramePacing;
  expect_true(pacing.enabled() && pacing.validate(), "BG2EE 2.7.3 should describe both EEex waits");
  for (const auto& wait : pacing.waits) {
    std::vector<std::byte> bytes;
    std::vector<bool> mask;
    expect_true(iee::core::parse_ida_pattern(wait.signature, bytes, mask) &&
                    wait.callOffset + 6 <= bytes.size(),
                "An EEex wait signature should contain its complete call");
    if (wait.callOffset + 6 > bytes.size()) continue;
    expect_true(bytes[wait.callOffset] == std::byte{0xFF} && mask[wait.callOffset] &&
                    bytes[wait.callOffset + 1] == std::byte{0x15} && mask[wait.callOffset + 1] &&
                    !mask[wait.callOffset + 2] && !mask[wait.callOffset + 5],
                "The call opcode is fixed and its build-specific displacement is not");
  }
}

void test_detour_tolerant_matching() {
  using iee::core::matches_past_prologue;

  // 21-byte RenderTexture signature; a 14-byte absolute-jump detour (FF 25 ...)
  // clobbered bytes 0..13, the rest is the original tail (see the 2.7.3 log).
  const std::array<std::uint8_t, 21> pattern{0x48, 0x8B, 0xC4, 0x44, 0x89, 0x48, 0x20,
                                             0x48, 0x83, 0xEC, 0x48, 0x48, 0x89, 0x58,
                                             0x08, 0x8B, 0xDA, 0x48, 0x89, 0x68, 0x10};
  std::array<std::uint8_t, 21> live = pattern;
  const std::array<std::uint8_t, 14> detour{0xFF, 0x25, 0x02, 0x00, 0x00, 0x00, 0x00,
                                            0x00, 0x70, 0xE7, 0x92, 0x42, 0xF9, 0x7F};
  std::copy(detour.begin(), detour.end(), live.begin());

  const auto toBytes = [](const auto& src) {
    std::vector<std::byte> out(src.size());
    for (std::size_t i = 0; i < src.size(); ++i) out[i] = std::byte{src[i]};
    return out;
  };
  const auto needle = toBytes(pattern);
  const auto haystack = toBytes(live);
  const std::vector<bool> mask(pattern.size(), true);

  expect_true(matches_past_prologue(haystack, needle, mask, 16, 4),
              "A detoured prologue with an intact tail should be accepted");

  // Corrupt a tail byte: the function is genuinely different -> reject.
  auto corrupted = haystack;
  corrupted[18] = std::byte{0xEE};
  expect_true(!matches_past_prologue(corrupted, needle, mask, 16, 4),
              "A mismatched tail byte must reject the candidate");

  // Too few verifiable tail bytes -> reject (cannot pass on prologue alone).
  expect_true(!matches_past_prologue(haystack, needle, mask, 16, 8),
              "Fewer verified tail bytes than required must reject");

  // A wholly different tail (e.g. wrong function at the RVA) -> reject.
  std::array<std::uint8_t, 21> other = live;
  for (std::size_t i = 16; i < other.size(); ++i) other[i] = 0x00;
  expect_true(!matches_past_prologue(toBytes(other), needle, mask, 16, 4),
              "An unrelated tail must reject the candidate");
}

void test_rel32_target_checked() {
  std::array<std::byte, 32> callBytes{};
  auto* callInstruction = callBytes.data() + 4;
  auto* callTarget = callBytes.data() + 24;
  write_rel32_instruction(callInstruction, 0xE8, 1, 5, callTarget);

  expect_true(iee::core::rel32_target_checked(callInstruction, 0xE8, 1, 5) == callTarget,
              "CALL rel32 decoding should return the target");
  expect_true(iee::core::rel32_target_checked(callInstruction, 0xE9, 1, 5) == nullptr,
              "Opcode validation should reject mismatched CALL instructions");

  std::array<std::byte, 32> jmpBytes{};
  auto* jmpInstruction = jmpBytes.data() + 8;
  auto* jmpTarget = jmpBytes.data() + 28;
  write_rel32_instruction(jmpInstruction, 0xE9, 1, 5, jmpTarget);

  expect_true(iee::core::rel32_target_checked(jmpInstruction, 0xE9, 1, 5) == jmpTarget,
              "JMP rel32 decoding should return the target");
}

void test_writable_non_executable_guards() {
#ifdef _WIN64
  const auto module = iee::core::get_module_span(nullptr);
  expect_true(module.has_value(), "Test executable module span should be available");
  if (!module) return;
  const auto moduleBase = reinterpret_cast<std::uintptr_t>(module->base);
  const auto writableAddress = reinterpret_cast<const void*>(&g_writableSectionProbe);
  const auto writableRva = reinterpret_cast<std::uintptr_t>(writableAddress) - moduleBase;
  expect_true(iee::core::is_read_write_non_executable_section(
                  *module, writableRva, sizeof(g_writableSectionProbe)),
              "Mutable test data should reside in a writable non-executable PE section");
  expect_true(iee::core::is_writable_non_executable_memory(
                  writableAddress, sizeof(g_writableSectionProbe)),
              "Mutable test data pages should be writable and non-executable");

  const auto executableAddress = reinterpret_cast<const void*>(&executable_section_probe);
  const auto executableRva = reinterpret_cast<std::uintptr_t>(executableAddress) - moduleBase;
  expect_true(!iee::core::is_read_write_non_executable_section(*module, executableRva, 1),
              "Executable code must be rejected as a data scratch section");
  expect_true(!iee::core::is_writable_non_executable_memory(executableAddress, 1),
              "Executable code pages must be rejected as writable scratch memory");
  expect_true(!iee::core::is_read_write_non_executable_section(*module, module->size, 1),
              "A range beyond the module image must be rejected");
#endif
}

void test_manifest_loading() {
  expect_true(iee::game::area_animation_are_y(2174, -13) == 2187 &&
                  iee::game::area_animation_are_y(2655, -7) == 2662,
              "CGameStatic drawing Y should normalize to both observed AR0900 ARE positions");
  expect_true(!iee::game::area_animation_are_y(
                  (std::numeric_limits<std::int32_t>::max)(), -1),
              "CGameStatic Y normalization should reject signed overflow");

  const auto& manifest = iee::game::current_manifest();
  expect_true(manifest.validate(), "Current build manifest should validate");
  expect_true(manifest.executableVersion.matches(2, 6, 6, 0),
              "Current manifest should require a BGEE 2.6.6 executable");
  expect_true(manifest.executableVersion.matches(2, 6, 6, 999),
              "The documented 2.6.6.x manifest should explicitly accept any revision");
  expect_true(iee::game::supports_product_name(manifest, "Baldur's Gate: Enhanced Edition"),
              "BGEE product-name punctuation should normalize safely");
  expect_true(!iee::game::supports_product_name(manifest, "Baldur's Gate II: Enhanced Edition"),
              "A sibling Infinity Engine game must not match the BGEE manifest");
  expect_eq(manifest.referenceRvas.loadArea, std::uintptr_t{0x27E710},
            "LoadArea reference RVA should match");
  expect_eq(manifest.referenceRvas.renderTexture, std::uintptr_t{0x4247E0},
            "RenderTexture reference RVA should match");
  expect_true(!manifest.pvrDemand.enabled(),
              "The unvalidated 2.6.6 PVR demand target must remain disabled");

  const auto found = iee::game::find_manifest("BGEE 2.6.6.x");
  expect_true(found.has_value(), "Known build manifest should be discoverable by id");
  if (found) {
    expect_eq(found->get().offsets.tisHeaderTileDimension, std::uintptr_t{0x14},
              "Manifest should carry the TIS header tile dimension offset");
  }
  expect_true(iee::game::find_manifest_for_version(2, 6, 6, 123).has_value(),
              "BGEE 2.6.6 should resolve by executable version");

  const auto found273 = iee::game::find_manifest("BGEE 2.7.3.x");
  expect_true(found273.has_value(), "2.7.3 manifest should be discoverable by id");
  if (found273) {
    expect_true(found273->get().validate(), "2.7.3 manifest should validate");
    expect_true(!found273->get().areaAnimations.enabled,
                "Unvalidated BGEE builds must keep area-animation hooks disabled");
    expect_true(!found273->get().itemIcons.enabled,
                "Unvalidated BGEE builds must keep item-icon hooks disabled");
    expect_eq(found273->get().referenceRvas.loadArea, std::uintptr_t{0x27EBD0},
              "2.7.3 LoadArea reference RVA should match the offline scan");
    expect_eq(found273->get().referenceRvas.renderTexture, std::uintptr_t{0x4257C0},
              "2.7.3 RenderTexture reference RVA should match the offline scan");
    expect_eq(found273->get().pvrDemand.demand, std::uintptr_t{0x3F6DC0},
              "2.7.3 PVR demand RVA should match the offline call graph");
    expect_true(!found273->get().pvrDemand.signature.empty(),
                "2.7.3 PVR demand diagnostics should fail closed on a signature");
    expect_true(found273->get().pvrDemand.decodeBoundary.enabled(),
                "2.7.3 PVR decoded handoff should carry exact static evidence");
    expect_eq(found273->get().pvrDemand.decodeBoundary.resourceDemandCallOffset,
              std::size_t{0xDC},
              "2.7.3 CRes::Demand call should remain at PVR Demand+0xDC");
    expect_eq(found273->get().pvrDemand.decodeBoundary.resourceDemand,
              std::uintptr_t{0x402A00},
              "2.7.3 CRes::Demand target should match the offline call graph");
    expect_eq(found273->get().pvrDemand.decodeBoundary.uncompressCallOffset,
              std::size_t{0x15F},
              "2.7.3 PVR uncompress call should remain at Demand+0x15F");
    expect_eq(found273->get().pvrDemand.decodeBoundary.uncompress,
              std::uintptr_t{0x4000F0},
              "2.7.3 PVR uncompress wrapper RVA should match the offline call graph");
    expect_true(found273->get().pvrDemand.lifecycleBoundary.enabled(),
                "2.7.3 PVR lifecycle diagnostics should carry exact static evidence");
    expect_eq(found273->get().pvrDemand.lifecycleBoundary.cacheEntries,
              std::uintptr_t{0x721B70},
              "2.7.3 PVR cache array should match the offline call graph");
    expect_eq(found273->get().pvrDemand.lifecycleBoundary.cacheRelease,
              std::uintptr_t{0x3F70B0},
              "2.7.3 PVR cache-release target should match the offline call graph");
    expect_eq(found273->get().pvrDemand.lifecycleBoundary.resourceFileOpen,
              std::uintptr_t{0x408430},
              "2.7.3 CRes file-open target should match the offline call graph");
  }
  expect_true(iee::game::find_manifest_for_version(2, 7, 3, 0).has_value(),
              "BGEE 2.7.3.0 should resolve by executable version");
  expect_true(iee::game::find_manifest_for_version(2, 7, 3, 42).has_value(),
              "BGEE 2.7.3.x should accept any revision");
  expect_true(!iee::game::find_manifest_for_version(2, 7, 2, 0).has_value(),
              "Adjacent unknown 2.7.2 must fail closed");
  expect_true(!iee::game::find_manifest_for_version(2, 7, 4, 0).has_value(),
              "Adjacent unknown 2.7.4 must fail closed");
  expect_true(!iee::game::find_manifest_for_version(2, 8, 0, 0).has_value(),
              "Unknown BGEE 2.8 builds must fail closed until validated");

  const auto bg2ee = iee::game::find_manifest("BG2EE 2.7.3.x");
  expect_true(bg2ee.has_value(), "BG2EE 2.7.3 manifest should be discoverable by id");
  if (bg2ee) {
    expect_true(bg2ee->get().validate(), "BG2EE 2.7.3 manifest should validate");
    expect_true(bg2ee->get().areaAnimations.enabled,
                "Validated BG2EE 2.7.3 area-animation hooks should be enabled");
    expect_true(bg2ee->get().worldOverlay.enabled,
                "Validated BG2EE 2.7.3 world-overlay hook should be enabled");
    expect_true(bg2ee->get().effectAnimations.enabled,
                "Validated BG2EE 2.7.3 effect-animation hooks should be enabled");
    expect_true(bg2ee->get().itemIcons.enabled,
                "Validated BG2EE 2.7.3 item-icon identity hook should be enabled");
    expect_eq(bg2ee->get().itemIcons.vidCellGetCurrentFrameSize,
              std::uintptr_t{0x411780},
              "BG2EE item CVidCell frame-size RVA should match the offline scan");
    expect_eq(bg2ee->get().itemIcons.vidCellResref, std::uintptr_t{0x110},
              "BG2EE item CVidCell resref offset should match the offline scan");
    expect_eq(bg2ee->get().itemIcons.vidCellCurrentFrame, std::uintptr_t{0x118},
              "BG2EE item CVidCell frame offset should match the offline scan");
    expect_eq(bg2ee->get().itemIcons.vidCellCurrentSequence, std::uintptr_t{0x11A},
              "BG2EE item CVidCell sequence offset should match the offline scan");
    expect_eq(bg2ee->get().itemIcons.vidCellPlaybackMode, std::uintptr_t{0x11C},
              "BG2EE item CVidCell playback offset should match the offline scan");
    expect_eq(bg2ee->get().itemIcons.vidCellRender, std::uintptr_t{0x424780},
              "BG2EE item CVidCell owner render RVA should match the offline call graph");
    expect_eq(bg2ee->get().itemIcons.vidCellCommonRenderTexture,
              std::uintptr_t{0x425530},
              "BG2EE item common texture-composition RVA should cover direct callers");
    expect_eq(bg2ee->get().itemIcons.groundItemVidCellRenderCall,
              std::uintptr_t{0x1F7C7D},
              "BG2EE ground-item callsite should identify the world-only CVidCell owner");
    auto incompleteItemRuntime = bg2ee->get().itemIcons;
    incompleteItemRuntime.vidCellCommonRenderTextureSignature = {};
    expect_true(!incompleteItemRuntime.validate(),
                "An item composition RVA without exact signature evidence must fail validation");
    expect_eq(bg2ee->get().effectAnimations.projectileBamRender,
              std::uintptr_t{0x233F20},
              "BG2EE projectile effect owner RVA should match the offline scan");
    expect_eq(bg2ee->get().effectAnimations.projectileVidCell,
              std::uintptr_t{0x1B8},
              "BG2EE projectile effect CVidCell offset should match the offline scan");
    expect_eq(bg2ee->get().effectAnimations.vvcVidCellRender,
              std::uintptr_t{0x254B00},
              "BG2EE CVEFVidCell::Render RVA should match its validated vtable slot");
    expect_eq(bg2ee->get().effectAnimations.vvcVidCell,
              std::uintptr_t{0x248},
              "BG2EE CVEFVidCell primary CVidCell offset should match the x64 layout");
    expect_eq(bg2ee->get().effectAnimations.infinityFxRender,
              std::uintptr_t{0x29DF60},
              "BG2EE final effect FXRender boundary should match both owner call graphs");
    auto incompleteEffectRuntime = bg2ee->get().effectAnimations;
    incompleteEffectRuntime.vvcVidCellRenderSignature = {};
    expect_true(!incompleteEffectRuntime.validate(),
                "A VVC render RVA without exact signature evidence must fail validation");
    expect_eq(bg2ee->get().worldOverlay.gameAreaRender, std::uintptr_t{0x189360},
              "BG2EE CGameArea::Render RVA should match the map-composition boundary");
    expect_eq(bg2ee->get().worldOverlay.drawFlushGl, std::uintptr_t{0x42B350},
              "BG2EE DrawFlush_GL RVA should match the deferred-render boundary");
    expect_eq(bg2ee->get().areaAnimations.gameStaticRenderBam, std::uintptr_t{0x1F2B50},
              "BG2EE CGameStatic::RenderBam RVA should match the validated prototype");
    expect_eq(bg2ee->get().areaAnimations.vidCellRenderTexture, std::uintptr_t{0x425790},
              "BG2EE CVidCell::RenderTexture RVA should match the validated prototype");
    expect_eq(bg2ee->get().areaAnimations.glTextureTable, std::uintptr_t{0x757040},
              "BG2EE engine texture descriptor table RVA should match TexImage");
    expect_true(
        bg2ee->get().areaAnimations.glTextureTableReferences ==
            std::array<std::uintptr_t, 3>{{0x42BBEC, 0x42D074, 0x42B037}},
        "BG2EE texture table references should cover DrawGen, TexImage, and DrawDelete");
    expect_eq(bg2ee->get().areaAnimations.glTextureSecondarySelectorReference,
              std::uintptr_t{0x42B90F},
              "BG2EE DrawFlush secondary selector should prove descriptor field +0x24");
    expect_eq(bg2ee->get().areaAnimations.realizedPalette, std::uintptr_t{0x72A1B0},
              "BG2EE realized palette RVA should target the writable Realize scratch table");
    expect_eq(bg2ee->get().areaAnimations.vidPaletteRealize, std::uintptr_t{0x421430},
              "BG2EE CVidPalette::Realize RVA should match the owner capture hook");
    expect_eq(bg2ee->get().areaAnimations.vidPaletteRealizeCallsite,
              std::uintptr_t{0x4242C1},
              "BG2EE owner Realize callsite should bind the validated palette scratch");
    expect_eq(bg2ee->get().areaAnimations.nativeTextureFormat, std::uintptr_t{0x2F7401C},
              "BG2EE native GL external-format RVA should match engine uploads");
    expect_eq(bg2ee->get().areaAnimations.nativeTextureType, std::uintptr_t{0x2F74020},
              "BG2EE native GL type RVA should follow the external-format global");
    expect_eq(bg2ee->get().areaAnimations.gameStaticResref, std::uintptr_t{0x1C0},
              "BG2EE CGameStatic resref offset should match the validated prototype");
    expect_eq(bg2ee->get().areaAnimations.gameStaticCurrentFrame, std::uintptr_t{0x1C8},
              "BG2EE CGameStatic current-frame offset should match the validated prototype");
    expect_eq(bg2ee->get().areaAnimations.gameStaticCurrentSequence, std::uintptr_t{0x1CA},
              "BG2EE CGameStatic sequence offset should match the validated prototype");
    expect_eq(bg2ee->get().areaAnimations.gameStaticPositionX, std::uintptr_t{0x0C},
              "BG2EE CGameStatic world-X offset should match RenderBam's fog gate");
    expect_eq(bg2ee->get().areaAnimations.gameStaticPositionY, std::uintptr_t{0x10},
              "BG2EE CGameStatic drawing-Y offset should match RenderBam's fog gate");
    expect_eq(bg2ee->get().areaAnimations.gameStaticHeight, std::uintptr_t{0x14},
              "BG2EE CGameStatic height offset should normalize drawing Y to ARE Y");
    expect_eq(bg2ee->get().areaAnimations.infinityFxRenderClippingPolys,
              std::uintptr_t{0x29E4C0},
              "BG2EE FXRenderClippingPolys RVA should match the offline call graph");
    expect_true(
        !bg2ee->get().areaAnimations.infinityFxRenderClippingPolysSignature.empty(),
        "BG2EE FXRenderClippingPolys should carry a fail-closed signature");
    expect_eq(bg2ee->get().areaAnimations.fxSurfacePool,
              std::uintptr_t{0x2F74050},
              "BG2EE phase1 should identify the OpenGL FX staging-pool data");
    expect_eq(bg2ee->get().areaAnimations.fxSurfacePoolReference,
              std::uintptr_t{0x42CB1B},
              "BG2EE phase1 should identify the RIP-relative FX pool reference");
    expect_true(!bg2ee->get().areaAnimations.fxSurfacePoolReferenceSignature.empty(),
                "BG2EE FX pool reference should carry a fail-closed signature");
    auto incompleteProbe = bg2ee->get().areaAnimations;
    incompleteProbe.infinityFxRenderClippingPolysSignature = {};
    expect_true(!incompleteProbe.validate(),
                "A clipping-probe RVA without its signature must fail validation");
    auto incompleteFxPool = bg2ee->get().areaAnimations;
    incompleteFxPool.fxSurfacePoolReference = 0;
    expect_true(!incompleteFxPool.validate(),
                "Partial phase1 FX surface evidence must fail validation");
    expect_eq(bg2ee->get().areaAnimations.monsterRender, std::uintptr_t{0x32D770},
              "BG2EE CGameAnimationTypeMonster::Render RVA should match the factory "
              "vtable and offline scan");
    expect_eq(bg2ee->get().areaAnimations.monsterIcewindRender, std::uintptr_t{0x32E360},
              "BG2EE CGameAnimationTypeMonsterIcewind::Render RVA should match the factory "
              "and offline scan");
    expect_eq(bg2ee->get().areaAnimations.monsterAnimationId, std::uintptr_t{0x08},
              "BG2EE monster animation-id offset should match the offline scan");
    expect_eq(bg2ee->get().areaAnimations.monsterCurrentCell, std::uintptr_t{0xCD8},
              "BG2EE monster current-cell offset should match the offline scan");
    expect_true(bg2ee->get().areaAnimations.monsterCompositeCells ==
                    std::array<std::uintptr_t, 2>{0x1288, 0xF88} &&
                    bg2ee->get().areaAnimations.monsterCompositeEnabled ==
                    std::array<std::uintptr_t, 2>{0x127C, 0x125C},
                "Monster composite offsets must match the native body/extra/equipment draw order");
    expect_eq(bg2ee->get().areaAnimations.monsterQuadrantRender,
              std::uintptr_t{0x3305A0},
              "BG2EE CGameAnimationTypeMonsterQuadrant::Render RVA should match the "
              "vtable and offline scan");
    expect_eq(bg2ee->get().areaAnimations.monsterQuadrantPartCount,
              std::uintptr_t{0xD59},
              "BG2EE MonsterQuadrant part-count offset should match its native loop");
    expect_eq(bg2ee->get().areaAnimations.multiNewRender,
              std::uintptr_t{0x32FD20},
              "BG2EE CGameAnimationTypeMultiNew::Render RVA should match the vtable "
              "and offline scan");
    expect_eq(bg2ee->get().areaAnimations.multiNewPartCount,
              std::uintptr_t{0xD35},
              "BG2EE MultiNew part-count offset should match its native loop");
    expect_eq(bg2ee->get().areaAnimations.monsterMultiRender,
              std::uintptr_t{0x32F8D0},
              "Firkraag's palette stack must route through native MonsterMulti");
    expect_eq(bg2ee->get().areaAnimations.monsterMultiPartCount,
              std::uintptr_t{0x12F9},
              "MonsterMulti must use its own loop bound, not MultiNew's 0xD35");
    auto incompleteMonsterMulti = bg2ee->get().areaAnimations;
    incompleteMonsterMulti.monsterMultiRenderSignature = {};
    expect_true(!incompleteMonsterMulti.validate(),
                "MonsterMulti without executable signature evidence must fail closed");
    incompleteMonsterMulti = bg2ee->get().areaAnimations;
    incompleteMonsterMulti.monsterMultiPartCount = 0;
    expect_true(!incompleteMonsterMulti.validate(),
                "MonsterMulti without its native count offset must fail closed");
    incompleteMonsterMulti = bg2ee->get().areaAnimations;
    incompleteMonsterMulti.monsterMultiRender = 0;
    expect_true(!incompleteMonsterMulti.validate(),
                "MonsterMulti without its native entry point must fail closed");
    incompleteMonsterMulti.monsterMultiPartCount = 0;
    incompleteMonsterMulti.monsterMultiRenderSignature = {};
    expect_true(incompleteMonsterMulti.validate(),
                "Omitting optional MonsterMulti evidence must preserve older manifests");
    expect_eq(bg2ee->get().areaAnimations.multipartCurrentCells,
              std::uintptr_t{0xCD8},
              "BG2EE multipart current-cell array should match both native renderers");
    expect_eq(bg2ee->get().areaAnimations.vidCellStride,
              std::uintptr_t{0x138},
              "BG2EE multipart CVidCell stride should match native pointer arithmetic");
    expect_true(!bg2ee->get().areaAnimations.monsterQuadrantRenderSignature.empty() &&
                    !bg2ee->get().areaAnimations.multiNewRenderSignature.empty(),
                "BG2EE multipart Render methods should carry fail-closed signatures");
    auto incompleteMultipart = bg2ee->get().areaAnimations;
    incompleteMultipart.multiNewRenderSignature = {};
    expect_true(!incompleteMultipart.validate(),
                "Partial multipart creature evidence must fail validation");
    expect_eq(bg2ee->get().areaAnimations.characterRender, std::uintptr_t{0x32C240},
              "BG2EE CGameAnimationTypeCharacter::Render RVA should match the character "
              "factory vtable and offline scan");
    expect_eq(bg2ee->get().areaAnimations.characterCurrentCell, std::uintptr_t{0xD00},
              "BG2EE character body-cell offset should match the layered renderer");
    expect_eq(bg2ee->get().areaAnimations.characterOverlayCells[0],
              std::uintptr_t{0x1360},
              "BG2EE character weapon-cell offset should match the layered renderer");
    expect_eq(bg2ee->get().areaAnimations.characterOverlayCells[1],
              std::uintptr_t{0x1888},
              "BG2EE character offhand-cell offset should match the layered renderer");
    expect_eq(bg2ee->get().areaAnimations.characterOverlayCells[2],
              std::uintptr_t{0x1DB0},
              "BG2EE character helmet-cell offset should match the layered renderer");
    expect_eq(bg2ee->get().areaAnimations.vidCellPalette, std::uintptr_t{0x08},
              "BG2EE CVidCell palette owner offset should match the Realize callsite");
    expect_eq(bg2ee->get().areaAnimations.vidCellResref, std::uintptr_t{0x110},
              "BG2EE CVidCell resref offset should match the offline scan");
    expect_eq(bg2ee->get().areaAnimations.vidCellCurrentFrame, std::uintptr_t{0x118},
              "BG2EE CVidCell current-frame offset should match the modeled layout");
    expect_eq(bg2ee->get().areaAnimations.vidCellCurrentSequence, std::uintptr_t{0x11A},
              "BG2EE CVidCell sequence offset should match the modeled layout");
    expect_eq(bg2ee->get().referenceRvas.loadArea, std::uintptr_t{0x27EBD0},
              "BG2EE shares the BGEE 2.7.3 LoadArea RVA (unified engine image)");
    expect_eq(bg2ee->get().referenceRvas.renderTexture, std::uintptr_t{0x4257C0},
              "BG2EE shares the BGEE 2.7.3 RenderTexture RVA (unified engine image)");
    expect_eq(bg2ee->get().pvrDemand.demand, std::uintptr_t{0x3F6DC0},
              "BG2EE PVR demand RVA should match the unified 2.7.3 image");
    expect_true(bg2ee->get().pvrDemand.decodeBoundary.enabled(),
                "BG2EE PVR decoded handoff should carry exact static evidence");
    expect_eq(bg2ee->get().pvrDemand.decodeBoundary.consumeWindowOffset,
              std::size_t{0x164},
              "BG2EE native PVR field/upload window should start at Demand+0x164");
    expect_true(bg2ee->get().pvrDemand.lifecycleBoundary.enabled(),
                "BG2EE PVR lifecycle diagnostics should carry exact static evidence");
    expect_eq(bg2ee->get().pvrDemand.lifecycleBoundary.cacheEntryCount,
              std::size_t{128},
              "BG2EE PVR lifecycle boundary should cover the native 128-entry cache");
    expect_eq(bg2ee->get().pvrDemand.lifecycleBoundary.resourceFileOpenCallOffset,
              std::size_t{0xE2},
              "BG2EE CRes file-open call should remain at CRes::Demand+0xE2");
    auto incompletePvrDemand = bg2ee->get();
    incompletePvrDemand.pvrDemand.signature = {};
    expect_true(!incompletePvrDemand.validate(),
                "A PVR demand RVA without exact signature evidence must fail validation");
    auto incompletePvrBoundary = bg2ee->get();
    incompletePvrBoundary.pvrDemand.decodeBoundary.uncompress = 0;
    expect_true(!incompletePvrBoundary.validate(),
                "Partial PVR decoded-handoff evidence must fail manifest validation");
    auto incompletePvrLifecycle = bg2ee->get();
    incompletePvrLifecycle.pvrDemand.lifecycleBoundary.cacheReleaseSignature = {};
    expect_true(!incompletePvrLifecycle.validate(),
                "Partial PVR lifecycle evidence must fail manifest validation");
    expect_true(
        iee::game::supports_product_name(*bg2ee, "Baldur's Gate II: Enhanced Edition"),
        "BG2EE product name should match its own manifest");
    expect_true(!iee::game::supports_product_name(*bg2ee, "Baldur's Gate: Enhanced Edition"),
                "BGEE must not match the BG2EE manifest");
  }

  // BGEE and BG2EE share fixed version 2.7.3, so identity selection must
  // disambiguate on product name rather than returning the first version match.
  const auto bgeeIdentity = iee::game::find_manifest_for_identity(
      2, 7, 3, 0, "Baldur's Gate: Enhanced Edition");
  expect_true(bgeeIdentity.has_value(), "BGEE 2.7.3 should resolve by identity");
  if (bgeeIdentity) {
    expect_true(bgeeIdentity->get().buildId == "BGEE 2.7.3.x",
                "BGEE identity should select the BGEE manifest");
  }
  const auto bg2eeIdentity = iee::game::find_manifest_for_identity(
      2, 7, 3, 0, "Baldur's Gate II: Enhanced Edition");
  expect_true(bg2eeIdentity.has_value(), "BG2EE 2.7.3 should resolve by identity");
  if (bg2eeIdentity) {
    expect_true(bg2eeIdentity->get().buildId == "BG2EE 2.7.3.x",
                "BG2EE identity should select the BG2EE manifest, not BGEE's");
  }
  expect_true(!iee::game::find_manifest_for_identity(2, 7, 3, 0,
                                                    "Icewind Dale: Enhanced Edition")
                   .has_value(),
              "An unvalidated sibling game must still fail closed");
  expect_true(!iee::game::find_manifest_for_identity(2, 7, 2, 0,
                                                    "Baldur's Gate II: Enhanced Edition")
                   .has_value(),
              "Adjacent unknown versions must fail closed even with a known product name");
}

void test_rendered_area_owner_recovery() {
  using namespace iee::game;
  const auto known = find_manifest_for_identity(2, 7, 3, 0, "Baldur's Gate II: Enhanced Edition");
  expect_true(known.has_value(), "Owner recovery needs the supported BG2EE manifest");
  if (!known) return;
  const auto& manifest = known->get();
  CInfGame owner{};
  CGameArea active{};
  CGameArea other{};
  const void* denied = nullptr;
  const auto read = [&](const auto* address, auto& value) {
    if (address == denied) return false;
    const auto begin = reinterpret_cast<std::uintptr_t>(address);
    const auto inObject = [&](const auto& object) {
      const auto base = reinterpret_cast<std::uintptr_t>(&object);
      return begin >= base && begin - base <= sizeof(object) &&
             sizeof(value) <= sizeof(object) - (begin - base);
    };
    if (!inObject(owner) && !inObject(active) && !inObject(other)) return false;
    std::memcpy(&value, address, sizeof(value));
    return true;
  };
  const auto store = [&](std::uintptr_t offset, const auto& value) {
    std::memcpy(reinterpret_cast<std::byte*>(&owner) + offset, &value, sizeof(value));
  };
  std::array<CGameArea*, 12> areas{};
  areas[0] = &active;
  areas[1] = &other;
  store(manifest.offsets.infGameAreas, areas);
  store(manifest.offsets.infGameVisibleArea, std::uint8_t{0});
  active.m_pGame = other.m_pGame = &owner;
  active.m_bAreaLoaded = other.m_bAreaLoaded = 1;

  expect_true(resolve_rendered_area_owner(&active, manifest, read) == &owner,
              "An already-loaded visible area must recover the owner without a LoadArea callback");
  expect_true(!resolve_rendered_area_owner(&other, manifest, read),
              "An offscreen area's identical owner must not seed active rendering");
  active.m_pGame = nullptr;
  expect_true(!resolve_rendered_area_owner(&active, manifest, read),
              "A missing owner must fail closed");
  active.m_pGame = reinterpret_cast<CInfGame*>(std::uintptr_t{0x1000});
  expect_true(!resolve_rendered_area_owner(&active, manifest, read),
              "An unreadable owner must fail closed without dereferencing it");
  active.m_pGame = &owner;
  denied = &active.m_pGame;
  expect_true(!resolve_rendered_area_owner(&active, manifest, read),
              "An unreadable back pointer must fail closed");
  denied = nullptr;
  active.m_bAreaLoaded = 0;
  expect_true(!resolve_rendered_area_owner(&active, manifest, read),
              "An area that is still loading must not seed rendering");
  active.m_bAreaLoaded = 1;
  store(manifest.offsets.infGameVisibleArea, std::uint8_t{1});
  expect_true(!resolve_rendered_area_owner(&active, manifest, read) &&
                  resolve_rendered_area_owner(&other, manifest, read) == &owner,
              "Owner recovery must follow the settled visible area across a transition");
  store(manifest.offsets.infGameVisibleArea, std::uint8_t{0xFF});
  CGameArea* master = &active;
  store(manifest.offsets.infGameAreaMaster, master);
  expect_true(resolve_rendered_area_owner(&active, manifest, read) == &owner,
              "The existing loaded-master fallback must remain available");
  denied = &active.m_bAreaLoaded;
  expect_true(!resolve_rendered_area_owner(&active, manifest, read),
              "An unreadable loaded flag must not pass the owner's round trip");
  expect_true(!resolve_rendered_area_owner(nullptr, manifest, read),
              "A null render target must fail closed");
}

void test_initial_map_redraw() {
  using namespace iee::game;
  const auto known = find_manifest_for_identity(2, 7, 3, 0, "Baldur's Gate II: Enhanced Edition");
  if (!known) { expect_true(false, "Redraw test needs a supported manifest"); return; }
  const auto& manifest = known->get();
  CInfGame owner{};
  CGameArea area{};
  CResWED firstWed{}, secondWed{};
  std::array<CGameArea*, 12> areas{};
  areas[0] = &area;
  std::memcpy(reinterpret_cast<std::byte*>(&owner) + manifest.offsets.infGameAreas,
              &areas, sizeof(areas));
  const std::uint8_t visible = 0;
  std::memcpy(reinterpret_cast<std::byte*>(&owner) + manifest.offsets.infGameVisibleArea,
              &visible, sizeof(visible));
  area.m_pGame = &owner;
  area.m_bAreaLoaded = 1;
  area.m_pResWED = &firstWed;
  area.m_cInfinity.m_pArea = &area;
  area.m_cInfinity.pResWED = &firstWed;
  area.m_cInfinity.bInitialized = 1;
  const auto read = [&](const auto* address, auto& value) {
    const auto at = reinterpret_cast<std::uintptr_t>(address);
    const auto within = [&](const auto& object) {
      const auto base = reinterpret_cast<std::uintptr_t>(&object);
      return at >= base && at - base < sizeof(object) && sizeof(value) <= sizeof(object) - (at - base);
    };
    if (!within(owner) && !within(area)) return false;
    std::memcpy(&value, address, sizeof(value));
    return true;
  };
  bool allowWrite = true;
  int writes = 0;
  const auto write = [&](auto* address, const auto& value) {
    if (!allowWrite || address != reinterpret_cast<std::byte*>(&area.m_cInfinity.bRefreshVRamRect))
      return false;
    ++writes;
    std::memcpy(address, &value, sizeof(value));
    return true;
  };
  AreaRedrawRequest redraw;
  expect_true(redraw.request(&area, manifest, 1, read, write),
              "First HD render must invalidate a native map cache created before hooks were ready");
  expect_eq(area.m_cInfinity.bRefreshVRamRect, 1, "Request the native full-cache refresh");
  area.m_cInfinity.bRefreshVRamRect = 0;  // Native CInfinity::Render consumes the flag.
  expect_true(!redraw.request(&area, manifest, 1, read, write) && writes == 1,
              "Steady frames must retain the engine cache instead of rebuilding it every frame");
  expect_true(redraw.request(&area, manifest, 2, read, write),
              "Reloading the same area and WED pointers must invalidate once for the new load");
  area.m_cInfinity.bRefreshVRamRect = 0;
  area.m_pResWED = &secondWed;
  expect_true(!redraw.request(&area, manifest, 2, read, write),
              "A WED transition must wait for the native renderer's WED to agree");
  area.m_cInfinity.pResWED = &secondWed;
  allowWrite = false;
  expect_true(!redraw.request(&area, manifest, 2, read, write),
              "Read-only native memory must be rejected without consuming the request");
  allowWrite = true;
  expect_true(redraw.request(&area, manifest, 2, read, write),
              "A deferred refresh must retry after the native area becomes writable");
  area.m_cInfinity.bInitialized = 0;
  expect_true(!redraw.request(&area, manifest, 3, read, write),
              "An uninitialized renderer must not be mutated");
  area.m_cInfinity.bInitialized = 1;
  area.m_cInfinity.m_pArea = nullptr;
  expect_true(!redraw.request(&area, manifest, 3, read, write),
              "The embedded renderer must point back to the exact active area");
  area.m_cInfinity.m_pArea = &area;
  area.m_bAreaLoaded = 0;
  expect_true(!redraw.request(&area, manifest, 3, read, write),
              "An area still loading must not consume the refresh");
  area.m_bAreaLoaded = 1;
  expect_true(redraw.request(&area, manifest, 3, read, write),
              "A completed area must receive its previously deferred refresh");
  expect_true(!redraw.request(nullptr, manifest, 4, read, write),
              "Null render targets must fail closed");
}

void test_runtime_type_layouts() {
  using namespace iee::game;

  expect_eq(sizeof(CRes), std::size_t{0x58}, "CRes should match the curated x64 layout");
  expect_eq(sizeof(CResWED), std::size_t{0x88}, "CResWED should match the curated x64 layout");
  expect_eq(sizeof(CVidTile), std::size_t{0x110}, "CVidTile should match the curated x64 layout");
  expect_eq(sizeof(CVidCell), std::size_t{0x138}, "CVidCell should match the curated x64 layout");
  expect_eq(sizeof(CVidMode), std::size_t{0x318}, "CVidMode should match the curated x64 layout");
  expect_eq(sizeof(CVisibilityMap), std::size_t{0x70},
            "CVisibilityMap should match the curated x64 layout");
  expect_eq(sizeof(CTypedPtrListOpaque), std::size_t{0x38},
            "CTypedPtrList should match the curated x64 layout");
  expect_eq(sizeof(CInfTileSet), std::size_t{0x138},
            "CInfTileSet should match the curated x64 layout");
  expect_eq(sizeof(CInfGame), std::size_t{0x97F8}, "CInfGame should match the curated x64 layout");
  expect_eq(sizeof(CInfinity), std::size_t{0x498}, "CInfinity should match the curated x64 layout");
  expect_eq(sizeof(CGameArea), std::size_t{0x1120},
            "CGameArea should match the curated x64 layout");
  expect_eq(sizeof(CGameSprite), std::size_t{0x5388},
            "CGameSprite should match the curated x64 layout");

  expect_eq(offsetof(CRes, pData), std::size_t{0x40}, "CRes::pData offset should match EEex docs");
  expect_eq(offsetof(CRes, bLoaded), std::size_t{0x51},
            "CRes::bLoaded offset should match EEex docs");
  expect_eq(offsetof(CVidTile, pRes), std::size_t{0x100},
            "CVidTile::pRes offset should match EEex docs");
  expect_eq(offsetof(CInfGame, m_worldTime), std::size_t{0x3FA0},
            "CInfGame::m_worldTime offset should match EEex docs");
  expect_eq(offsetof(CInfGame, m_vcLocator), std::size_t{0x92C0},
            "CInfGame::m_vcLocator offset should match EEex docs");
  expect_eq(offsetof(CInfinity, m_ptCurrentPosExact), std::size_t{0x2F4},
            "CInfinity::m_ptCurrentPosExact offset should match EEex docs");
  expect_eq(offsetof(CInfinity, m_pArea), std::size_t{0x340},
            "CInfinity::m_pArea offset should match EEex docs");
  expect_eq(offsetof(CGameArea, m_resref), std::size_t{0x204},
            "CGameArea::m_resref offset should match EEex docs");
  expect_eq(offsetof(CGameArea, m_cInfinity), std::size_t{0x5C8},
            "CGameArea::m_cInfinity offset should match EEex docs");
  expect_eq(offsetof(CGameArea, m_lTiledObjects), std::size_t{0xED0},
            "CGameArea::m_lTiledObjects offset should match EEex docs");
  expect_eq(offsetof(CGameSprite, m_currentArea), std::size_t{0x3A20},
            "CGameSprite::m_currentArea offset should match EEex docs");
  expect_eq(offsetof(CGameSprite, m_spriteEffectVidCell), std::size_t{0x3C70},
            "CGameSprite::m_spriteEffectVidCell offset should match EEex docs");
  expect_eq(offsetof(CGameSprite, m_posExact), std::size_t{0x4714},
            "CGameSprite::m_posExact offset should match EEex docs");
}

void test_file_format_layouts() {
  using namespace iee::game;

  expect_eq(sizeof(PVRTextureHeaderV3), std::size_t{0x34},
            "PVRTextureHeaderV3 should match EEex docs");
  expect_eq(sizeof(ResFixedHeader_st), std::size_t{0x14},
            "ResFixedHeader_st should match EEex docs");
  expect_eq(sizeof(TisFileHeader), std::size_t{0x18},
            "TisFileHeader should carry the locally validated tile-dimension field");
  expect_eq(sizeof(WED_WedHeader_st), std::size_t{0x2C}, "WED_WedHeader_st should match EEex docs");
  expect_eq(sizeof(WED_LayerHeader_st), std::size_t{0x18},
            "WED_LayerHeader_st should match EEex docs");
  expect_eq(sizeof(WED_PolyHeader_st), std::size_t{0x14},
            "WED_PolyHeader_st should match EEex docs");
  expect_eq(sizeof(WED_PolyList_st), std::size_t{0x12}, "WED_PolyList_st should match EEex docs");
  expect_eq(sizeof(WED_PolyPoint_st), std::size_t{0x4}, "WED_PolyPoint_st should match EEex docs");
  expect_eq(sizeof(WED_ScreenSectionList), std::size_t{0x4},
            "WED_ScreenSectionList should match EEex docs");
  expect_eq(sizeof(WED_TileData_st), std::size_t{0xA}, "WED_TileData_st should match EEex docs");
  expect_eq(sizeof(WED_TiledObject_st), std::size_t{0x1A},
            "WED_TiledObject_st should match EEex docs");
  expect_eq(sizeof(bamHeader_st), std::size_t{0x18}, "bamHeader_st should match EEex docs");
  expect_eq(sizeof(BAMHEADERV2), std::size_t{0x20}, "BAMHEADERV2 should match EEex docs");
  expect_eq(sizeof(frame), std::size_t{0x18}, "frame should match EEex docs");
  expect_eq(sizeof(frameTableEntry_st), std::size_t{0xC},
            "frameTableEntry_st should match EEex docs");
  expect_eq(sizeof(st_tiledef), std::size_t{0x18}, "st_tiledef should match EEex docs");

  expect_eq(offsetof(PVRTextureHeaderV3, u32MetaDataSize), std::size_t{0x30},
            "PVRTextureHeaderV3::u32MetaDataSize offset should match EEex docs");
  expect_eq(offsetof(TisFileHeader, tileDimension), std::size_t{0x14},
            "TisFileHeader::tileDimension offset should match the validated runtime fact");
  expect_eq(offsetof(WED_WedHeader_st, dwFlags), std::size_t{0x28},
            "WED_WedHeader_st::dwFlags offset should match EEex docs");
  expect_eq(offsetof(WED_LayerHeader_st, nOffsetToTileData), std::size_t{0x10},
            "WED_LayerHeader_st::nOffsetToTileData offset should match EEex docs");
  expect_eq(offsetof(WED_TileData_st, bFlags), std::size_t{0x6},
            "WED_TileData_st::bFlags offset should match EEex docs");
  expect_eq(offsetof(bamHeader_st, nFrameListOffset), std::size_t{0x14},
            "bamHeader_st::nFrameListOffset offset should match EEex docs");
  expect_eq(offsetof(frameTableEntry_st, ___u4), std::size_t{0x8},
            "frameTableEntry_st::___u4 offset should match EEex docs");
}

void test_eeex_doc_layout_maps() {
  using namespace iee::game::eeex_doc;
  const auto find_field = [](const auto& fields, std::string_view name) -> const FieldDesc* {
    for (const auto& field : fields) {
      if (field.name == name) {
        return &field;
      }
    }
    return nullptr;
  };

  expect_eq(CInfGameLayout.size, std::uint32_t{0x97F8},
            "CInfGame doc layout size should match EEex docs");
  expect_eq(CInfGameLayout.fieldCount, std::uint32_t{128},
            "CInfGame doc layout should expose every EEex field row");
  expect_eq(CInfinityLayout.size, std::uint32_t{0x498},
            "CInfinity doc layout size should match EEex docs");
  expect_eq(CInfinityLayout.fieldCount, std::uint32_t{90},
            "CInfinity doc layout should expose every EEex field row");
  expect_eq(CGameAreaLayout.size, std::uint32_t{0x1120},
            "CGameArea doc layout size should match EEex docs");
  expect_eq(CGameAreaLayout.fieldCount, std::uint32_t{105},
            "CGameArea doc layout should expose every EEex field row");
  expect_eq(CGameSpriteLayout.size, std::uint32_t{0x5388},
            "CGameSprite doc layout size should match EEex docs");
  expect_eq(CGameSpriteLayout.fieldCount, std::uint32_t{339},
            "CGameSprite doc layout should expose every EEex field row");
  expect_eq(CGameAnimationTypeLayout.fieldCount, std::uint32_t{24},
            "CGameAnimationType doc layout should expose every EEex field row");
  expect_eq(CGameOptionsLayout.fieldCount, std::uint32_t{153},
            "CGameOptions doc layout should expose every EEex field row");
  expect_eq(CVidModeLayout.fieldCount, std::uint32_t{42},
            "CVidMode doc layout should expose every EEex field row");

  const auto* animationShaderField = find_field(CGameAnimationTypeFields, "m_bUseSpriteShader");
  expect_true(animationShaderField != nullptr,
              "CGameAnimationType should expose the sprite-shader field from EEex docs");
  if (animationShaderField) {
    expect_eq(animationShaderField->offset, std::uint32_t{0x20},
              "CGameAnimationType::m_bUseSpriteShader offset should match EEex docs");
  }

  const auto* optionShaderField = find_field(CGameOptionsFields, "m_bUseSpriteShader");
  expect_true(optionShaderField != nullptr,
              "CGameOptions should expose the sprite-shader option from EEex docs");
  if (optionShaderField) {
    expect_eq(optionShaderField->offset, std::uint32_t{0x238},
              "CGameOptions::m_bUseSpriteShader offset should match EEex docs");
  }

  const auto* areaInfinityField = find_field(CGameAreaFields, "m_cInfinity");
  expect_true(areaInfinityField != nullptr,
              "CGameArea should expose the embedded CInfinity field from EEex docs");
  if (areaInfinityField) {
    expect_eq(areaInfinityField->offset, std::uint32_t{0x5C8},
              "CGameArea::m_cInfinity offset should match EEex docs");
  }

  const auto* areaTiledObjectField = find_field(CGameAreaFields, "m_lTiledObjects");
  expect_true(areaTiledObjectField != nullptr,
              "CGameArea should expose the tiled-object list from EEex docs");
  if (areaTiledObjectField) {
    expect_eq(areaTiledObjectField->offset, std::uint32_t{0xED0},
              "CGameArea::m_lTiledObjects offset should match EEex docs");
  }

  const auto* visibleAreaField = find_field(CInfGameFields, "m_visibleArea");
  expect_true(visibleAreaField != nullptr,
              "CInfGame should expose the visible-area selector from EEex docs");
  if (visibleAreaField) {
    expect_eq(visibleAreaField->offset, std::uint32_t{0x6590},
              "CInfGame::m_visibleArea offset should match EEex docs");
  }

  const auto* gameAreasField = find_field(CInfGameFields, "m_gameAreas");
  expect_true(gameAreasField != nullptr,
              "CInfGame should expose the loaded area table from EEex docs");
  if (gameAreasField) {
    expect_eq(gameAreasField->offset, std::uint32_t{0x6598},
              "CInfGame::m_gameAreas offset should match EEex docs");
  }

  const auto* masterAreaField = find_field(CInfGameFields, "m_pGameAreaMaster");
  expect_true(masterAreaField != nullptr,
              "CInfGame should expose the master area pointer from EEex docs");
  if (masterAreaField) {
    expect_eq(masterAreaField->offset, std::uint32_t{0x65F8},
              "CInfGame::m_pGameAreaMaster offset should match EEex docs");
  }
  expect_true(CGameSpriteFields[0].name == "baseclass_0",
              "CGameSprite doc layout should begin at the documented baseclass");
  expect_true(CGameSpriteFields.back().name == "m_bOutline",
              "CGameSprite doc layout should include the final documented field");
}

void test_config_parsing() {
  const auto tempPath = std::filesystem::current_path() / "InfinityEngine-Enhancer-test.ini";
  {
    std::ofstream out(tempPath, std::ios::trunc);
    expect_true(static_cast<bool>(out), "Config test fixture should be writable");
    out << "[Core]\n";
    out << "VerboseLogs = true\n\n";
    out << "[Rendering]\n";
    out << "EnableAnisotropicFiltering = false\n";
    out << "MaxAnisotropy = 4.0\n";
    out << "LODBias = -0.5\n\n";
    out << "EnableTilePageDiagnostics = true\n";
    out << "MapAreaZoomMaxStepMs = 24\n";
    out << "EnableMapAreaZoomCatchUp = true\n\n";
    out << "EnableMapPagePrewarm = true\n";
    out << "EnableMapPageOffframeProbe = true\n";
    out << "EnableMapPageOffframeConsume = true\n";
    out << "EnableMapPagePrepare = true\n";
    out << "Ar1000MapPriorityHoldSeconds = 20\n";
    out << "EnableAr1000MapDeferredPriority = true\n";
    out << "EnableMapPagePreload = true\n";
    out << "EnableAr1000MapPreload30Fps = true\n";
    out << "MapPagePreloadBindings = private cache/bindings.index\n";
    out << "MapPagePrepareCache = private cache/AR0900\n";
    out << "MapPagePrewarmPagesPerFrame = 2\n";
    out << "MapPagePrewarmBudgetMs = 6.5\n";
    out << "MapPagePrewarmMaxPages = 80\n";
    out << "MapPagePrewarmDelayFrames = 45\n";
    out << "[Shaders]\nEnableCreatureSpritePaletteTrace = true\nEnablePaperdollUIProbe = true\nEnablePaperdollQ3mTest = true\n";
  }

  iee::core::EngineConfig cfg{};
  expect_true(!cfg.enablePaperdollUIProbe, "Paperdoll UI probe defaults off");
  expect_true(!cfg.enablePaperdollQ3mTest, "Paperdoll Q3m test defaults off");
  expect_true(!cfg.enableAr1000MapPreload30Fps, "AR1000 30 FPS profile defaults off");
  expect_eq(cfg.ar1000MapPriorityHoldSeconds, std::uint32_t{0}, "AR1000 priority hold defaults off");
  expect_true(!cfg.enableAr1000MapDeferredPriority, "AR1000 deferred priority defaults off");
  expect_true(iee::core::ConfigManager::load(tempPath, cfg),
              "ConfigManager::load should parse a valid INI");
  expect_true(cfg.enableVerboseLogging, "Verbose logging flag should parse");
  expect_true(cfg.enableCreatureSpritePaletteTrace, "P3 palette trace should parse explicitly");
  expect_true(cfg.enablePaperdollUIProbe, "Paperdoll UI probe should parse explicitly");
  expect_true(cfg.enablePaperdollQ3mTest, "Paperdoll Q3m test should parse explicitly");
  expect_true(!cfg.enableAnisotropicFiltering, "Rendering bool should parse");
  expect_eq(cfg.maxAnisotropy, 4.0f, "Floating-point values should parse");
  expect_eq(cfg.lodBias, -0.5f, "Negative float values should parse");
  expect_true(cfg.enableTilePageDiagnostics, "tile-page diagnostics flag should parse");
  expect_eq(cfg.mapAreaZoomMaxStepMs, std::uint32_t{24}, "map zoom step should parse from Rendering");
  expect_true(cfg.enableMapAreaZoomCatchUp, "optional zoom catch-up should parse");
  expect_true(cfg.enableMapPagePrewarm, "map-page prewarm flag should parse");
  expect_true(cfg.enableMapPageOffframeProbe,
              "map-page off-frame probe flag should parse");
  expect_true(cfg.enableMapPageOffframeConsume,
              "map-page off-frame consume flag should parse");
  expect_true(cfg.enableMapPagePrepare, "B1 flag should parse independently");
  expect_eq(cfg.ar1000MapPriorityHoldSeconds, std::uint32_t{20}, "AR1000 priority hold should parse");
  expect_true(cfg.enableAr1000MapDeferredPriority, "AR1000 deferred priority should parse");
  expect_true(cfg.enableMapPagePreload, "B1.3 flag should parse");
  expect_true(cfg.enableAr1000MapPreload30Fps, "AR1000 30 FPS profile should parse");
  expect_true(cfg.mapPagePreloadBindings == std::filesystem::path("private cache/bindings.index"), "B1.3 path should preserve spaces");
  expect_eq(cfg.mapPagePrepareCache.generic_string(), std::string{"private cache/AR0900"},
            "B1 cache path should preserve spaces");
  expect_eq(cfg.mapPagePrewarmPagesPerFrame, std::uint32_t{2},
            "map-page per-frame limit should parse");
  expect_eq(cfg.mapPagePrewarmBudgetMs, 6.5f, "map-page time budget should parse");
  expect_eq(cfg.mapPagePrewarmMaxPages, std::uint32_t{80},
            "map-page plan cap should parse");
  expect_eq(cfg.mapPagePrewarmDelayFrames, std::uint32_t{45},
            "map-page delay should parse");

  std::error_code ec;
  std::filesystem::remove(tempPath, ec);
}

void test_config_numeric_bounds() {
  const auto tempPath = std::filesystem::current_path() / "InfinityEngine-Enhancer-bounds-test.ini";
  {
    std::ofstream out(tempPath, std::ios::trunc);
    out << "[Rendering]\n";
    out << "MaxAnisotropy = 1000\n";
    out << "LODBias = nan\n";
    out << "LODBias = 0.5junk\n";
    out << "MapPagePrewarmPagesPerFrame = 0\n";
    out << "MapPagePrewarmBudgetMs = 1000\n";
    out << "MapPagePrewarmMaxPages = 999\n";
    out << "MapPagePrewarmDelayFrames = 9999\n";
  }

  iee::core::EngineConfig cfg{};
  iee::core::ConfigLoadDiagnostics diagnostics{};
  expect_true(iee::core::ConfigManager::load(tempPath, cfg, &diagnostics),
              "ConfigManager::load should accept and normalize numeric input");
  expect_eq(cfg.maxAnisotropy, 64.0f, "Anisotropy should be clamped to a safe bound");
  expect_eq(cfg.lodBias, -0.25f, "Non-finite LOD bias should use the default");
  expect_eq(cfg.mapPagePrewarmPagesPerFrame, std::uint32_t{1},
            "Map prewarm page count should keep at least one page per step");
  expect_eq(cfg.mapPagePrewarmBudgetMs, 50.0f,
            "Map prewarm time budget should be clamped");
  expect_eq(cfg.mapPagePrewarmMaxPages, std::uint32_t{96},
            "Map prewarm plan should preserve the native-cache reserve");
  expect_eq(cfg.mapPagePrewarmDelayFrames, std::uint32_t{600},
            "Map prewarm delay should be bounded");
  expect_eq(diagnostics.invalidValues, std::size_t{2},
            "Invalid numeric values should be reported to the bootstrap logger");

  std::error_code error;
  std::filesystem::remove(tempPath, error);
}

void test_config_reports_malformed_values() {
  const auto tempPath =
      std::filesystem::current_path() / "InfinityEngine-Enhancer-invalid-test.ini";
  {
    std::ofstream out(tempPath, std::ios::trunc);
    out << "[Core]\n";
    out << "VerboseLogs = perhaps\n";
    out << "this line has no equals sign\n";
  }

  iee::core::EngineConfig cfg{};
  iee::core::ConfigLoadDiagnostics diagnostics{};
  expect_true(iee::core::ConfigManager::load(tempPath, cfg, &diagnostics),
              "Readable config files should keep valid/default values");
  expect_true(!cfg.enableVerboseLogging, "Invalid bool should retain its safe default");
  expect_eq(diagnostics.invalidValues, std::size_t{1},
            "Invalid bool should be counted for post-init diagnostics");
  expect_eq(diagnostics.malformedLines, std::size_t{1},
            "Malformed lines should be counted for post-init diagnostics");

  std::error_code error;
  std::filesystem::remove(tempPath, error);
}

void test_logger_rotation_is_bounded() {
  namespace fs = std::filesystem;
  constexpr std::size_t maxFileSize = 512;
  constexpr std::size_t backupFileCount = 2;
  const fs::path tempDirectory =
      fs::current_path() / "InfinityEngine-Enhancer-log-rotation-test";
  const fs::path logPath = tempDirectory / "rotation.log";
  std::error_code error;
  fs::remove_all(tempDirectory, error);
  error.clear();
  fs::create_directories(tempDirectory, error);
  expect_true(!error, "Logger rotation fixture directory should be writable");
  if (error) return;

  {
    auto sink = iee::core::detail::make_rotating_file_sink(
        logPath.string(), {maxFileSize, backupFileCount});
    spdlog::logger testLogger("iee-rotation-test", sink);
    testLogger.set_pattern("%v");
    for (std::size_t index = 0; index < 80; ++index) {
      testLogger.info("rotation record {:03}: abcdefghijklmnopqrstuvwxyz0123456789", index);
    }
    testLogger.flush();
  }

  const std::array expectedFiles{
      logPath, tempDirectory / "rotation.1.log", tempDirectory / "rotation.2.log"};
  for (const auto& path : expectedFiles) {
    error.clear();
    const auto size = fs::file_size(path, error);
    expect_true(!error, "Rotating logger should retain the active file and requested backups");
    if (!error) {
      expect_true(size > 0 && size <= maxFileSize,
                  "Every retained log file should respect the configured byte limit");
    }
  }
  expect_true(!fs::exists(tempDirectory / "rotation.3.log"),
              "Rotating logger should discard files beyond the backup count");

  error.clear();
  fs::remove_all(tempDirectory, error);
  expect_true(!error, "Logger rotation fixture should be removable after the sink closes");
}

void test_water_overlay_route2_policy() {
  using iee::water_route2::art_draw_color;
  expect_eq(art_draw_color(0x80345678UL, {128, 160}), 0xA0345678UL,
            "Paired secondary opacity changes alpha only");
  expect_eq(art_draw_color(0x40345678UL, {128, 160}), 0x40345678UL,
            "Unexpected fade alpha remains native");
  expect_eq(art_draw_color(0xFF345678UL, {128, 160}), 0xFF345678UL,
            "Opaque land is not attenuated");
  expect_eq(art_draw_color(0x80345678UL, {}), 0x80345678UL,
            "Native registry defaults preserve draw color");
  expect_eq(art_draw_color(0x80345678UL, {128, 256}), 0x80345678UL,
            "Invalid opacity fails closed");
  using iee::core::route2_water_strength;
  using iee::water_route2::RegistryEntry;
  using iee::water_route2::Query;
  using iee::water_route2::identity_matches;
  using iee::water_route2::resref_array;
  {
    using iee::water_route2::select_secondary_art_entry;
    const std::array<std::uint16_t, 2> tiles{4800, 4801};
    const std::array<std::uint16_t, 2> rainTiles{4800, 4801};
    RegistryEntry dry{};
    dry.wed = dry.baseTis = resref_array("AR0300N");
    dry.overlayTis = resref_array("YFWFGY");
    dry.secondaryArtTiles = tiles;
    dry.secondaryArtSourceAlpha = 128;
    dry.secondaryArtTargetAlpha = 160;
    RegistryEntry rain = dry;
    rain.overlayTis = resref_array("YFWFGYR");
    rain.secondaryArtTiles = rainTiles; // same IDs, independent generated arrays
    const std::array<const RegistryEntry*, 2> variants{&dry, &rain};
    expect_true(select_secondary_art_entry("AR0300N", variants) == &dry,
                "Dry/rain duplicates must retain the shared secondary opacity contract");
    expect_true(select_secondary_art_entry("AR0300", variants) == nullptr,
                "Night opacity never applies to the day WED");
    rain.secondaryArtTargetAlpha = 128;
    expect_true(select_secondary_art_entry("AR0300N", variants) == nullptr,
                "Conflicting weather opacity fails closed");
    rain = dry;
    const std::array<std::uint16_t, 1> differentTiles{4800};
    rain.secondaryArtTiles = differentTiles;
    expect_true(select_secondary_art_entry("AR0300N", variants) == nullptr,
                "Different secondary role sets fail closed");
    rain = dry;
    rain.wedSha256[0] = std::byte{1};
    expect_true(select_secondary_art_entry("AR0300N", variants) == nullptr,
                "Different base WED evidence fails closed");
    rain = dry;
    rain.overlayTis = resref_array("YHTB30");
    rain.overlaySlot = dry.overlaySlot + 1;
    expect_true(select_secondary_art_entry("AR0300N", variants) == &dry,
                "Slots of one A-D paving share the secondary opacity contract");
    rain.secondaryArtTargetAlpha = 192;
    expect_true(select_secondary_art_entry("AR0300N", variants) == nullptr,
                "Paving slots with different opacity still fail closed");
  }
  iee::water_route2::Match timing{};
  expect_true(!timing.supports_pass(false) && !timing.supports_pass(true),
              "A neutral entry without a timeline remains native in both passes");
  timing.materialId = 1;
  timing.temporalFrameCount = 36;
  timing.temporalSourceFps = 15.0f;
  timing.temporalTargetFps = 30.0f;
  timing.temporalAtlasColumns = 7;
  timing.temporalAtlasStridePixels = 264;
  timing.temporalAtlasPaddingPixels = 4;
  expect_true(timing.temporal_only() && timing.supports_pass(false) && timing.supports_pass(true),
              "Explicit zero-strength timing runs for dry and rain without procedural RGB");
  timing.approvedStrength = 0.7f;
  expect_true(!timing.temporal_only() && timing.supports_pass(false) && !timing.supports_pass(true),
              "Existing positive-strength lake retains its dry-only qualification");
  timing.materialId = 5;
  expect_true(timing.supports_pass(true), "Existing swamp weather remains qualified");
  timing.approvedStrength = 0.0f;
  timing.temporalFrameCount = 0;
  expect_true(!timing.supports_pass(false) && !timing.supports_pass(true),
              "Incomplete zero-strength timeline fails closed");
  std::array<std::string_view, 5> slots{"AR0900", "WTLAKE", "", "", ""};
  RegistryEntry entry{};
  entry.wed = resref_array("AR0900");
  entry.baseTis = resref_array("AR0900");
  entry.overlayTis = resref_array("WTLAKE");
  entry.overlaySlot = 1;
  entry.gridWidth = 80;
  entry.gridHeight = 60;
  entry.slotCount = 5;
  entry.baseTileCount = 5752;
  entry.overlayTileCount = 6;
  entry.overlayCoverageCells = 1635;
  entry.slots = {resref_array("AR0900"), resref_array("WTLAKE"),
                 resref_array(""), resref_array(""), resref_array("")};
  Query query{"AR0900", "AR0900", "WTLAKE", "WLAKE00", slots,
              1, 80, 60, 5752, 6, 1635, 2048, 2048};
  expect_true(identity_matches(query, entry), "Exact manifested identity is eligible");
  slots[4] = "WTPOOL";
  expect_true(!identity_matches(query, entry), "Additional populated overlay is excluded");
  slots[4] = "";
  query.wed = "AR0900N";
  expect_true(!identity_matches(query, entry), "Night identity is excluded without an entry");
  query.wed = "AR0900";
  query.overlayTileCount = 7;
  expect_true(!identity_matches(query, entry), "Unknown overlay tile count is excluded");
  using iee::water_route2::approved_material_identity;
  const std::span<const std::string_view> layout{slots.data(), slots.size()};
  expect_true(!approved_material_identity(entry, "AR0900", layout, 1),
              "Timing-only identity keeps its native cell mode");
  entry.approvedStrength = 0.7f;
  expect_true(approved_material_identity(entry, "AR0900", layout, 1),
              "Approved dry identity supplies its material cell mode");
  expect_true(!approved_material_identity(entry, "AR0900N", layout, 1) &&
                  !approved_material_identity(entry, "AR0900", layout, 2),
              "Material cell mode stays on the exact WED and slot");
  slots[1] = "WTLAKER";
  expect_true(!approved_material_identity(entry, "AR0900", layout, 1),
              "Rain resource is never taken for the WED's dry overlay");
  slots[1] = "WTLAKE";
  entry.approvedStrength = 0.0f;
  for (const float q : {0.0f, 0.15f, 0.3f, 1.0f}) {
    expect_eq(route2_water_strength(q), q, "Valid route2 dosage is preserved including zero");
  }
  expect_eq(route2_water_strength(1.0f, 0.3f), 0.3f,
            "Registry approval caps the global requested dosage");
  for (const float q : {-0.1f, 1.1f, std::numeric_limits<float>::infinity(),
                        std::numeric_limits<float>::quiet_NaN()}) {
    expect_eq(route2_water_strength(q), 0.0f, "Invalid dosage fails to neutral, not maximum");
  }
}

void test_config_shader_override_defaults() {
  iee::core::EngineConfig cfg{};
  expect_true(!cfg.enableWaterOverlayRoute2 && cfg.waterOverlayStrength == 0.0f,
              "Experimental water route defaults off and neutral");
  expect_true(!cfg.enableParallelWaterValidation, "Parallel water validation defaults off");
  expect_true(!cfg.dumpEngineShaders, "shader dump defaults off");
  expect_true(!cfg.enableDebugHotkeys, "hotkeys default off");
  expect_true(cfg.enableWaterEffect, "water effect defaults ON");
  expect_true(!cfg.shaderSuiteEnabled, "shader suite master defaults off");
  const auto& creatureHd = cfg.creatureHdShaderProfile;
  expect_true(!creatureHd.enabled, "CreatureHD profile defaults off");
  expect_true(creatureHd.colorSpace == iee::core::shader_suite::ColorSpace::Stored &&
                  creatureHd.sharpen == 0.0f && creatureHd.gamma == 1.0f &&
                  creatureHd.contrast == 1.0f && creatureHd.brightness == 0.0f &&
                  creatureHd.saturation == 1.0f && creatureHd.hueDegrees == 0.0f,
              "CreatureHD color controls default to a neutral transform");
  expect_true(creatureHd.outlineMode == iee::core::shader_suite::OutlineMode::Native &&
                  creatureHd.outlineSize == 2.0f &&
                  creatureHd.selectedOutlineSize == 3.5f,
              "CreatureHD outline controls use the frozen D6 defaults");
  const auto& fpSprite = cfg.fpSpriteShaderProfile;
  const auto& fpSelect = cfg.fpSelectShaderProfile;
  expect_true(!fpSprite.enabled && !fpSelect.enabled &&
                  fpSprite.filter == iee::core::shader_suite::Filter::Native &&
                  fpSelect.filter == iee::core::shader_suite::Filter::Native,
              "D7 sprite profiles default off with native filtering");
  expect_true(fpSprite.colorSpace == iee::core::shader_suite::ColorSpace::Stored &&
                  fpSelect.colorSpace == iee::core::shader_suite::ColorSpace::Stored &&
                  fpSprite.outlineMode == iee::core::shader_suite::OutlineMode::Native &&
                  fpSelect.outlineMode == iee::core::shader_suite::OutlineMode::Native &&
                  fpSprite.outlineSize == 2.0f && fpSelect.outlineSize == 2.0f,
              "D7 sprite profiles use contract-v1 neutral field defaults");
  expect_true(!cfg.sprite_shader_scope_enabled(),
              "D7 sprite draw routing defaults off without a profile");
  auto spriteScopeOnly = cfg;
  spriteScopeOnly.shaderSuiteEnabled = true;
  spriteScopeOnly.fpSpriteShaderProfile.enabled = true;
  expect_true(spriteScopeOnly.sprite_shader_scope_enabled() &&
                  !spriteScopeOnly.creature_sprite_upscale_enabled(),
              "D7 routing must activate independently of the HD catalog path");
  expect_true(!cfg.enableBamUiTextureProbe, "BAM/UI texture probe defaults off");
  expect_true(!cfg.enableItemIconX2, "item-icon x2 defaults off");
  expect_true(!cfg.enableAreaAnimationX4, "area-animation x4 registry defaults off");
  expect_true(!cfg.enableNativeOcclusionProbe, "native occlusion probe defaults off");
  expect_true(!cfg.enableNativeOcclusionBridge, "native occlusion bridge defaults off");
  expect_true(!cfg.enableCreatureSpriteUpscaleTest,
              "creature-sprite xN test defaults off");
  expect_true(!cfg.enableCreatureSpriteX2Test, "creature-sprite x2 test defaults off");
  expect_true(!cfg.enableCreatureSpriteLinearFiltering,
              "creature-sprite linear filtering defaults off");
  expect_true(cfg.creatureSpriteFilter == iee::core::CreatureSpriteFilterMode::Nearest,
              "creature-sprite filter defaults to the NEAREST QA baseline");
  expect_true(!cfg.creature_sprite_upscale_enabled(),
              "creature-sprite upscale helper defaults off");
  auto newKeyOnly = cfg;
  newKeyOnly.enableCreatureSpriteUpscaleTest = true;
  expect_true(newKeyOnly.creature_sprite_upscale_enabled(),
              "the xN activation key should enable creature-sprite upscaling");
  auto legacyKeyOnly = cfg;
  legacyKeyOnly.enableCreatureSpriteX2Test = true;
  expect_true(legacyKeyOnly.creature_sprite_upscale_enabled(),
              "the legacy x2 activation key should remain an upscale alias");
  expect_true(!cfg.enableBigLogoX4Test, "BIGLOGO x4 test defaults off");
  expect_true(!cfg.enableMainMenuX4Test, "main-menu x4 test defaults off");
  expect_true(!cfg.enableMenuX2Test, "complete menu x2 test defaults off");
  expect_true(!cfg.enablePerformanceLogging, "performance logs default off");
  expect_true(!cfg.enableTilePageDiagnostics, "tile-page diagnostics default off");
  expect_eq(cfg.mapAreaZoomMaxStepMs, std::uint32_t{0}, "map zoom step limit defaults off");
  expect_true(!cfg.enableMapAreaZoomCatchUp, "zoom catch-up defaults off");
  expect_true(!cfg.enableMapPagePrewarm, "map-page prewarm defaults off");
  expect_true(!cfg.enableMapPageOffframeProbe,
              "map-page off-frame probe defaults off");
  expect_true(!cfg.enableMapPageOffframeConsume,
              "map-page off-frame bounded consume defaults off");
  expect_eq(cfg.mapPagePrewarmPagesPerFrame, std::uint32_t{1},
            "map-page prewarm defaults to one page per step");
  expect_eq(cfg.mapPagePrewarmBudgetMs, 8.0f,
            "map-page prewarm uses a hardware-neutral time budget");
  expect_eq(cfg.mapPagePrewarmMaxPages, std::uint32_t{96},
            "map-page prewarm keeps 32 native PVR slots in reserve");
  expect_true(!cfg.wtpool_page_check_enabled(), "WTPOOL page checks default off");
  auto wtpoolTraceOnly = cfg;
  wtpoolTraceOnly.enableWtpoolTileTrace = true;
  expect_true(wtpoolTraceOnly.wtpool_page_check_enabled(),
              "WTPOOL page checks should run for the trace diagnostic");
  auto wtpoolBypassOnly = cfg;
  wtpoolBypassOnly.bypassWtpoolTileRenderHook = true;
  expect_true(wtpoolBypassOnly.wtpool_page_check_enabled(),
              "WTPOOL page checks should run for the bypass diagnostic");
}

void test_config_creature_sprite_filter_precedence() {
  using iee::core::CreatureSpriteFilterMode;
  const auto tempPath =
      std::filesystem::current_path() / "InfinityEngine-Enhancer-creature-filter-test.ini";
  const auto load = [&](std::string_view text,
                        iee::core::ConfigLoadDiagnostics* diagnostics = nullptr) {
    {
      std::ofstream out(tempPath, std::ios::trunc);
      out << text;
    }
    iee::core::EngineConfig cfg{};
    expect_true(iee::core::ConfigManager::load(tempPath, cfg, diagnostics),
                "creature-sprite filter fixture should load");
    return cfg;
  };

  const auto legacyLinear = load(
      "[Shaders]\nEnableCreatureSpriteLinearFiltering = true\n");
  expect_true(legacyLinear.creatureSpriteFilter == CreatureSpriteFilterMode::Linear,
              "legacy true selects LINEAR when the enum key is absent");

  const auto newKeyAfterLegacy = load(
      "[Shaders]\nEnableCreatureSpriteLinearFiltering = true\n"
      "CreatureSpriteFilter = Nearest\n");
  expect_true(newKeyAfterLegacy.creatureSpriteFilter == CreatureSpriteFilterMode::Nearest,
              "the enum key overrides legacy true when it appears last");

  const auto newKeyBeforeLegacy = load(
      "[Shaders]\ncreaturespritefilter = cAtMuLlRoM\n"
      "EnableCreatureSpriteLinearFiltering = true\n");
  expect_true(newKeyBeforeLegacy.creatureSpriteFilter == CreatureSpriteFilterMode::CatmullRom,
              "the case-insensitive enum key overrides legacy true regardless of order");

  iee::core::ConfigLoadDiagnostics invalidDiagnostics{};
  const auto invalid = load(
      "[Shaders]\nCreatureSpriteFilter = Lanczos\n"
      "EnableCreatureSpriteLinearFiltering = true\n",
      &invalidDiagnostics);
  expect_true(invalid.creatureSpriteFilter == CreatureSpriteFilterMode::Nearest,
              "an invalid enum value fails closed to NEAREST even when legacy is true");
  expect_eq(invalidDiagnostics.invalidValues, std::size_t{1},
            "an invalid creature-sprite filter value is diagnosed");

  std::error_code error;
  std::filesystem::remove(tempPath, error);
}

void test_config_creature_hd_shader_profile() {
  using iee::core::shader_suite::ColorSpace;
  using iee::core::shader_suite::OutlineMode;
  const auto tempPath =
      std::filesystem::current_path() / "InfinityEngine-Enhancer-creature-hd-test.ini";
  const auto load = [&](std::string_view text,
                        iee::core::ConfigLoadDiagnostics* diagnostics = nullptr) {
    {
      std::ofstream out(tempPath, std::ios::trunc);
      out << text;
    }
    iee::core::EngineConfig cfg{};
    expect_true(iee::core::ConfigManager::load(tempPath, cfg, diagnostics),
                "CreatureHD profile fixture should load");
    return cfg;
  };

  const auto configured = load(
      "[ShaderSuite.CreatureHD]\n"
      "Enabled = YES\n"
      "ColorSpace = srgblinear\n"
      "Sharpen = -0.25\n"
      "Gamma = 2.2\n"
      "Contrast = 1.4\n"
      "Brightness = -0.1\n"
      "Saturation = 0.75\n"
      "HueDegrees = 270\n"
      "OutlineMode = dShAdErS\n"
      "OutlineSize = 1.5\n"
      "SelectedOutlineSize = 4\n");
  const auto& profile = configured.creatureHdShaderProfile;
  expect_true(profile.enabled && profile.colorSpace == ColorSpace::SrgbLinear &&
                  profile.outlineMode == OutlineMode::Dshaders,
              "CreatureHD booleans and enums should parse case-insensitively");
  expect_true(profile.sharpen == -0.25f && profile.gamma == 2.2f &&
                  profile.contrast == 1.4f && profile.brightness == -0.1f &&
                  profile.saturation == 0.75f && profile.hueDegrees == 270.0f &&
                  profile.outlineSize == 1.5f &&
                  profile.selectedOutlineSize == 4.0f,
              "CreatureHD numeric controls should accept their documented ranges");

  iee::core::ConfigLoadDiagnostics diagnostics{};
  const auto invalid = load(
      "[ShaderSuite.CreatureHD]\n"
      "Enabled = perhaps\n"
      "ColorSpace = DisplayP3\n"
      "Sharpen = nan\n"
      "Sharpen = 1.01\n"
      "Gamma = inf\n"
      "Gamma = 0\n"
      "Contrast = -0.01\n"
      "Brightness = 1.01\n"
      "Saturation = 4.01\n"
      "HueDegrees = -360.01\n"
      "OutlineMode = Glow\n"
      "OutlineSize = -0.01\n"
      "SelectedOutlineSize = 4.01\n",
      &diagnostics);
  const auto& neutral = invalid.creatureHdShaderProfile;
  expect_true(!neutral.enabled && neutral.colorSpace == ColorSpace::Stored &&
                  neutral.sharpen == 0.0f && neutral.gamma == 1.0f &&
                  neutral.contrast == 1.0f && neutral.brightness == 0.0f &&
                  neutral.saturation == 1.0f && neutral.hueDegrees == 0.0f &&
                  neutral.outlineMode == OutlineMode::Native &&
                  neutral.outlineSize == 2.0f &&
                  neutral.selectedOutlineSize == 3.5f,
              "invalid CreatureHD values should fail closed to per-field neutral defaults");
  expect_eq(diagnostics.invalidValues, std::size_t{13},
            "every invalid CreatureHD value should be diagnosed");

  std::error_code error;
  std::filesystem::remove(tempPath, error);
}

void test_config_sprite_shader_profiles() {
  using iee::core::shader_suite::ColorSpace;
  using iee::core::shader_suite::Filter;
  using iee::core::shader_suite::OutlineMode;
  const auto tempPath =
      std::filesystem::current_path() / "InfinityEngine-Enhancer-sprite-profiles-test.ini";
  const auto load = [&](std::string_view text,
                        iee::core::ConfigLoadDiagnostics* diagnostics = nullptr) {
    {
      std::ofstream out(tempPath, std::ios::trunc);
      out << text;
    }
    iee::core::EngineConfig cfg{};
    expect_true(iee::core::ConfigManager::load(tempPath, cfg, diagnostics),
                "D7 sprite profile fixture should load");
    return cfg;
  };

  const auto configured = load(
      "[ShaderSuite.fpSprite]\n"
      "Enabled = on\nFilter = cAtMuLlRoM\nColorSpace = SRGBLinear\n"
      "Sharpen = -0.5\nGamma = 1.02\nContrast = 1.1\nBrightness = 0.05\n"
      "Saturation = 1.2\nHueDegrees = -5\nOutlineMode = Dshaders\nOutlineSize = 2\n"
      "[ShaderSuite.fpSELECT]\n"
      "Enabled = true\nFilter = Native\nColorSpace = Stored\n"
      "Sharpen = 0.25\nGamma = 1\nContrast = 1\nBrightness = 0\n"
      "Saturation = 1\nHueDegrees = 5\nOutlineMode = Dshaders\nOutlineSize = 3.5\n");
  const auto& sprite = configured.fpSpriteShaderProfile;
  const auto& selected = configured.fpSelectShaderProfile;
  expect_true(sprite.enabled && sprite.filter == Filter::CatmullRom &&
                  sprite.colorSpace == ColorSpace::SrgbLinear &&
                  sprite.sharpen == -0.5f && sprite.gamma == 1.02f &&
                  sprite.contrast == 1.1f && sprite.brightness == 0.05f &&
                  sprite.saturation == 1.2f && sprite.hueDegrees == -5.0f &&
                  sprite.outlineMode == OutlineMode::Dshaders &&
                  sprite.outlineSize == 2.0f,
              "fpSprite should parse every D7 control");
  expect_true(selected.enabled && selected.filter == Filter::Native &&
                  selected.colorSpace == ColorSpace::Stored &&
                  selected.sharpen == 0.25f && selected.hueDegrees == 5.0f &&
                  selected.outlineMode == OutlineMode::Dshaders &&
                  selected.outlineSize == 3.5f,
              "fpSELECT should keep an independent D7 profile");

  iee::core::ConfigLoadDiagnostics diagnostics{};
  const auto invalid = load(
      "[ShaderSuite.fpSELECT]\n"
      "Enabled = perhaps\nFilter = Lanczos\nColorSpace = DisplayP3\n"
      "OutlineMode = Glow\n",
      &diagnostics);
  const auto& neutral = invalid.fpSelectShaderProfile;
  expect_true(!neutral.enabled && neutral.filter == Filter::Native &&
                  neutral.colorSpace == ColorSpace::Stored &&
                  neutral.outlineMode == OutlineMode::Native &&
                  neutral.outlineSize == 2.0f,
              "invalid D7 values should fail closed to contract-v1 neutral fields");
  expect_eq(diagnostics.invalidValues, std::size_t{4},
            "every invalid D7 enum or boolean should be diagnosed");

  std::error_code error;
  std::filesystem::remove(tempPath, error);
}

void test_catmull_rom_reference_weights() {
  using iee::core::creature_sprite_filter::catmull_rom_weights;
  constexpr std::array phases{0.0, 0.125, 0.5, 0.875, 1.0};
  for (const double phase : phases) {
    const auto weights = catmull_rom_weights(phase);
    const double sum = weights[0] + weights[1] + weights[2] + weights[3];
    expect_near(sum, 1.0, 1.0e-12, "Catmull-Rom weights must sum to one");
    const auto mirror = catmull_rom_weights(1.0 - phase);
    for (std::size_t index = 0; index < weights.size(); ++index) {
      expect_near(weights[index], mirror[weights.size() - 1 - index], 1.0e-12,
                  "Catmull-Rom weights must be symmetric");
    }
  }

  const auto center = catmull_rom_weights(0.0);
  expect_near(center[0], 0.0, 0.0, "center phase excludes sample -1");
  expect_near(center[1], 1.0, 0.0, "center phase selects the base texel exactly");
  expect_near(center[2], 0.0, 0.0, "center phase excludes sample +1");
  expect_near(center[3], 0.0, 0.0, "center phase excludes sample +2");

  const auto half = catmull_rom_weights(0.5);
  expect_true(half[0] < 0.0 && half[3] < 0.0,
              "Catmull-Rom outer lobes must remain negative before final clamping");
}

void test_catmull_rom_premultiplied_reference() {
  using iee::core::creature_sprite_filter::SampleBlock;
  using iee::core::creature_sprite_filter::kAlphaEpsilon;
  using iee::core::creature_sprite_filter::reconstruct_premultiplied;
  SampleBlock samples{};
  samples[5] = {.r = 0.25, .g = 0.5, .b = 0.75, .a = 1.0};
  const auto center = reconstruct_premultiplied(samples, 0.0, 0.0);
  expect_near(center.r, 0.25, 0.0, "center reconstruction preserves red exactly");
  expect_near(center.g, 0.5, 0.0, "center reconstruction preserves green exactly");
  expect_near(center.b, 0.75, 0.0, "center reconstruction preserves blue exactly");
  expect_near(center.a, 1.0, 0.0, "center reconstruction preserves alpha exactly");

  samples.fill({.r = 0.2, .g = 0.4, .b = 0.8, .a = 0.25});
  const auto constant = reconstruct_premultiplied(samples, 0.375, 0.625);
  expect_near(constant.r, 0.2, 1.0e-12, "constant partial-alpha red is invariant");
  expect_near(constant.g, 0.4, 1.0e-12, "constant partial-alpha green is invariant");
  expect_near(constant.b, 0.8, 1.0e-12, "constant partial-alpha blue is invariant");
  expect_near(constant.a, 0.25, 1.0e-12, "constant partial alpha is invariant");

  const double nan = std::numeric_limits<double>::quiet_NaN();
  samples.fill({.r = 100.0, .g = -100.0, .b = nan, .a = 0.0});
  const auto hidden = reconstruct_premultiplied(samples, 0.5, 0.5);
  expect_true(hidden.r == 0.0 && hidden.g == 0.0 && hidden.b == 0.0 && hidden.a == 0.0,
              "RGB hidden below zero alpha must not affect reconstruction");

  samples.fill({.r = 1.0, .g = 0.5, .b = 0.25, .a = kAlphaEpsilon * 0.5});
  const auto tiny = reconstruct_premultiplied(samples, 0.25, 0.75);
  expect_true(tiny.r == 0.0 && tiny.g == 0.0 && tiny.b == 0.0 && tiny.a == 0.0,
              "alpha at or below epsilon must produce transparent black");

  for (std::size_t index = 0; index < samples.size(); ++index) {
    const double value = (index % 2 == 0) ? 1.0 : 0.0;
    samples[index] = {.r = value, .g = 1.0 - value, .b = value, .a = value};
  }
  for (const double phaseX : {0.0, 0.25, 0.5, 0.75, 1.0}) {
    for (const double phaseY : {0.0, 0.25, 0.5, 0.75, 1.0}) {
      const auto result = reconstruct_premultiplied(samples, phaseX, phaseY);
      expect_true(std::isfinite(result.r) && std::isfinite(result.g) &&
                      std::isfinite(result.b) && std::isfinite(result.a),
                  "impulse reconstruction must remain finite");
      expect_true(result.r >= 0.0 && result.r <= 1.0 && result.g >= 0.0 &&
                      result.g <= 1.0 && result.b >= 0.0 && result.b <= 1.0 &&
                      result.a >= 0.0 && result.a <= 1.0,
                  "impulse reconstruction must remain bounded after final clamping");
    }
  }

  const auto invalidPhase = reconstruct_premultiplied(samples, nan, 0.5);
  expect_true(invalidPhase.r == 0.0 && invalidPhase.g == 0.0 &&
                  invalidPhase.b == 0.0 && invalidPhase.a == 0.0,
              "a non-finite phase must fail closed to transparent black");
}

void test_catmull_rom_shader_formula_matches_cpu_reference() {
  using iee::core::creature_sprite_filter::Rgba;
  using iee::core::creature_sprite_filter::SampleBlock;
  using iee::core::creature_sprite_filter::kAlphaEpsilon;
  using iee::core::creature_sprite_filter::reconstruct_premultiplied;

  const auto shaderWeights = [](float phase) {
    const float phase2 = phase * phase;
    const float phase3 = phase2 * phase;
    return std::array{
        -0.5f * phase3 + phase2 - 0.5f * phase,
        1.5f * phase3 - 2.5f * phase2 + 1.0f,
        -1.5f * phase3 + 2.0f * phase2 + 0.5f * phase,
        0.5f * phase3 - 0.5f * phase2,
    };
  };
  const auto shaderFormula = [&](const SampleBlock& samples, float phaseX,
                                 float phaseY) {
    const auto weightsX = shaderWeights(phaseX);
    const auto weightsY = shaderWeights(phaseY);
    float alphaRaw = 0.0f;
    std::array<float, 3> premultipliedRaw{};
    for (std::size_t y = 0; y < 4; ++y) {
      for (std::size_t x = 0; x < 4; ++x) {
        const auto& sample = samples[y * 4 + x];
        const float weight = weightsX[x] * weightsY[y];
        const float alpha = std::clamp(static_cast<float>(sample.a), 0.0f, 1.0f);
        alphaRaw += weight * alpha;
        premultipliedRaw[0] += weight * static_cast<float>(sample.r) * alpha;
        premultipliedRaw[1] += weight * static_cast<float>(sample.g) * alpha;
        premultipliedRaw[2] += weight * static_cast<float>(sample.b) * alpha;
      }
    }
    const float alpha = std::clamp(alphaRaw, 0.0f, 1.0f);
    if (alpha <= static_cast<float>(kAlphaEpsilon)) return Rgba{};
    return Rgba{
        .r = std::clamp(premultipliedRaw[0], 0.0f, alpha) / alpha,
        .g = std::clamp(premultipliedRaw[1], 0.0f, alpha) / alpha,
        .b = std::clamp(premultipliedRaw[2], 0.0f, alpha) / alpha,
        .a = alpha,
    };
  };

  SampleBlock samples{};
  for (std::size_t index = 0; index < samples.size(); ++index) {
    const double alpha = static_cast<double>((index * 5) % 11) / 10.0;
    samples[index] = {
        .r = static_cast<double>((index * 3) % 13) / 12.0,
        .g = static_cast<double>((index * 7) % 17) / 16.0,
        .b = index % 4 == 0 ? 4.0 : static_cast<double>((index * 11) % 19) / 18.0,
        .a = index % 4 == 0 ? 0.0 : alpha,
    };
  }

  for (const float phaseX : {0.0f, 0.125f, 0.5f, 0.875f}) {
    for (const float phaseY : {0.0f, 0.25f, 0.625f, 0.9375f}) {
      const auto cpu = reconstruct_premultiplied(samples, phaseX, phaseY);
      const auto shader = shaderFormula(samples, phaseX, phaseY);
      expect_near(shader.r, cpu.r, 2.0e-6,
                  "D5 float shader formula should match CPU red reference");
      expect_near(shader.g, cpu.g, 2.0e-6,
                  "D5 float shader formula should match CPU green reference");
      expect_near(shader.b, cpu.b, 2.0e-6,
                  "D5 float shader formula should match CPU blue reference");
      expect_near(shader.a, cpu.a, 2.0e-6,
                  "D5 float shader formula should match CPU alpha reference");
    }
  }
}

void test_shader_suite_creature_hd_math() {
  using iee::core::creature_sprite_filter::Rgba;
  using iee::core::shader_suite::ColorSpace;
  using iee::core::shader_suite_math::apply_color_adjustments;
  using iee::core::shader_suite_math::apply_outline;
  using iee::core::shader_suite_math::apply_sharpen;
  using iee::core::shader_suite_math::gaussian_weights;
  using iee::core::shader_suite_math::linear_to_srgb;
  using iee::core::shader_suite_math::srgb_to_linear;
  using iee::core::shader_suite_math::to_working_space;

  for (const double phase : {0.0, 0.125, 0.5, 0.875, 1.0}) {
    const auto weights = gaussian_weights(phase);
    expect_near(weights[0] + weights[1] + weights[2] + weights[3], 1.0,
                1.0e-12, "D6 Gaussian weights must sum to one");
    const auto mirror = gaussian_weights(1.0 - phase);
    for (std::size_t index = 0; index < weights.size(); ++index) {
      expect_near(weights[index], mirror[weights.size() - 1 - index],
                  1.0e-10, "D6 Gaussian weights must remain phase-symmetric");
    }
  }

  for (const double encoded : {0.0, 0.01, 0.25, 0.5, 0.75, 1.0}) {
    expect_near(linear_to_srgb(srgb_to_linear(encoded)), encoded, 2.0e-8,
                "D6 sRGB decode/encode should round-trip display values");
  }

  const double nan = std::numeric_limits<double>::quiet_NaN();
  const auto hidden = to_working_space(
      Rgba{.r = nan, .g = 100.0, .b = -100.0, .a = 0.0},
      ColorSpace::SrgbLinear);
  expect_true(hidden.r == 0.0 && hidden.g == 0.0 && hidden.b == 0.0 &&
                  hidden.a == 0.0,
              "D6 working-space decode should neutralize RGB hidden by zero alpha");

  const auto softened = apply_sharpen(
      Rgba{.r = 0.9, .g = 0.7, .b = 0.5, .a = 0.4},
      {.r = 0.2, .g = 0.3, .b = 0.4}, -1.0);
  expect_true(softened.r == 0.2 && softened.g == 0.3 && softened.b == 0.4 &&
                  softened.a == 0.4,
              "D6 sharpen -1 should select the Gaussian RGB without changing alpha");

  iee::core::shader_suite_math::OutlineAlphaBlock outlineAlpha{};
  outlineAlpha[2 * 6 + 2] = 1.0;
  const Rgba translucent{.r = 0.8, .g = 0.4, .b = 0.2, .a = 0.25};
  const auto outlineDisabled = apply_outline(
      translucent, {.r = 0.0, .g = 0.0, .b = 0.0}, outlineAlpha,
      0.5, 0.5, 0.0);
  expect_true(outlineDisabled.r == translucent.r &&
                  outlineDisabled.g == translucent.g &&
                  outlineDisabled.b == translucent.b &&
                  outlineDisabled.a == translucent.a,
              "D6 zero outline size should preserve the source exactly");
  const auto outlined = apply_outline(
      translucent, {.r = 0.0, .g = 0.0, .b = 0.0}, outlineAlpha,
      0.5, 0.5, 2.0);
  expect_true(std::isfinite(outlined.r) && std::isfinite(outlined.g) &&
                  std::isfinite(outlined.b) && outlined.a >= translucent.a &&
                  outlined.a <= 1.0,
              "D6 outline reference should remain finite and preserve/increase coverage");
  const auto invisibleOutline = apply_outline(
      Rgba{}, {.r = 1.0, .g = 0.0, .b = 0.0}, outlineAlpha,
      0.5, 0.5, 2.0, 0.0);
  expect_true(invisibleOutline.r == 0.0 && invisibleOutline.g == 0.0 &&
                  invisibleOutline.b == 0.0 && invisibleOutline.a == 0.0,
              "D6 zero draw opacity should suppress an otherwise visible outline");
  const auto emptyOutline = apply_outline(
      Rgba{}, {.r = 1.0, .g = 0.0, .b = 0.0}, {}, 0.5, 0.5, 2.0);
  expect_true(emptyOutline.r == 0.0 && emptyOutline.g == 0.0 &&
                  emptyOutline.b == 0.0 && emptyOutline.a == 0.0,
              "D6 empty outline neighborhood should remain transparent black");

  iee::core::shader_suite::CreatureHdProfile neutral{};
  const Rgba original{.r = 0.2, .g = 0.4, .b = 0.8, .a = 0.6};
  const auto unchanged = apply_color_adjustments(original, neutral);
  expect_near(unchanged.r, original.r, 1.0e-12,
              "D6 neutral color profile should preserve red");
  expect_near(unchanged.g, original.g, 1.0e-12,
              "D6 neutral color profile should preserve green");
  expect_near(unchanged.b, original.b, 1.0e-12,
              "D6 neutral color profile should preserve blue");
  expect_near(unchanged.a, original.a, 0.0,
              "D6 color controls should never modify alpha");

  auto grayscale = neutral;
  grayscale.saturation = 0.0f;
  const auto gray = apply_color_adjustments(original, grayscale);
  expect_near(gray.r, gray.g, 1.0e-12,
              "D6 zero saturation should produce equal red and green");
  expect_near(gray.g, gray.b, 1.0e-12,
              "D6 zero saturation should produce equal green and blue");

  auto fullHueCycle = neutral;
  fullHueCycle.hueDegrees = 360.0f;
  const auto cycled = apply_color_adjustments(original, fullHueCycle);
  expect_near(cycled.r, original.r, 1.0e-12,
              "D6 full hue cycle should preserve red exactly");
  expect_near(cycled.g, original.g, 1.0e-12,
              "D6 full hue cycle should preserve green exactly");
  expect_near(cycled.b, original.b, 1.0e-12,
              "D6 full hue cycle should preserve blue exactly");

  auto extreme = neutral;
  extreme.gamma = 4.0f;
  extreme.contrast = 4.0f;
  extreme.brightness = -1.0f;
  extreme.saturation = 4.0f;
  extreme.hueDegrees = -360.0f;
  const auto bounded = apply_color_adjustments(original, extreme);
  expect_true(std::isfinite(bounded.r) && std::isfinite(bounded.g) &&
                  std::isfinite(bounded.b) && std::isfinite(bounded.a),
              "D6 safe power path should remain finite at contract extremes");
}

void test_shader_suite_creature_hd_routing() {
  using iee::core::shader_suite::ColorSpace;
  using iee::core::shader_suite::CreatureHdProfile;
  using iee::core::shader_suite::OutlineMode;
  using iee::shader_suite::CreatureFragment;
  using iee::shader_suite::classify_creature_fragment;
  using iee::shader_suite::resolve_creature_hd_draw_style;

  CreatureHdProfile profile{};
  profile.enabled = true;
  profile.colorSpace = ColorSpace::SrgbLinear;
  profile.sharpen = 0.4f;
  profile.outlineMode = OutlineMode::Dshaders;
  profile.outlineSize = 1.5f;
  profile.selectedOutlineSize = 3.0f;

  expect_true(classify_creature_fragment("fpDraw") == CreatureFragment::Draw &&
                  classify_creature_fragment("fpSprite") == CreatureFragment::Sprite &&
                  classify_creature_fragment("fpSELECT") == CreatureFragment::Select &&
                  classify_creature_fragment("fpTone") == CreatureFragment::Unsupported,
              "D6 should classify only the three frozen creature contracts");
  expect_true(!resolve_creature_hd_draw_style(
                   false, profile, true, 2, CreatureFragment::Draw).active &&
                  !resolve_creature_hd_draw_style(
                       true, profile, false, 2, CreatureFragment::Draw).active,
              "D6 style should require both the master gate and catalog ownership");
  expect_true(!resolve_creature_hd_draw_style(
                   true, profile, true, 2, CreatureFragment::Unsupported).active &&
                  !resolve_creature_hd_draw_style(
                       true, profile, true, 1, CreatureFragment::Draw).active,
              "D6 should not activate the future D7/global shader paths");

  const auto draw = resolve_creature_hd_draw_style(
      true, profile, true, 2, CreatureFragment::Draw);
  expect_true(draw.active && draw.colorSpace == 1.0f && draw.sharpen == 0.4f &&
                  draw.outlineMode == 1.0f && draw.outlineSize == 1.5f &&
                  draw.textureScale == 2.0f,
              "D6 fpDraw style should expose the active CreatureHD controls");
  const auto sprite = resolve_creature_hd_draw_style(
      true, profile, true, 4, CreatureFragment::Sprite);
  expect_true(sprite.active && sprite.outlineSize == 1.5f &&
                  sprite.textureScale == 4.0f,
              "D6 should retain the dedicated fpSprite creature contract");
  const auto selected = resolve_creature_hd_draw_style(
      true, profile, true, 2, CreatureFragment::Select);
  expect_true(selected.active && selected.outlineSize == 3.0f,
              "D6 fpSELECT should use the selected-outline size independently");

  profile.gamma = 0.0f;
  expect_true(!resolve_creature_hd_draw_style(
                   true, profile, true, 2, CreatureFragment::Draw).active,
              "an invalid runtime profile should fail closed");
  profile.gamma = 1.0f;
  profile.colorSpace = static_cast<ColorSpace>(255);
  expect_true(!resolve_creature_hd_draw_style(
                   true, profile, true, 2, CreatureFragment::Draw).active,
              "an invalid runtime profile enum should fail closed");
}

void test_shader_suite_sprite_scope_routing() {
  using iee::core::shader_suite::ColorSpace;
  using iee::core::shader_suite::CreatureHdProfile;
  using iee::core::shader_suite::Filter;
  using iee::core::shader_suite::OutlineMode;
  using iee::core::shader_suite::SpriteProfile;
  using iee::shader_suite::CreatureFragment;
  using iee::shader_suite::ProfileSource;
  using iee::shader_suite::SpriteScopeOwner;
  using iee::shader_suite::resolve_draw_profile;
  using iee::shader_suite::resolve_x1_sampler_plan;
  using iee::shader_suite::should_route_x1_to_fp_sprite;

  CreatureHdProfile hd{};
  hd.enabled = true;
  hd.sharpen = -0.35f;
  hd.outlineMode = OutlineMode::Native;
  hd.selectedOutlineSize = 3.5f;
  SpriteProfile sprite{};
  sprite.enabled = true;
  sprite.filter = Filter::CatmullRom;
  sprite.colorSpace = ColorSpace::SrgbLinear;
  sprite.sharpen = 0.25f;
  sprite.outlineMode = OutlineMode::Dshaders;
  sprite.outlineSize = 2.0f;
  SpriteProfile selected = sprite;
  selected.outlineSize = 3.5f;

  expect_true(resolve_draw_profile(
                  false, hd, sprite, selected, true, false, 1,
                  CreatureFragment::Sprite).source == ProfileSource::None,
              "D7 profiles should require the suite master");
  expect_true(resolve_draw_profile(
                  true, hd, sprite, selected, true, false, 1,
                  CreatureFragment::Draw).source == ProfileSource::None,
              "D7 must preserve fpDraw as a creature-HD-only route");
  expect_true(resolve_draw_profile(
                  true, hd, sprite, selected, false, false, 1,
                  CreatureFragment::Sprite).source == ProfileSource::None,
              "D7 should fail closed without the versioned sprite-scope shader contract");

  const auto x1Sprite = resolve_draw_profile(
      true, hd, sprite, selected, true, false, 1, CreatureFragment::Sprite);
  expect_true(x1Sprite.source == ProfileSource::FpSprite && x1Sprite.style.active &&
                  x1Sprite.filter == Filter::CatmullRom &&
                  x1Sprite.style.colorSpace == 1.0f &&
                  x1Sprite.style.sharpen == 0.25f &&
                  x1Sprite.style.outlineSize == 2.0f &&
                  x1Sprite.style.textureScale == 1.0f,
              "D7 fpSprite should style and filter non-HD x1 sprite draws");
  const auto x1Selected = resolve_draw_profile(
      true, hd, sprite, selected, true, false, 1, CreatureFragment::Select);
  expect_true(x1Selected.source == ProfileSource::FpSelect &&
                  x1Selected.filter == Filter::CatmullRom &&
                  x1Selected.style.outlineSize == 3.5f,
              "D7 fpSELECT should keep its independent selected-sprite values");

  const auto nearestPlan =
      resolve_x1_sampler_plan(Filter::CatmullRom, true, false, true, true);
  const auto linearPlan =
      resolve_x1_sampler_plan(Filter::CatmullRom, true, false, false, false);
  const auto mixedPlan =
      resolve_x1_sampler_plan(Filter::CatmullRom, true, false, true, false);
  expect_true(nearestPlan.catmullRomActive && !nearestPlan.overrideMinFilter &&
                  !nearestPlan.overrideMagFilter && linearPlan.catmullRomActive &&
                  linearPlan.overrideMinFilter && linearPlan.overrideMagFilter &&
                  mixedPlan.catmullRomActive && !mixedPlan.overrideMinFilter &&
                  mixedPlan.overrideMagFilter,
              "D7 x1 Catmull-Rom should override only non-NEAREST sampler axes");
  expect_true(!resolve_x1_sampler_plan(Filter::Native, true, false, false, false)
                   .catmullRomActive &&
                  !resolve_x1_sampler_plan(Filter::CatmullRom, false, false, false,
                                           false)
                       .catmullRomActive &&
                  !resolve_x1_sampler_plan(Filter::CatmullRom, true, true, false,
                                           false)
                       .catmullRomActive,
              "D7 sampler overrides must exclude native, inactive, and catalog-owned draws");

  const auto ownedSelected = resolve_draw_profile(
      true, hd, sprite, selected, true, true, 2, CreatureFragment::Select);
  expect_true(ownedSelected.source == ProfileSource::CreatureHd &&
                  ownedSelected.style.sharpen == -0.35f &&
                  ownedSelected.style.outlineSize == 3.5f &&
                  ownedSelected.filter == Filter::Native,
              "CreatureHD must win in one block over fpSELECT on owned HD textures");

  hd.enabled = false;
  const auto ownedFallback = resolve_draw_profile(
      true, hd, sprite, selected, true, true, 4, CreatureFragment::Sprite);
  expect_true(ownedFallback.source == ProfileSource::FpSprite &&
                  ownedFallback.style.textureScale == 4.0f &&
                  ownedFallback.filter == Filter::Native,
              "an HD style fallback may not supply a second per-shader filter");

  hd.enabled = true;
  hd.gamma = 0.0f;
  expect_true(resolve_draw_profile(
                  true, hd, sprite, selected, true, true, 2,
                  CreatureFragment::Sprite).source == ProfileSource::None,
              "an invalid enabled CreatureHD profile must fail closed without falling through");

  expect_true(should_route_x1_to_fp_sprite(
                  true, sprite, SpriteScopeOwner::Creature, false, false, 0, true) &&
                  should_route_x1_to_fp_sprite(
                      true, sprite, SpriteScopeOwner::GroundItem, false, false, 0, true),
              "D7 should queue fpSprite for proven x1 creature and ground-item owners");
  expect_true(!should_route_x1_to_fp_sprite(
                  false, sprite, SpriteScopeOwner::Creature, false, false, 0, true) &&
                  !should_route_x1_to_fp_sprite(
                      true, sprite, SpriteScopeOwner::None, false, false, 0, true) &&
                  !should_route_x1_to_fp_sprite(
                      true, sprite, SpriteScopeOwner::Creature, true, false, 0, true) &&
                  !should_route_x1_to_fp_sprite(
                      true, sprite, SpriteScopeOwner::Creature, false, true, 0, true) &&
                  !should_route_x1_to_fp_sprite(
                      true, sprite, SpriteScopeOwner::Creature, false, false, 1, true) &&
                  !should_route_x1_to_fp_sprite(
                      true, sprite, SpriteScopeOwner::Creature, false, false, 7, true) &&
                  !should_route_x1_to_fp_sprite(
                      true, sprite, SpriteScopeOwner::Creature, false, false, 0, false),
              "D7 queue routing must preserve disabled, unowned, HD, replaced, toned, "
              "selected, and uncontracted draws");
  sprite.enabled = false;
  expect_true(!should_route_x1_to_fp_sprite(
                  true, sprite, SpriteScopeOwner::Creature, false, false, 0, true),
              "D7 queue routing must require the fpSprite profile itself");
}

void test_creature_sprite_filter_texture_registry() {
  using iee::core::CreatureSpriteFilterMode;
  using namespace iee::creature_sprite_filter;

  expect_true(is_routing_fragment("fpDraw") &&
                  is_routing_fragment("fpSprite") &&
                  is_routing_fragment("fpSELECT"),
              "observed and dedicated creature draw fragments must support D4 routing");
  expect_true(!is_routing_fragment("fpTone") &&
                  !is_routing_fragment("fpSEAM") &&
                  !is_routing_fragment(""),
              "unrelated fragment programs must remain outside D4 routing");

  constexpr std::uintptr_t contextA = 0x1111;
  constexpr std::uintptr_t contextB = 0x2222;
  TextureRegistry registry(3);
  registry.configure(CreatureSpriteFilterMode::CatmullRom);
  const auto generationA = registry.observe_context(contextA);
  expect_true(generationA != 0, "D4 registry should assign a context generation");
  expect_true(registry.publish(contextA, 41, 128, 96, 2,
                               TextureProvenance::Frame, false),
              "validated creature frame upload should be registered");

  const auto frame = registry.find(contextA, 41);
  expect_true(frame.has_value(), "registered creature frame should be found");
  if (frame) {
    expect_eq(frame->contextGeneration, generationA,
              "texture identity should retain the current context generation");
    expect_true(frame->expectedSampler == Sampler::Nearest,
                "Catmull-Rom source backing should require NEAREST");
    expect_true(!frame->masked && frame->scale == 2,
                "source metadata should retain scale and unmasked provenance");
  }

  const DrawObservation hdDraw{
      .contextIdentity = contextA,
      .glName = 41,
      .physicalWidth = 128,
      .physicalHeight = 96,
      .sampler = Sampler::Nearest,
      .routingProgram = true,
      .uniformsAvailable = true,
  };
  const auto active = registry.decide(hdDraw);
  expect_true(active.owner && active.filterActive && active.mode == 2.0f,
              "registered HD draw should select the Catmull-Rom route");
  expect_eq(active.scale, 2,
            "D6 style routing should retain the catalog physical scale");
  expect_near(active.texelWidth, 1.0 / 128.0, 1.0e-9,
              "D4 route should use the inverse physical width");
  expect_near(active.texelHeight, 1.0 / 96.0, 1.0e-9,
              "D4 route should use the inverse physical height");

  auto witness = hdDraw;
  witness.glName = 99;
  expect_true(!registry.decide(witness).owner,
              "unregistered x1/effect witness must remain neutral");
  witness.glName = 41;
  witness.routingProgram = false;
  expect_true(
      !registry.decide(witness).owner,
      "program without the routing contract must remain neutral even with an HD texture bound");
  witness.routingProgram = true;
  witness.sampler = Sampler::Linear;
  expect_true(!registry.decide(witness).owner,
              "sampler drift must fail closed");
  expect_true(registry.decide(hdDraw).owner,
              "same-program HD to witness to HD switching must re-evaluate uTex");

  expect_true(registry.transfer_masked(contextA, 41, 42),
              "masked output should inherit registered creature provenance");
  const auto masked = registry.find(contextA, 42);
  expect_true(masked && masked->masked &&
                  masked->provenance == TextureProvenance::Masked &&
                  masked->expectedSampler == Sampler::Nearest,
              "Catmull-Rom masked output should be registered with NEAREST");
  expect_true(!registry.transfer_masked(contextA, 77, 43),
              "out-of-scope occlusion input must not mark its output");

  const auto oldContentGeneration = frame ? frame->contentGeneration : 0;
  registry.forget(contextA, 41);
  expect_true(!registry.decide(hdDraw).owner,
              "actual storage deletion/redefinition should remove ownership");
  expect_true(registry.publish(contextA, 41, 128, 96, 2,
                               TextureProvenance::CharacterComposite, false),
              "a validated replacement may reuse the GL name");
  const auto reused = registry.find(contextA, 41);
  expect_true(reused && reused->contentGeneration != oldContentGeneration,
              "GL name reuse should receive a new content generation");

  const auto generationB = registry.observe_context(contextB);
  expect_true(generationB != generationA && !registry.find(contextB, 41),
              "context replacement should invalidate every prior texture name");

  TextureRegistry bounded(1);
  bounded.configure(CreatureSpriteFilterMode::Nearest);
  expect_true(bounded.publish(contextA, 1, 64, 64, 2,
                              TextureProvenance::Frame, false),
              "bounded registry should accept its first entry");
  expect_true(!bounded.publish(contextA, 2, 64, 64, 2,
                               TextureProvenance::Frame, false) &&
                  bounded.state().capacityExceeded,
              "capacity overflow should reject unproved textures without eviction");
  bounded.forget(contextA, 1);
  expect_true(bounded.publish(contextA, 3, 64, 64, 2,
                              TextureProvenance::Frame, false) &&
                  bounded.transfer_masked(contextA, 3, 4) == false,
              "masked propagation should also respect the fixed capacity");

  TextureRegistry baseline(2);
  baseline.configure(CreatureSpriteFilterMode::Nearest);
  expect_true(baseline.publish(contextA, 10, 64, 64, 2,
                               TextureProvenance::Frame, false) &&
                  baseline.transfer_masked(contextA, 10, 11),
              "baseline masked output should inherit creature provenance");
  const auto baselineMask = baseline.find(contextA, 11);
  expect_true(baselineMask && baselineMask->expectedSampler == Sampler::Linear,
              "Nearest/Linear modes should preserve the historical LINEAR mask sampler");

  TextureRegistry linear(1);
  linear.configure(CreatureSpriteFilterMode::Linear);
  expect_true(linear.publish(contextA, 20, 64, 64, 2,
                             TextureProvenance::Frame, false),
              "Linear source backing should be registrable");
  auto linearDraw = hdDraw;
  linearDraw.glName = 20;
  linearDraw.physicalWidth = 64;
  linearDraw.physicalHeight = 64;
  linearDraw.sampler = Sampler::Linear;
  const auto linearDecision = linear.decide(linearDraw);
  expect_true(linearDecision.owner && !linearDecision.filterActive &&
                  linearDecision.mode == 1.0f,
              "Linear A/B mode should route metadata without enabling Catmull-Rom");

  TextureRegistry characterSdf(2);
  characterSdf.configure(CreatureSpriteFilterMode::CatmullRom);
  expect_true(characterSdf.publish(contextA, 21, 64, 64, 2,
                  TextureProvenance::CharacterComposite, false, 0x6110, 0, false, 2),
              "Character SDF should register its native shadow128 contract");
  const auto sdfMetadata = characterSdf.find(contextA, 21);
  expect_true(sdfMetadata && sdfMetadata->sdfEncoded == 2,
              "Character SDF routing must retain mode2 rather than bool mode1");
  expect_true(!characterSdf.publish(contextA, 22, 64, 64, 2,
                  TextureProvenance::Frame, false, 0x6110, 0, false, 3),
              "Unknown SDF encoding must fail closed");
}

void test_native_occlusion_probe_correlation() {
  using iee::core::NativeOcclusionCall;
  using iee::core::NativeOcclusionCorrelation;
  using iee::core::NativeOcclusionDraw;
  using iee::core::NativeOcclusionOwner;
  using iee::core::NativeOcclusionReplacement;
  using iee::core::NativeOcclusionSampleGate;

  const NativeOcclusionDraw draw{
      .x = 320,
      .y = 240,
      .logicalWidth = 160,
      .logicalHeight = 120,
      .flags = 0x20000,
      .nativeTextureId = 17,
      .replacement = NativeOcclusionReplacement::AreaRegistry,
  };
  NativeOcclusionCorrelation inactive{NativeOcclusionOwner::None, 0x1000, 0x414D30393030};
  expect_true(!inactive.correlate_draw(draw).has_value(),
              "An inactive owner must not emit an occlusion sample");

  NativeOcclusionCorrelation noClipping{NativeOcclusionOwner::AreaAnimation, 0x1000,
                                        0x414D30393030};
  const auto absent = noClipping.correlate_draw(draw);
  expect_true(absent.has_value() && !absent->clipping_seen(),
              "A replaced draw without a native clipping call must be reported explicitly");

  NativeOcclusionCorrelation correlated{NativeOcclusionOwner::AreaAnimation, 0x1000,
                                        0x414D30393030};
  correlated.record_clipping(NativeOcclusionCall{
      .infinity = 0x1400,
      .x = 300,
      .y = 200,
      .referenceZ = -32,
      .fxRect = 0x2000,
      .clipRect = 0x3000,
      .dither = 1,
      .flags = 0x20000,
      .result = 1,
  });
  correlated.record_clipping(NativeOcclusionCall{
      .infinity = 0x1400,
      .x = 301,
      .y = 201,
      .referenceZ = -33,
      .fxRect = 0x2008,
      .clipRect = 0x3008,
      .dither = 0,
      .flags = 0x40000,
      .result = 1,
  });
  const auto sample = correlated.correlate_draw(draw);
  expect_true(sample.has_value() && sample->clipping_seen(),
              "A native clipping call should correlate with the final replacement draw");
  if (sample) {
    expect_eq(sample->clippingCallCount, std::uint32_t{2},
              "The correlation should retain every native clipping call in the owner scope");
    expect_eq(sample->successfulClippingCallCount, std::uint32_t{2},
              "The correlation should distinguish successful native clipping calls");
    expect_eq(sample->lastClippingCall.x, 301,
              "The correlation should retain metadata from the last native clipping call");
    expect_eq(sample->draw.nativeTextureId, 17,
              "The probe should retain the native texture displaced by xN binding");

    NativeOcclusionSampleGate gate;
    expect_true(gate.accept(*sample), "The first equivalent probe sample should be logged");
    expect_true(!gate.accept(*sample), "An equivalent repeated frame should be deduplicated");
    expect_eq(gate.size(), std::size_t{1},
              "Probe deduplication should retain one compact key per equivalent sample");
    gate.clear();
    expect_eq(gate.size(), std::size_t{0}, "Clearing the probe gate should release all keys");
    for (std::size_t index = 0; index < NativeOcclusionSampleGate::kCapacity; ++index) {
      auto unique = *sample;
      unique.ownerKey = static_cast<std::uintptr_t>(index + 1);
      expect_true(gate.accept(unique), "Each distinct sample should fit below the fixed cap");
    }
    auto overflow = *sample;
    overflow.ownerKey = NativeOcclusionSampleGate::kCapacity + 1;
    expect_true(!gate.accept(overflow), "The probe sample store must reject entries above its cap");
    expect_eq(gate.size(), NativeOcclusionSampleGate::kCapacity,
              "The probe sample store must remain fixed at its documented cap");
  }
}

void test_native_occlusion_mask_capture() {
  using iee::core::NativeFxSurfaceView;
  using iee::core::NativeOcclusionMaskCapture;

  // Two visible pixels per row plus one untouched pitch pixel.
  std::array<std::uint32_t, 6> pixels{{
      0xFF102030u, 0x80102030u, 0xAA000000u,
      0x00102030u, 0x40102030u, 0xBB000000u,
  }};
  const NativeFxSurfaceView surface{
      .pixels = reinterpret_cast<const std::byte*>(pixels.data()),
      .pitchBytes = 12,
      .width = 2,
      .height = 2,
  };
  NativeOcclusionMaskCapture capture;
  expect_true(capture.begin_call(surface),
              "Phase1 should snapshot a bounded readable FX surface before clipping");
  pixels[0] = 0x00000000u;
  pixels[1] = 0x40102030u;
  pixels[4] = 0x4F000000u;
  capture.finish_call(surface, 1);

  std::vector<std::uint8_t> transfer;
  bool changed = false;
  expect_true(capture.build_transfer(2, 2, transfer, changed) && changed,
              "A successful native pixel change should produce a visibility transfer");
  expect_eq(transfer.size(), std::size_t{16},
            "The phase1 transfer should contain one RGBA texel per logical FX pixel");
  if (transfer.size() == 16) {
    expect_eq(transfer[0], std::uint8_t{0},
              "The native complete-pixel clear should become zero visibility");
    expect_eq(transfer[4], std::uint8_t{128},
              "A native half-alpha dither should retain half visibility");
    expect_eq(transfer[8], std::uint8_t{255},
              "A transparent source pixel must not invent an occlusion factor");
    expect_eq(transfer[10], std::uint8_t{255},
              "An x1-transparent cell next to a complete clear should carry the xN edge clear");
    expect_eq(transfer[13], std::uint8_t{0x4F},
              "The native fixed-black dither kernel should retain its exact alpha");
  }
  expect_true(!capture.build_transfer(3, 2, transfer, changed),
              "A final texture geometry mismatch must fail closed");

  NativeOcclusionMaskCapture unsuccessful;
  expect_true(unsuccessful.begin_call(surface),
              "A second capture should start independently");
  unsuccessful.finish_call(surface, 0);
  expect_true(!unsuccessful.build_transfer(2, 2, transfer, changed),
              "A native call reporting no processed polygon must not enable the bridge");

  NativeOcclusionMaskCapture changedSurface;
  expect_true(changedSurface.begin_call(surface),
              "The surface-identity guard should arm on its first view");
  auto shifted = surface;
  shifted.pixels += 4;
  changedSurface.finish_call(shifted, 1);
  expect_true(!changedSurface.valid() &&
                  !changedSurface.build_transfer(2, 2, transfer, changed),
              "A changed FX allocation inside one owner scope must invalidate the bridge");
}

void test_hierarchical_cache_budget_simulator() {
  iee::core::HierarchicalCacheBudgetSimulator simulation;
  simulation.reset(3, 10, 6, 2);

  simulation.observe(0, 4);
  simulation.observe(1, 6);
  simulation.observe(0, 4);
  simulation.observe(2, 7);
  simulation.observe(2, 7);
  auto stats = simulation.snapshot();

  expect_eq(stats.requests, std::uint64_t{5},
            "The passive cache model should count every real frame request");
  expect_eq(stats.distinctFrames, std::uint64_t{3},
            "The passive cache model should retain bounded distinct-frame cardinality");
  expect_eq(stats.predictedFrameReadBytes, std::uint64_t{17},
            "Only simulated CPU misses should predict raw frame reads");
  expect_eq(stats.predictedUploadBytes, std::uint64_t{28},
            "Every simulated GPU miss should predict one base-level upload");
  expect_true(stats.cpu.requests == 5 && stats.cpu.hits == 2 && stats.cpu.misses == 3 &&
                  stats.cpu.evictions == 2 && stats.cpu.residentEntries == 1 &&
                  stats.cpu.residentBytes == 7 && stats.cpu.peakResidentBytes == 10,
              "The CPU byte-LRU should remain independent and reuse frames after GPU eviction");
  expect_true(stats.gpu.hits == 0 && stats.gpu.misses == 5 && stats.gpu.evictions == 2 &&
                  stats.gpu.uncacheableRequests == 2 && stats.gpu.residentEntries == 1 &&
                  stats.gpu.residentBytes == 4 && stats.gpu.peakResidentBytes == 6,
              "The GPU byte-LRU should enforce both its byte budget and uncacheable-frame path");

  simulation.clear_gpu_residency();
  stats = simulation.snapshot();
  expect_true(stats.gpu.residentEntries == 0 && stats.gpu.residentBytes == 0 &&
                  stats.cpu.residentEntries == 1 && stats.cpu.residentBytes == 7,
              "A context loss should clear only simulated GPU residency");
  simulation.observe(2, 7);
  stats = simulation.snapshot();
  expect_true(stats.predictedFrameReadBytes == 17 && stats.predictedUploadBytes == 35 &&
                  stats.cpu.hits == 3 && stats.gpu.uncacheableRequests == 3,
              "A GPU reset should preserve the simulated CPU cache and predict a fresh upload");

  iee::core::ByteLruCacheSimulator countBounded;
  countBounded.reset(3, 100, 2);
  (void)countBounded.access(0, 1);
  (void)countBounded.access(1, 1);
  (void)countBounded.access(2, 1);
  expect_true(countBounded.stats().evictions == 1 &&
                  countBounded.stats().residentEntries == 2,
              "The diagnostic model should retain a texture-name safety limit beside bytes");
}

void test_process_resource_telemetry() {
  using iee::core::monotonic_resource_delta;
  using iee::core::signed_resource_delta;

  expect_eq(signed_resource_delta(100, 125), std::int64_t{25},
            "Process memory gauges should report positive growth");
  expect_eq(signed_resource_delta(125, 100), std::int64_t{-25},
            "Process memory gauges should report released bytes");
  expect_eq(signed_resource_delta(0, (std::numeric_limits<std::uint64_t>::max)()),
            (std::numeric_limits<std::int64_t>::max)(),
            "Positive process memory deltas should saturate safely");
  expect_eq(signed_resource_delta((std::numeric_limits<std::uint64_t>::max)(), 0),
            (std::numeric_limits<std::int64_t>::min)(),
            "Negative process memory deltas should saturate safely");
  expect_eq(monotonic_resource_delta(100, 125), std::uint64_t{25},
            "Monotonic process counters should expose their delta");
  expect_eq(monotonic_resource_delta(125, 100), std::uint64_t{0},
            "Reset process counters should not underflow diagnostics");

  const auto snapshot = iee::core::capture_process_resource_snapshot();
#ifdef _WIN32
  expect_true(snapshot.memoryAvailable && snapshot.workingSetBytes > 0 &&
                  snapshot.privateBytes > 0 &&
                  snapshot.peakWorkingSetBytes >= snapshot.workingSetBytes,
              "Windows should expose coherent process memory gauges");
  expect_true(snapshot.ioAvailable,
               "Windows should expose cumulative process I/O counters");
  expect_true(snapshot.handlesAvailable && snapshot.handleCount > 0,
              "Windows should expose a nonzero process handle count");
#else
  expect_true(!snapshot.memoryAvailable && !snapshot.ioAvailable &&
                  !snapshot.handlesAvailable,
               "Unsupported hosts should fail closed without synthetic process counters");
#endif
}

void test_creature_sprite_xn_native_border_geometry() {
  using namespace iee::creature_sprite_x2;
  expect_true(supported_physical_scale(2) && supported_physical_scale(4) &&
                  !supported_physical_scale(1) && !supported_physical_scale(3),
              "Creature packs should support exactly physical scales 2 and 4");
  expect_eq(logical_texture_extent(36), 38,
            "Creature texture should retain CVidCell's two-pixel logical padding");
  expect_eq(physical_texture_extent(36, 2), std::int64_t{76},
            "x2 replacement should scale the complete bordered texture");
  expect_eq(physical_texture_extent(37, 2), std::int64_t{78},
            "x2 replacement height should include both native borders");
  expect_eq(physical_texture_extent(36, 4), std::int64_t{152},
            "x4 replacement should scale the complete bordered texture");
  expect_eq(physical_texture_extent(37, 4), std::int64_t{156},
            "x4 replacement height should include both native borders");
  expect_eq(physical_content_offset(2), std::int64_t{2},
            "x2 content should begin after one scaled native logical border");
  expect_eq(physical_content_offset(4), std::int64_t{4},
            "x4 content should begin after one scaled native logical border");
  // Real MSAHG1/MSAHG1SP frame 145: the v4 50x73 body-only replacement
  // rejected the native 72x75 draw. The equipment union explains it exactly.
  constexpr std::array<FrameGeometry, 2> msahAttack{{
      {50, 73, 30, 46}, {56, 43, 50, 38},
  }};
  CompositeBounds msahBounds{};
  expect_true(calculate_composite_bounds(msahAttack.data(), msahAttack.size(), msahBounds),
              "MSAH attack must combine body and independently centered equipment");
  expect_eq(msahBounds.logical_width(), 72, "MSAH attack must reproduce logged native width");
  expect_eq(msahBounds.logical_height(), 75, "MSAH attack must reproduce logged native height");
  expect_eq(physical_layer_offset(30, msahBounds.left, 2), std::int64_t{42},
            "MSAH attack body must move 21 logical pixels into the union, not one");
  expect_eq(physical_layer_offset(50, msahBounds.left, 2), std::int64_t{2},
            "MSAH spear must occupy the left edge of the bordered composite");
  expect_eq(physical_layer_offset(38, msahBounds.top, 2), std::int64_t{18},
            "MSAH spear must preserve its vertical BAM center");
  constexpr std::array<FrameGeometry, 2> msahIdle{{
      {47, 84, 33, 67}, {14, 37, -2, 35},
  }};
  expect_true(calculate_composite_bounds(msahIdle.data(), msahIdle.size(), msahBounds),
              "MSAH idle must also retain the equipment layer");
  expect_eq(msahBounds.logical_width(), 51, "MSAH idle union explains apparent small padding");
  expect_eq(msahBounds.logical_height(), 86, "MSAH idle union matches the native canvas");
  // Actual MFIGG12/MFIGG1WH frame 551 from the 2026-10-11 session.
  // The body-only 87x173 texture must become the exact native 87x193 union.
  constexpr std::array<FrameGeometry, 2> giantHammer{{
      {85, 171, 53, 137}, {20, 21, 8, 157},
  }};
  CompositeBounds giantBounds{};
  expect_true(calculate_composite_bounds(giantHammer.data(), giantHammer.size(), giantBounds),
              "Fire giant must combine its independently centered hammer");
  expect_eq(giantBounds.logical_width(), 87, "Fire giant hammer union native width");
  expect_eq(giantBounds.logical_height(), 193, "Fire giant hammer union native height");
  expect_eq(physical_layer_offset(137, giantBounds.top, 2), std::int64_t{42},
            "Fire giant body must retain its native center in the taller composite");
  expect_eq(physical_layer_offset(157, giantBounds.top, 2), std::int64_t{2},
            "Fire giant hammer must occupy the top of the bordered composite");
  constexpr std::array<FrameGeometry, 2> giantAxe{{
      {85, 171, 53, 137}, {16, 25, 7, 160},
  }};
  expect_true(calculate_composite_bounds(giantAxe.data(), giantAxe.size(), giantBounds),
              "Fire giant must also combine its axe");
  expect_eq(giantBounds.logical_width(), 87, "Fire giant axe union native width");
  expect_eq(giantBounds.logical_height(), 196, "Fire giant axe union native height");
  // Regression: the live MDR12100 draw is 111x139, not 113x141. Its
  // descriptor, backing and pixel origin must all obey the same contract.
  constexpr auto unbordered = FrameTextureLayout::Unbordered;
  expect_eq(logical_texture_extent(111, unbordered), 111,
            "MonsterMulti's native width must remain exactly the BAM width");
  expect_eq(logical_texture_extent(139, unbordered), 139,
            "MonsterMulti's native height must remain exactly the BAM height");
  expect_eq(physical_texture_extent(111, 2, unbordered), std::int64_t{222},
            "MonsterMulti x2 backing must not gain four horizontal padding pixels");
  expect_eq(physical_texture_extent(139, 2, unbordered), std::int64_t{278},
            "MonsterMulti x2 backing must preserve the native aspect ratio");
  expect_eq(physical_content_offset(2, unbordered), std::int64_t{0},
            "Unbordered content must start at texture origin, without shifting UVs");
  expect_eq(logical_texture_extent(111), 113,
            "Existing callers must still require the native bordered width");
  expect_eq(physical_texture_extent(139, 2), std::int64_t{282},
            "Existing xBR callers must retain their bordered physical backing");
  constexpr FrameHandle sharedFrame{.resourceIndex = 3, .frameIndex = 4,
                                    .animationId = 0x1200};
  constexpr FrameTextureCacheKey borderedKey{
      sharedFrame, 123, FrameTextureLayout::Bordered, 113, 141};
  constexpr FrameTextureCacheKey unborderedKey{
      sharedFrame, 123, unbordered, 111, 139};
  expect_true(borderedKey != unborderedKey,
              "Same frame/palette in different native layouts must not collide in the GPU cache");
  expect_true(unborderedKey ==
                  FrameTextureCacheKey{sharedFrame, 123, unbordered, 111, 139},
              "Repeated unbordered draws must reuse their own cached texture");
  expect_true(unborderedKey !=
                  FrameTextureCacheKey{sharedFrame, 124, unbordered, 111, 139},
              "Layout-aware cache must still distinguish realized palettes");
  expect_eq(kMaximumCompositeLayers, std::size_t{8},
            "Character composition should retain repeated ordered layer events");

  constexpr std::array<FrameGeometry, 3> layers{{
      {.logicalWidth = 27, .logicalHeight = 63, .centerX = 17, .centerY = 50},
      {.logicalWidth = 15, .logicalHeight = 12, .centerX = 9, .centerY = 51},
      {.logicalWidth = 17, .logicalHeight = 25, .centerX = 6, .centerY = 31},
  }};
  CompositeBounds bounds{};
  expect_true(calculate_composite_bounds(layers.data(), layers.size(), bounds),
              "Character layer centers should resolve a shared composite extent");
  expect_eq(bounds.left, -17, "Composite union should retain the leftmost body pixel");
  expect_eq(bounds.top, -51, "Composite union should retain the helmet top");
  expect_eq(bounds.right, 11, "Composite union should retain the shield right edge");
  expect_eq(bounds.bottom, 13, "Composite union should retain the body bottom edge");
  expect_eq(bounds.logical_width(), 30,
            "Composite width should include both native transparent borders");
  expect_eq(bounds.logical_height(), 66,
            "Composite height should include both native transparent borders");
  const auto destinationOffset = [&](const FrameGeometry& layer, std::uint32_t scale) {
    return std::array<std::int64_t, 2>{
        physical_layer_offset(layer.centerX, bounds.left, scale),
        physical_layer_offset(layer.centerY, bounds.top, scale),
    };
  };
  expect_true(destinationOffset(layers[0], 2) ==
                  std::array<std::int64_t, 2>{2, 4},
              "x2 body placement should preserve its BAM center");
  expect_true(destinationOffset(layers[1], 2) ==
                  std::array<std::int64_t, 2>{18, 2},
              "x2 helmet placement should preserve its BAM center");
  expect_true(destinationOffset(layers[2], 2) ==
                  std::array<std::int64_t, 2>{24, 42},
              "x2 shield placement should preserve its BAM center");
  expect_true(destinationOffset(layers[0], 4) ==
                  std::array<std::int64_t, 2>{4, 8},
              "x4 body placement should preserve its BAM center");
  expect_true(destinationOffset(layers[1], 4) ==
                  std::array<std::int64_t, 2>{36, 4},
              "x4 helmet placement should preserve its BAM center");
  expect_true(destinationOffset(layers[2], 4) ==
                  std::array<std::int64_t, 2>{48, 84},
              "x4 shield placement should preserve its BAM center");

  expect_eq(overwrite_nontransparent_pixel(0xFF123456u, 0u), 0xFF123456u,
            "Transparent palette colors should leave the composite unchanged");
  expect_eq(overwrite_nontransparent_pixel(0xFF123456u, 0xFFABCDEFu), 0xFFABCDEFu,
            "Opaque palette colors should replace the composite pixel");
  expect_eq(overwrite_nontransparent_pixel(0xFF000000u, 0x80FFFFFFu), 0x80FFFFFFu,
            "Partial alpha should be preserved for the native final GPU draw");
  expect_eq(xbr_blend_pixel(0xFF000000u, 0xFFFFFFFFu, 1), 0xFF3F3F3Fu,
            "xBR 64W should reproduce Scalepix's opaque integer floor");
  expect_eq(xbr_blend_pixel(0x00010203u, 0xFFABCDEFu, 1), 0x3FABCDEFu,
            "xBR should retain source RGB when the destination is transparent");
  expect_eq(xbr_blend_pixel(0xFF123456u, 0x00000000u, 1), 0xBF123456u,
            "xBR should retain destination RGB when the source is transparent");
  expect_eq(xbr_blend_pixel(
                xbr_blend_pixel(0xFF000000u, 0xFFFFFFFFu, 3),
                0xFFFFFFFFu, 3),
            0xFFEFEFEFu,
            "Ordered xBR blends should preserve each intermediate floor");
  expect_eq(xbr_blend_pixel(0xFF123456u, 0xFFFFFFFFu, 5), 0xFF123456u,
            "An invalid xBR blend opcode should fail closed to the destination");
}

void test_creature_sprite_native_pixel_encodings() {
  using iee::creature_sprite_x2::supported_native_pixel_encoding;
  expect_true(supported_native_pixel_encoding({0x1908, 0x1401}),
              "RGBA plus unsigned-byte is a native engine encoding");
  expect_true(supported_native_pixel_encoding({0x80E1, 0x1401}),
              "BGRA plus unsigned-byte is a native engine encoding");
  expect_true(supported_native_pixel_encoding({0x80E1, 0x8367}),
              "BGRA plus reversed 8:8:8:8 is a native engine encoding");
  expect_true(!supported_native_pixel_encoding({0x1908, 0x8367}),
              "RGBA plus reversed 8:8:8:8 is not produced by the engine branch");
  expect_true(!supported_native_pixel_encoding({0, 0}),
              "Uninitialized native encoding globals must fail closed");
  expect_true(!supported_native_pixel_encoding({0x1907, 0x1401}),
              "Unknown external formats must fail closed");
}

void test_creature_sprite_transient_texture_lifecycle() {
  iee::creature_sprite_x2::EngineTextureApi api{};
  api.DrawBindTexture = &record_creature_texture_bind;
  api.DrawDeleteTexture = &record_creature_texture_delete;

  g_creatureTextureLifecycle.clear();
  iee::creature_sprite_x2::finish_composite_texture(api, 17, 42);
  expect_true(g_creatureTextureLifecycle == std::vector<int>{17, -42},
              "Character composite cleanup should restore native binding before marking "
              "the transient replacement delete-pending");

  g_creatureTextureLifecycle.clear();
  iee::creature_sprite_x2::finish_composite_texture(api, 17, 17);
  expect_true(g_creatureTextureLifecycle == std::vector<int>{17},
              "Character composite cleanup must never delete the native texture id");
}

void test_creature_sprite_registry_formats() {
#ifdef _WIN32
  const auto root = std::filesystem::current_path() / "creature-sprite-registry-format-test";
  std::error_code ec;
  std::filesystem::remove_all(root, ec);
  std::filesystem::create_directory(root);

  const auto append = [](std::vector<std::byte>& bytes, const auto& value) {
    const auto* first = reinterpret_cast<const std::byte*>(&value);
    bytes.insert(bytes.end(), first, first + sizeof(value));
  };
  const auto append_raw = [](std::vector<std::byte>& bytes, const void* value,
                             std::size_t size) {
    const auto* first = reinterpret_cast<const std::byte*>(value);
    bytes.insert(bytes.end(), first, first + size);
  };
  const auto write_file = [](const std::filesystem::path& path,
                             const std::vector<std::byte>& bytes) {
    std::ofstream output(path, std::ios::binary);
    if (!output) return false;
    output.write(reinterpret_cast<const char*>(bytes.data()),
                 static_cast<std::streamsize>(bytes.size()));
    return static_cast<bool>(output);
  };
  const auto await = [](auto&& predicate) {
    const auto deadline = std::chrono::steady_clock::now() +
                          std::chrono::seconds(5);
    do {
      if (predicate()) return true;
      std::this_thread::sleep_for(std::chrono::milliseconds(2));
    } while (std::chrono::steady_clock::now() < deadline);
    return predicate();
  };
  constexpr std::array<char, 8> legacyMagic{
      {'I', 'E', 'E', 'C', 'S', 'X', '2', '\0'}};
  constexpr std::array<char, 8> xnMagic{
      {'I', 'E', 'E', 'C', 'S', 'X', 'N', '\0'}};
  constexpr std::array<char, 8> setMagic{
      {'I', 'E', 'E', 'C', 'S', 'N', 'S', '\0'}};
  constexpr std::array<char, 8> catalogMagic{
      {'I', 'E', 'E', 'C', 'S', 'N', 'C', '\0'}};
  constexpr std::array<char, 8> target{{'T', 'E', 'S', 'T', '\0', '\0', '\0', '\0'}};
  const auto make_registry = [&](const std::array<char, 8>& magic,
                                 std::uint32_t version, std::uint32_t scale,
                                 std::uint32_t metadata,
                                 std::uint32_t resourceCount = 1,
                                 std::uint32_t payloadScale = 0,
                                 char resrefMarker = 'T') {
    std::vector<std::byte> bytes;
    append_raw(bytes, magic.data(), magic.size());
    for (const auto value :
         std::array<std::uint32_t, 4>{{version, scale, resourceCount, metadata}}) {
      append(bytes, value);
    }
    if (payloadScale == 0) payloadScale = scale;
    for (std::uint32_t resourceIndex = 0; resourceIndex < resourceCount; ++resourceIndex) {
      auto resref = target;
      resref[0] = resrefMarker;
      resref[4] = static_cast<char>(resourceIndex & 0xFFu);
      resref[5] = static_cast<char>((resourceIndex >> 8u) & 0xFFu);
      append_raw(bytes, resref.data(), resref.size());
      const std::array<std::byte, 32> sourceHash{};
      append_raw(bytes, sourceHash.data(), sourceHash.size());
      for (const auto value : std::array<std::uint32_t, 2>{{1, 1}}) append(bytes, value);
      const std::uint16_t width = 1;
      const std::uint16_t height = 1;
      const std::int16_t center = 0;
      const std::uint8_t transparent = 0;
      const std::array<std::byte, 3> reserved{};
      const std::uint32_t indexBytes = payloadScale * payloadScale;
      append(bytes, width);
      append(bytes, height);
      append(bytes, center);
      append(bytes, center);
      append(bytes, transparent);
      append_raw(bytes, reserved.data(), reserved.size());
      append(bytes, indexBytes);
      std::array<std::uint16_t, 256> representatives{};
      representatives.fill(0xFFFFu);
      representatives[1] = 0;
      append_raw(bytes, representatives.data(), sizeof(representatives));
      const std::vector<std::uint8_t> indices(indexBytes, 1);
      append_raw(bytes, indices.data(), indices.size());
      if (magic == xnMagic && version == 4) {
        std::vector<std::byte> recipes;
        const std::uint32_t recipeCount = 1;
        const std::uint32_t pixel = 0;
        const std::uint8_t operationCount = 1;
        const std::uint8_t sourceIndex = 1;
        const std::uint8_t blendCode = 2;
        append(recipes, recipeCount);
        append(recipes, pixel);
        append(recipes, operationCount);
        append(recipes, sourceIndex);
        append(recipes, blendCode);
        const auto recipeBytes = static_cast<std::uint32_t>(recipes.size());
        append(bytes, recipeBytes);
        append_raw(bytes, recipes.data(), recipes.size());
      }
      const std::uint32_t slotCount = 1;
      const std::uint32_t frameIndex = 0;
      append(bytes, slotCount);
      append(bytes, frameIndex);
    }
    return bytes;
  };

  const auto test_crc32 = [](const std::vector<std::byte>& bytes) {
    std::uint32_t value = 0xFFFFFFFFu;
    for (const auto byte : bytes) {
      value ^= std::to_integer<std::uint8_t>(byte);
      for (unsigned bit = 0; bit < 8; ++bit) {
        value = (value >> 1u) ^ (0xEDB88320u & (0u - (value & 1u)));
      }
    }
    return value ^ 0xFFFFFFFFu;
  };
  struct TestShard {
    std::vector<std::byte> registry;
    std::uint32_t resourceCount{};
    std::uint64_t frameCount{};
    std::uint64_t indexBytes{};
    std::array<std::byte, 32> sha256{};
  };
  const auto compress_xpress_huff = [](const std::vector<std::uint8_t>& logical) {
    std::vector<std::uint8_t> result;
    COMPRESSOR_HANDLE compressor{};
    if (logical.empty() ||
        !CreateCompressor(COMPRESS_ALGORITHM_XPRESS_HUFF, nullptr,
                          &compressor)) {
      return result;
    }
    SIZE_T required = 0;
    (void)Compress(compressor, logical.data(), logical.size(), nullptr, 0,
                   &required);
    if (required != 0) {
      result.resize(required);
      SIZE_T written = 0;
      if (!Compress(compressor, logical.data(), logical.size(), result.data(),
                    result.size(), &written) ||
          written == 0 || written > result.size()) {
        result.clear();
      } else {
        result.resize(written);
      }
    }
    CloseCompressor(compressor);
    return result;
  };
  const auto make_v5_shard = [&](std::uint32_t registryScale, char marker,
                                  std::uint16_t width, std::uint16_t height,
                                  std::uint8_t codec,
                                  const std::vector<std::uint8_t>& stored,
                                  std::uint32_t frameCount = 1,
                                  std::optional<std::uint32_t> declaredStoredBytes =
                                      std::nullopt,
                                  std::array<std::byte, 2> reserved = {}) {
    TestShard shard;
    append_raw(shard.registry, xnMagic.data(), xnMagic.size());
    for (const auto value : std::array<std::uint32_t, 4>{
             {5, registryScale, 1, 0xFFFFu}}) {
      append(shard.registry, value);
    }
    auto resref = target;
    resref[0] = marker;
    append_raw(shard.registry, resref.data(), resref.size());
    const std::array<std::byte, 32> sourceHash{};
    append_raw(shard.registry, sourceHash.data(), sourceHash.size());
    append(shard.registry, frameCount);
    const std::uint32_t cycleCount = 1;
    append(shard.registry, cycleCount);
    for (std::uint32_t frameIndex = 0; frameIndex < frameCount; ++frameIndex) {
      const std::int16_t center = 0;
      const std::uint8_t transparent = 0;
      append(shard.registry, width);
      append(shard.registry, height);
      append(shard.registry, center);
      append(shard.registry, center);
      append(shard.registry, transparent);
      append(shard.registry, codec);
      append_raw(shard.registry, reserved.data(), reserved.size());
      const auto payloadBytes = declaredStoredBytes.value_or(
          static_cast<std::uint32_t>(stored.size()));
      append(shard.registry, payloadBytes);
      std::array<std::uint16_t, 256> representatives{};
      representatives.fill(0xFFFFu);
      representatives[1] = 0;
      append_raw(shard.registry, representatives.data(),
                 sizeof(representatives));
      if (!stored.empty()) {
        append_raw(shard.registry, stored.data(), stored.size());
      }
    }
    append(shard.registry, frameCount);
    for (std::uint32_t frameIndex = 0; frameIndex < frameCount; ++frameIndex) {
      append(shard.registry, frameIndex);
    }
    shard.resourceCount = 1;
    shard.frameCount = frameCount;
    const auto logicalBytes = static_cast<std::uint64_t>(width) * height *
                              registryScale * registryScale;
    shard.indexBytes = logicalBytes * frameCount;
    shard.sha256 = test_sha256(shard.registry);
    return shard;
  };
  const auto make_shard = [&](std::uint32_t registryScale, char marker) {
    TestShard shard;
    shard.registry = make_registry(xnMagic, 3, registryScale, 0x6110, 1, 0, marker);
    shard.resourceCount = 1;
    shard.frameCount = 1;
    shard.indexBytes = registryScale * registryScale;
    shard.sha256 = test_sha256(shard.registry);
    return shard;
  };
  const auto make_set = [&](std::uint32_t scale,
                            const std::vector<TestShard>& shards) {
    std::vector<std::byte> bytes;
    std::uint32_t totalResources = 0;
    std::uint64_t totalFrames = 0;
    std::uint64_t totalIndexBytes = 0;
    std::uint64_t totalRegistryBytes = 0;
    for (const auto& shard : shards) {
      totalResources += shard.resourceCount;
      totalFrames += shard.frameCount;
      totalIndexBytes += shard.indexBytes;
      totalRegistryBytes += shard.registry.size();
    }
    append_raw(bytes, setMagic.data(), setMagic.size());
    for (const auto value :
         std::array<std::uint32_t, 6>{{1, scale,
                                      static_cast<std::uint32_t>(shards.size()),
                                      totalResources, 0x6110, 0}}) {
      append(bytes, value);
    }
    append(bytes, totalFrames);
    append(bytes, totalIndexBytes);
    append(bytes, totalRegistryBytes);
    for (const auto& shard : shards) {
      append_raw(bytes, shard.sha256.data(), shard.sha256.size());
      const auto checksum = test_crc32(shard.registry);
      append(bytes, checksum);
      append(bytes, shard.resourceCount);
      append(bytes, shard.frameCount);
      append(bytes, shard.indexBytes);
      const auto registryBytes = static_cast<std::uint64_t>(shard.registry.size());
      append(bytes, registryBytes);
    }
    return bytes;
  };
  const auto make_shard_entry = [&](const TestShard& shard) {
    std::vector<std::byte> bytes;
    append_raw(bytes, shard.sha256.data(), shard.sha256.size());
    const auto checksum = test_crc32(shard.registry);
    append(bytes, checksum);
    append(bytes, shard.resourceCount);
    append(bytes, shard.frameCount);
    append(bytes, shard.indexBytes);
    const auto registryBytes = static_cast<std::uint64_t>(shard.registry.size());
    append(bytes, registryBytes);
    return bytes;
  };
  const auto make_component_digest_from_entry = [&append, &append_raw](
                                                    std::uint32_t scale,
                                                    const std::byte* shardEntry,
                                                    std::size_t shardEntryBytes) {
    std::vector<std::byte> digestInput;
    constexpr std::array<char, 21> domain{{
        'I', 'E', 'E', 'C', 'S', 'N', 'C', '-', 'C', 'O', 'M', 'P', 'O',
        'N', 'E', 'N', 'T', '-', 'V', '1', '\0',
    }};
    append_raw(digestInput, domain.data(), domain.size());
    append(digestInput, scale);
    append_raw(digestInput, shardEntry, shardEntryBytes);
    return test_sha256(digestInput);
  };
  const auto make_component_digest = [&](std::uint32_t scale,
                                         const TestShard& shard) {
    const auto shardEntry = make_shard_entry(shard);
    return make_component_digest_from_entry(scale, shardEntry.data(),
                                            shardEntry.size());
  };
  struct TestCatalogAnimation {
    std::uint32_t animationId{};
    std::uint32_t owner{};
    std::vector<std::uint32_t> componentIndices;
  };
  struct TestCatalogDirectoryEntry {
    std::uint32_t animationId{};
    std::array<char, 8> resref{};
    std::uint32_t componentIndex{};
    std::uint32_t shardIndex{};
    std::uint32_t resourceOrdinal{};
  };
  const auto make_catalog = [&](std::uint32_t scale,
                                 const std::vector<TestCatalogAnimation>& animations,
                                 const std::vector<TestShard>& components) {
    std::vector<std::byte> bytes;
    std::uint32_t membershipCount = 0;
    std::uint64_t totalResources = 0;
    std::uint64_t totalFrames = 0;
    std::uint64_t totalIndexBytes = 0;
    std::uint64_t totalRegistryBytes = 0;
    for (const auto& animation : animations) {
      membershipCount += static_cast<std::uint32_t>(animation.componentIndices.size());
    }
    for (const auto& component : components) {
      totalResources += component.resourceCount;
      totalFrames += component.frameCount;
      totalIndexBytes += component.indexBytes;
      totalRegistryBytes += component.registry.size();
    }

    append_raw(bytes, catalogMagic.data(), catalogMagic.size());
    for (const auto value :
         std::array<std::uint32_t, 6>{{1, scale,
                                      static_cast<std::uint32_t>(animations.size()),
                                      static_cast<std::uint32_t>(components.size()),
                                      membershipCount,
                                      static_cast<std::uint32_t>(components.size())}}) {
      append(bytes, value);
    }
    append(bytes, totalResources);
    append(bytes, totalFrames);
    append(bytes, totalIndexBytes);
    append(bytes, totalRegistryBytes);

    std::uint32_t membershipStart = 0;
    for (const auto& animation : animations) {
      append(bytes, animation.animationId);
      append(bytes, animation.owner);
      append(bytes, membershipStart);
      const auto count = static_cast<std::uint32_t>(animation.componentIndices.size());
      append(bytes, count);
      membershipStart += count;
    }
    for (const auto& animation : animations) {
      for (const auto componentIndex : animation.componentIndices) {
        append(bytes, componentIndex);
      }
    }
    for (std::uint32_t index = 0; index < components.size(); ++index) {
      const auto& component = components[index];
      const auto digest = make_component_digest(scale, component);
      append_raw(bytes, digest.data(), digest.size());
      append(bytes, index);
      const std::uint32_t shardCount = 1;
      append(bytes, shardCount);
      append(bytes, component.resourceCount);
      const std::uint32_t reserved = 0;
      append(bytes, reserved);
      append(bytes, component.frameCount);
      append(bytes, component.indexBytes);
      const auto registryBytes = static_cast<std::uint64_t>(component.registry.size());
      append(bytes, registryBytes);
    }
    for (const auto& component : components) {
      const auto shardEntry = make_shard_entry(component);
      append_raw(bytes, shardEntry.data(), shardEntry.size());
    }
    return bytes;
  };
  const auto add_catalog_v2_directory = [&] (
      std::vector<std::byte> bytes,
      std::uint32_t scale,
      const std::vector<TestCatalogDirectoryEntry>& directory) {
    const std::uint32_t version = 2;
    std::memcpy(bytes.data() + 8, &version, sizeof(version));
    std::vector<std::byte> encodedDirectory;
    for (const auto& entry : directory) {
      append(encodedDirectory, entry.animationId);
      append_raw(encodedDirectory, entry.resref.data(), entry.resref.size());
      append(encodedDirectory, entry.componentIndex);
      append(encodedDirectory, entry.shardIndex);
      append(encodedDirectory, entry.resourceOrdinal);
    }
    constexpr char domain[] = "IEECSNC-DIRECTORY-V2";
    std::vector<std::byte> digestInput;
    append_raw(digestInput, domain, sizeof(domain));
    append(digestInput, scale);
    append_raw(digestInput, encodedDirectory.data(), encodedDirectory.size());
    const auto digest = test_sha256(digestInput);
    std::vector<std::byte> extension;
    const auto directoryCount =
        static_cast<std::uint32_t>(directory.size());
    const std::uint32_t directoryEntryBytes = 24;
    append(extension, directoryCount);
    append(extension, directoryEntryBytes);
    append_raw(extension, digest.data(), digest.size());
    bytes.insert(bytes.begin() + 64, extension.begin(), extension.end());
    bytes.insert(bytes.end(), encodedDirectory.begin(), encodedDirectory.end());
    return bytes;
  };
  const auto make_catalog_v2 = [&] (
      std::uint32_t scale,
      const std::vector<TestCatalogAnimation>& animations,
      const std::vector<TestShard>& components,
      const std::vector<TestCatalogDirectoryEntry>& directory) {
    return add_catalog_v2_directory(make_catalog(scale, animations, components), scale, directory);
  };
  const auto make_grouped_component_catalog = [&](std::uint32_t scale,
                                                   std::uint32_t animationId,
                                                   std::uint32_t owner,
                                                   const std::vector<TestShard>& shards) {
    std::vector<std::byte> bytes;
    std::vector<std::byte> shardEntries;
    std::uint64_t totalResources = 0;
    std::uint64_t totalFrames = 0;
    std::uint64_t totalIndexBytes = 0;
    std::uint64_t totalRegistryBytes = 0;
    for (const auto& shard : shards) {
      const auto entry = make_shard_entry(shard);
      append_raw(shardEntries, entry.data(), entry.size());
      totalResources += shard.resourceCount;
      totalFrames += shard.frameCount;
      totalIndexBytes += shard.indexBytes;
      totalRegistryBytes += shard.registry.size();
    }
    append_raw(bytes, catalogMagic.data(), catalogMagic.size());
    for (const auto value : std::array<std::uint32_t, 6>{
             {1, scale, 1, 1, 1, static_cast<std::uint32_t>(shards.size())}}) {
      append(bytes, value);
    }
    append(bytes, totalResources);
    append(bytes, totalFrames);
    append(bytes, totalIndexBytes);
    append(bytes, totalRegistryBytes);
    append(bytes, animationId);
    append(bytes, owner);
    const std::uint32_t zero = 0;
    const std::uint32_t one = 1;
    append(bytes, zero);
    append(bytes, one);
    append(bytes, zero);
    const auto componentDigest = make_component_digest_from_entry(
        scale, shardEntries.data(), shardEntries.size());
    append_raw(bytes, componentDigest.data(), componentDigest.size());
    append(bytes, zero);
    const auto shardCount = static_cast<std::uint32_t>(shards.size());
    append(bytes, shardCount);
    const auto resourceCount = static_cast<std::uint32_t>(totalResources);
    append(bytes, resourceCount);
    append(bytes, zero);
    append(bytes, totalFrames);
    append(bytes, totalIndexBytes);
    append(bytes, totalRegistryBytes);
    append_raw(bytes, shardEntries.data(), shardEntries.size());
    return bytes;
  };
  const auto digest_filename = [](const std::array<std::byte, 32>& digest) {
    constexpr std::array<char, 16> hex{{
        '0', '1', '2', '3', '4', '5', '6', '7',
        '8', '9', 'A', 'B', 'C', 'D', 'E', 'F',
    }};
    std::string filename = "CreatureSprites-XN-";
    filename.reserve(filename.size() + digest.size() * 2 + 9);
    for (const auto byte : digest) {
      const auto value = std::to_integer<std::uint8_t>(byte);
      filename.push_back(hex[value >> 4u]);
      filename.push_back(hex[value & 0x0Fu]);
    }
    filename += ".registry";
    return filename;
  };
  const auto overwrite_u32 = [](std::vector<std::byte>& bytes, std::size_t offset,
                                std::uint32_t value) {
    std::memcpy(bytes.data() + offset, &value, sizeof(value));
  };
  const auto write_set_case = [&](std::uint32_t scale,
                                  const std::vector<TestShard>& shards) {
    write_file(root / "CreatureSprites-XN.set", make_set(scale, shards));
    for (std::size_t index = 0; index < shards.size(); ++index) {
      auto digits = std::to_string(index);
      const auto filename = "CreatureSprites-XN-" +
                            std::string(4 - digits.size(), '0') + digits + ".registry";
      write_file(root / filename, shards[index].registry);
    }
  };
  const auto write_catalog_case = [&](
      std::uint32_t scale, const std::vector<TestCatalogAnimation>& animations,
      const std::vector<TestShard>& components) {
    write_file(root / "CreatureSprites-XN.catalog",
               make_catalog(scale, animations, components));
    for (const auto& component : components) {
      write_file(root / digest_filename(component.sha256), component.registry);
    }
  };

  const auto legacyPath = root / "CreatureSprites-X2.registry";
  const auto xnPath = root / "CreatureSprites-XN.registry";
  const auto setPath = root / "CreatureSprites-XN.set";
  const auto catalogPath = root / "CreatureSprites-XN.catalog";
  expect_eq(iee::creature_sprite_x2::kMaximumRegistryBytes,
            std::uint64_t{128} * 1024u * 1024u,
            "Legacy and x2 registries should retain the 128 MiB byte bound");
  expect_eq(iee::creature_sprite_x2::maximum_registry_bytes_for_scale(4),
            std::uint64_t{512} * 1024u * 1024u,
            "An x4 registry shard should admit measured 337 MiB equipment families");
  expect_eq(iee::creature_sprite_x2::maximum_registry_bytes_for_scale(3),
            std::uint64_t{0},
            "Unsupported scales should have no registry byte allowance");
  expect_eq(iee::creature_sprite_x2::kMaximumRegistrySetShards, std::uint32_t{64},
            "Registry-sets should accept the measured complete Character inventory");
  expect_eq(iee::creature_sprite_x2::kMaximumRegistrySetBytes,
            std::uint64_t{8} * 1024u * 1024u * 1024u,
            "Registry-set aggregate bytes should be bounded at 8 GiB");
  expect_eq(iee::creature_sprite_x2::kLazyIndexCacheBudgetBytes,
            std::uint64_t{128} * 1024u * 1024u,
            "Lazy frame indices should retain a 128 MiB resident budget");
  expect_eq(iee::creature_sprite_x2::kCatalogMetadataCacheBudgetBytes,
            std::uint64_t{128} * 1024u * 1024u,
            "On-demand catalog metadata should have an independent 128 MiB LRU budget");
  expect_true(iee::creature_sprite_x2::kRegistryFrameCodecRaw == 0 &&
                  iee::creature_sprite_x2::kRegistryFrameCodecXpressHuff == 1,
              "Registry V5 frame codec ids should retain their format-level values");
  expect_eq(iee::creature_sprite_x2::kMaximumCatalogDirectoryEntries,
            std::uint32_t{4'194'304},
            "Catalog V2 should bound its authenticated resref directory");
  expect_true(
      iee::creature_sprite_x2::kMaximumCatalogAnimations == 4'096 &&
          iee::creature_sprite_x2::kMaximumCatalogComponents == 131'072 &&
          iee::creature_sprite_x2::kMaximumCatalogMemberships == 1'048'576 &&
          iee::creature_sprite_x2::kMaximumCatalogShards == 131'072 &&
          iee::creature_sprite_x2::kMaximumCatalogResources == 262'144 &&
          iee::creature_sprite_x2::kMaximumCatalogFrames == 67'108'864 &&
          iee::creature_sprite_x2::kMaximumCatalogRegistryBytes ==
              std::uint64_t{1024} * 1024u * 1024u * 1024u,
      "Catalog counts and aggregate bytes should retain their bounded V1 contract");

  // A catalog owns its animation-to-component relations independently and has
  // strict priority over valid registry-set and monolithic fallbacks.
  write_file(legacyPath, make_registry(legacyMagic, 2, 2, 0xE400));
  write_file(xnPath, make_registry(xnMagic, 3, 4, 0x6220));
  const auto catalogCharacter = [&] {
    TestShard shard;
    shard.registry = make_registry(xnMagic, 3, 4, 0xFFFFu, 1, 0, 'C');
    // Keep a second palette representative valid so the later 1 -> 2 payload
    // substitution can only be rejected by the retained payload digest.
    shard.registry[92] = std::byte{0};
    shard.registry[93] = std::byte{0};
    shard.resourceCount = 1;
    shard.frameCount = 1;
    shard.indexBytes = 16;
    shard.sha256 = test_sha256(shard.registry);
    return shard;
  }();
  const auto catalogMonster = [&] {
    TestShard shard;
    shard.registry = make_registry(xnMagic, 3, 4, 0xFFFFu, 1, 0, 'M');
    shard.resourceCount = 1;
    shard.frameCount = 1;
    shard.indexBytes = 16;
    shard.sha256 = test_sha256(shard.registry);
    return shard;
  }();
  const std::vector<TestCatalogAnimation> catalogAnimations{
      {0x6110, 1, {0}},
      {0xE400, 2, {1}},
  };
  auto catalogCharacterResref = target;
  catalogCharacterResref[0] = 'C';
  auto catalogMonsterResref = target;
  catalogMonsterResref[0] = 'M';

  const auto prioritySetShard = make_shard(4, 'S');
  write_set_case(4, {prioritySetShard});
  write_catalog_case(4, catalogAnimations, {catalogCharacter, catalogMonster});
  expect_eq(make_catalog(4, catalogAnimations,
                         {catalogCharacter, catalogMonster}).size(),
            std::size_t{376},
            "A two-animation catalog should retain its exact fixed-record layout");
  expect_true(iee::creature_sprite_x2::prepare(root),
              "A valid multi-animation catalog should load atomically");
  expect_true(iee::creature_sprite_x2::loaded_scale() == 4 &&
                  iee::creature_sprite_x2::target_animation_id() == 0 &&
                  iee::creature_sprite_x2::contains_animation(0x6110) &&
                  iee::creature_sprite_x2::contains_animation(0xE400) &&
                  !iee::creature_sprite_x2::contains_animation(0x6220) &&
                  iee::creature_sprite_x2::animation_targets_character(0x6110) &&
                  !iee::creature_sprite_x2::animation_targets_monster(0x6110) &&
                  !iee::creature_sprite_x2::animation_targets_monster_icewind(0x6110) &&
                  iee::creature_sprite_x2::animation_targets_monster_icewind(0xE400) &&
                  !iee::creature_sprite_x2::animation_targets_monster(0xE400) &&
                  !iee::creature_sprite_x2::animation_targets_character(0xE400) &&
                  iee::creature_sprite_x2::targets_character() &&
                  !iee::creature_sprite_x2::targets_monster() &&
                  iee::creature_sprite_x2::targets_monster_icewind(),
              "A mixed-owner catalog should expose both owners and no ambiguous legacy id");
  expect_true(
      await([&] {
        return iee::creature_sprite_x2::contains_resource(
            0x6110, catalogCharacterResref);
      }) &&
          !iee::creature_sprite_x2::contains_resource(
              0x6110, catalogMonsterResref) &&
          await([&] {
            return iee::creature_sprite_x2::contains_resource(
                0xE400, catalogMonsterResref);
          }) &&
          !iee::creature_sprite_x2::contains_resource(
              0xE400, catalogCharacterResref),
      "Catalog membership should isolate each animation's resource mapping");
  expect_eq(iee::creature_sprite_x2::resident_index_bytes(), std::uint64_t{0},
            "Catalog prepare should leave every shard payload lazy");
  iee::creature_sprite_x2::FrameHandle characterHandle{};
  iee::creature_sprite_x2::FrameHandle monsterHandle{};
  expect_true(
      await([&] {
        return iee::creature_sprite_x2::resolve_frame(
            0x6110, catalogCharacterResref, 0, 0, characterHandle);
      }) &&
          await([&] {
            return iee::creature_sprite_x2::resolve_frame(
                0xE400, catalogMonsterResref, 0, 0, monsterHandle);
          }) &&
          iee::creature_sprite_x2::ensure_frame_payload_available(characterHandle) &&
          iee::creature_sprite_x2::ensure_frame_payload_available(monsterHandle) &&
          !iee::creature_sprite_x2::resolve_frame(
              0x6110, catalogMonsterResref, 0, 0, monsterHandle),
      "The multi-animation resolver should remain scoped to catalog membership");
  expect_eq(iee::creature_sprite_x2::resident_index_bytes(), std::uint64_t{32},
            "Resolving two x4 catalog shards should cache only their frame payloads");
  auto setOnlyResref = target;
  setOnlyResref[0] = 'S';
  expect_true(!iee::creature_sprite_x2::contains_resource(0x6110, setOnlyResref),
              "A valid catalog should take priority over a valid registry-set");

  auto changedCatalog =
      make_catalog(4, catalogAnimations, {catalogCharacter, catalogMonster});
  changedCatalog.push_back(std::byte{0});
  const auto changedCatalogWritten = write_file(catalogPath, changedCatalog);
  expect_true(!changedCatalogWritten &&
                  iee::creature_sprite_x2::contains_animation(0x6110) &&
                  iee::creature_sprite_x2::ready(),
              "The active catalog read lease should reject replacement and keep "
              "validated mappings stable");
  iee::creature_sprite_x2::release();

  const std::vector<TestCatalogDirectoryEntry> catalogV2Directory{
      {0x6110, catalogCharacterResref, 0, 0, 0},
      {0xE400, catalogMonsterResref, 1, 1, 0},
  };
  const auto catalogV2 = make_catalog_v2(
      4, catalogAnimations, {catalogCharacter, catalogMonster},
      catalogV2Directory);
  expect_eq(catalogV2.size(), std::size_t{464},
            "Catalog V2 should add one authenticated 40-byte directory header "
            "and two 24-byte entries");
  write_file(catalogPath, catalogV2);
  write_file(root / digest_filename(catalogMonster.sha256),
             catalogMonster.registry);
  std::filesystem::remove(root / digest_filename(catalogCharacter.sha256), ec);
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::resident_index_bytes() == 0 &&
                  iee::creature_sprite_x2::resident_catalog_metadata_bytes() == 0,
              "Catalog V2 startup should validate only its authenticated directory "
              "and must not open every V3 shard");
  bool absentBurstRejected = true;
  constexpr std::array<char, 16> hexDigits{{
      '0', '1', '2', '3', '4', '5', '6', '7',
      '8', '9', 'A', 'B', 'C', 'D', 'E', 'F',
  }};
  for (std::uint32_t index = 0; index < 4096; ++index) {
    auto absent = target;
    absent[0] = 'N';
    absent[1] = hexDigits[(index >> 8u) & 0xFu];
    absent[2] = hexDigits[(index >> 4u) & 0xFu];
    absent[3] = hexDigits[index & 0xFu];
    iee::creature_sprite_x2::FrameHandle absentHandle{};
    absentBurstRejected &=
        !iee::creature_sprite_x2::contains_resource(0x6110, absent) &&
        !iee::creature_sprite_x2::resolve_frame(
            0x6110, absent, 0, 0, absentHandle);
  }
  expect_true(absentBurstRejected &&
                  iee::creature_sprite_x2::pending_catalog_loads() == 0 &&
                  iee::creature_sprite_x2::resident_catalog_metadata_bytes() == 0 &&
                  iee::creature_sprite_x2::resident_index_bytes() == 0,
              "Catalog V2 should reject an absent-resref burst with no queue, "
              "negative cache, shard scan, or resident growth");
  iee::creature_sprite_x2::FrameHandle v2MonsterHandle{};
  expect_true(await([&] {
                return iee::creature_sprite_x2::resolve_frame(
                    0xE400, catalogMonsterResref, 0, 0, v2MonsterHandle);
              }) &&
                  iee::creature_sprite_x2::resident_catalog_metadata_bytes() > 0 &&
                  iee::creature_sprite_x2::resident_catalog_metadata_bytes() <=
                      iee::creature_sprite_x2::kCatalogMetadataCacheBudgetBytes,
              "Catalog V2 should resolve one resref by loading only its indexed shard");
  expect_true(!iee::creature_sprite_x2::resolve_frame(
                  0x6110, catalogCharacterResref, 0, 0, characterHandle,
                  iee::creature_sprite_x2::FrameResolveMode::WaitForCharacterMetadata) &&
                  iee::creature_sprite_x2::pending_catalog_loads() == 0 &&
                  !iee::creature_sprite_x2::contains_resource(
                      0x6110, catalogCharacterResref) &&
                  iee::creature_sprite_x2::resolve_frame(
                      0xE400, catalogMonsterResref, 0, 0, v2MonsterHandle) &&
                  iee::creature_sprite_x2::ready(),
              "A missing V2 component should be quarantined without disabling an "
              "already validated animation");
  iee::creature_sprite_x2::release();

  auto invalidV2Digest = catalogV2;
  invalidV2Digest[72] ^= std::byte{1};
  write_file(catalogPath, invalidV2Digest);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "Catalog V2 should reject a modified resource directory digest");
  auto invalidV2RelationEntries = catalogV2Directory;
  invalidV2RelationEntries[0].componentIndex = 1;
  invalidV2RelationEntries[0].shardIndex = 1;
  write_file(catalogPath,
             make_catalog_v2(4, catalogAnimations,
                             {catalogCharacter, catalogMonster},
                             invalidV2RelationEntries));
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "Catalog V2 should reject an authenticated directory target whose "
              "component is not a member of the animation");
  write_file(root / digest_filename(catalogCharacter.sha256),
             catalogCharacter.registry);

  // Optional MDR1 startup hint: two lazy shards in one component, same contract
  // as the real five-shard dragon. Reuse authenticated directory encoding.
  const std::array<char, 8> mdrFirst{{'M', 'D', 'R', '1', '1', '1', '0', '0'}};
  const std::array<char, 8> mdrSecond{{'M', 'D', 'R', '1', '2', '1', '0', '0'}};
  const auto make_mdr_shard = [&](std::uint32_t scale, const std::array<char, 8>& resref) {
    auto shard = make_shard(scale, 'M');
    overwrite_u32(shard.registry, 20, 0xFFFFu);
    std::memcpy(shard.registry.data() + 24, resref.data(), resref.size());
    shard.sha256 = test_sha256(shard.registry);
    return shard;
  };
  const auto mdrFirstShard = make_mdr_shard(2, mdrFirst);
  const auto mdrSecondShard = make_mdr_shard(2, mdrSecond);
  const std::vector<TestCatalogDirectoryEntry> mdrDirectory{
      {0x1200, mdrFirst, 0, 0, 0}, {0x1200, mdrSecond, 0, 1, 0}};
  const auto mdrCatalog = add_catalog_v2_directory(
      make_grouped_component_catalog(2, 0x1200, 5, {mdrFirstShard, mdrSecondShard}),
      2, mdrDirectory);
  write_file(catalogPath, mdrCatalog);
  write_file(root / digest_filename(mdrFirstShard.sha256), mdrFirstShard.registry);
  write_file(root / digest_filename(mdrSecondShard.sha256), mdrSecondShard.registry);
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::resident_catalog_metadata_bytes() == 0 &&
                  iee::creature_sprite_x2::prefetch_mdr1_metadata() == 2 &&
                  iee::creature_sprite_x2::prefetch_mdr1_metadata() == 0 &&
                  await([&] { return iee::creature_sprite_x2::pending_catalog_loads() == 0; }),
              "MDR1 startup hint should queue each shard once and finish asynchronously");
  iee::creature_sprite_x2::FrameHandle mdrFirstHandle{}, mdrSecondHandle{};
  const auto prefetchedReads = iee::creature_sprite_x2::filesystem_access_count();
  expect_true(iee::creature_sprite_x2::resolve_frame(0x1200, mdrFirst, 0, 0, mdrFirstHandle) &&
                  iee::creature_sprite_x2::resolve_frame(0x1200, mdrSecond, 0, 0, mdrSecondHandle) &&
                  iee::creature_sprite_x2::resident_catalog_metadata_bytes() > 0 &&
                  iee::creature_sprite_x2::resident_index_bytes() == 0 &&
                  iee::creature_sprite_x2::prefetch_mdr1_metadata() == 0 &&
                  iee::creature_sprite_x2::pending_catalog_loads() == 0 &&
                  iee::creature_sprite_x2::filesystem_access_count() == prefetchedReads,
              "Both MDR1 groups should resolve immediately with no payload inflation or repeated I/O");
  iee::creature_sprite_x2::release();
  expect_true(iee::creature_sprite_x2::prefetch_mdr1_metadata() == 0 &&
                  iee::creature_sprite_x2::resident_catalog_metadata_bytes() == 0,
              "Released packs must not accept prefetch work or retain metadata");

  const auto posePlan = root / "pose.plan";
  const auto write_pose_plan = [&](bool matching) {
    std::ofstream out(posePlan, std::ios::binary | std::ios::trunc);
    out << "IEE-POSE-METADATA-1 AR0700 ";
    constexpr char digits[] = "0123456789abcdef";
    for (std::size_t offset = 72; offset < 104; ++offset) {
      auto byte = std::to_integer<unsigned>(mdrCatalog[offset]);
      if (!matching && offset == 72) byte ^= 1;
      out << digits[byte >> 4] << digits[byte & 15];
    }
    out << "\n1200 MDR11100\n";
  };
  expect_true(iee::creature_sprite_x2::prepare(root), "Prepare the pose plan catalog fixture");
  write_pose_plan(false);
  iee::creature_sprite_x2::configure_pose_metadata_plan(posePlan);
  iee::creature_sprite_x2::on_pose_metadata_area_request(true);
  expect_true(iee::creature_sprite_x2::pending_catalog_loads() == 0 &&
                  iee::creature_sprite_x2::resident_catalog_metadata_bytes() == 0,
              "A foreign directory digest must not queue pose metadata");
  write_pose_plan(true);
  iee::creature_sprite_x2::configure_pose_metadata_plan(posePlan);
  iee::creature_sprite_x2::on_pose_metadata_area_request(false);
  expect_true(iee::creature_sprite_x2::pending_catalog_loads() == 0 &&
                  iee::creature_sprite_x2::resident_catalog_metadata_bytes() == 0,
              "An unrelated area must not activate the pose plan");
  iee::creature_sprite_x2::on_pose_metadata_area_request(true);
  expect_true(await([&] { return iee::creature_sprite_x2::pending_catalog_loads() == 0; }) &&
                  iee::creature_sprite_x2::resolve_frame(0x1200, mdrFirst, 0, 0, mdrFirstHandle) &&
                  iee::creature_sprite_x2::resident_index_bytes() == 0,
              "AR0700 must make exact hinted metadata available without materializing its pixels");
  iee::creature_sprite_x2::release();

  const std::array<char, 8> walk{{'C', 'H', 'F', 'T', '1', 'G', '1', '\0'}};
  const std::array<char, 8> walkSplit{{'C', 'H', 'F', 'T', '1', 'G', '1', '7'}};
  const std::array<char, 8> otherArmorBase{{'C', 'H', 'F', 'T', '2', 'G', '1', '\0'}};
  const std::array<char, 8> otherArmor{{'C', 'H', 'F', 'T', '2', 'G', '1', '7'}};
  const auto walkShard = make_mdr_shard(2, walk);
  const auto walkSplitShard = make_mdr_shard(2, walkSplit);
  const auto otherArmorBaseShard = make_mdr_shard(2, otherArmorBase);
  const auto otherArmorShard = make_mdr_shard(2, otherArmor);
  write_file(catalogPath, make_catalog_v2(2, {{0x6310, 1, {0, 1, 2, 3}}},
      {walkShard, walkSplitShard, otherArmorBaseShard, otherArmorShard},
      {{0x6310, walk, 0, 0, 0}, {0x6310, walkSplit, 1, 1, 0},
       {0x6310, otherArmorBase, 2, 2, 0}, {0x6310, otherArmor, 3, 3, 0}}));
  write_file(root / digest_filename(walkShard.sha256), walkShard.registry);
  std::filesystem::remove(root / digest_filename(walkSplitShard.sha256), ec);
  std::filesystem::remove(root / digest_filename(otherArmorBaseShard.sha256), ec);
  std::filesystem::remove(root / digest_filename(otherArmorShard.sha256), ec);
  expect_true(iee::core::creature_motion_family("CHFT1G17") == "CHFT1G1" &&
                  iee::core::creature_motion_family("MGO1WKE") == "MGO1WK" &&
                  iee::core::creature_motion_family("CHFT1A1").empty(),
              "Motion family hints should recognize split and east variants only for supported groups");
  expect_true(iee::creature_sprite_x2::prepare(root), "Prepare native movement prefetch fixture");
  iee::creature_sprite_x2::prefetch_native_pose_metadata(0x6310, walk);
  expect_true(await([&] { return iee::creature_sprite_x2::pending_catalog_loads() == 0; }),
              "Limited native base pose hint should finish asynchronously");
  write_file(root / digest_filename(walkSplitShard.sha256), walkSplitShard.registry);
  expect_true(iee::creature_sprite_x2::resolve_frame(0x6310, walk, 0, 0, mdrFirstHandle,
                  iee::creature_sprite_x2::FrameResolveMode::WaitForRegisteredMetadata,
                  iee::creature_sprite_x2::FramePlaybackMode::Loop),
              "Visible render should warm its family even when its current pose was already resident");
  iee::creature_sprite_x2::prefetch_native_pose_metadata(0x6310, otherArmorBase);
  expect_true(await([&] { return iee::creature_sprite_x2::pending_catalog_loads() == 0; }),
              "Visible movement family should finish asynchronously");
  const auto walkPrefetchedReads = iee::creature_sprite_x2::filesystem_access_count();
  expect_true(iee::creature_sprite_x2::resolve_frame(0x6310, walk, 0, 0, mdrFirstHandle) &&
                  iee::creature_sprite_x2::resolve_frame(0x6310, walkSplit, 0, 0, mdrSecondHandle) &&
                  iee::creature_sprite_x2::resident_index_bytes() == 0 &&
                  iee::creature_sprite_x2::filesystem_access_count() == walkPrefetchedReads,
              "Actual visible walk should prefetch its split BAM metadata without payload I/O");
  write_file(root / digest_filename(otherArmorBaseShard.sha256), otherArmorBaseShard.registry);
  write_file(root / digest_filename(otherArmorShard.sha256), otherArmorShard.registry);
  expect_true(iee::creature_sprite_x2::resolve_frame(0x6310, otherArmorBase, 0, 0, mdrFirstHandle,
                  iee::creature_sprite_x2::FrameResolveMode::WaitForRegisteredMetadata,
                  iee::creature_sprite_x2::FramePlaybackMode::Loop) &&
                  await([&] { return iee::creature_sprite_x2::pending_catalog_loads() == 0; }) &&
                  iee::creature_sprite_x2::resolve_frame(0x6310, otherArmor, 0, 0, mdrSecondHandle),
              "Unseen armor must remain unprobed until its first cold render warms its own movement family");
  iee::creature_sprite_x2::release();

  const iee::core::CreaturePoseViewport poseViewport{100, 200, 900, 600};
  expect_true(poseViewport.nearby(100, 200) && poseViewport.nearby(1200, 500) &&
                  poseViewport.nearby(-200, 500) && !poseViewport.nearby(1301, 500) &&
                  !iee::core::CreaturePoseViewport{100, 200, 100, 600}.nearby(100, 200),
              "Camera neighborhood should admit actors just outside the world viewport, not distant actors");
  const std::array<char, 8> equippedWeapon{{'W', 'Q', 'L', 'B', 'S', 'G', '1', '\0'}};
  const auto weaponShard = make_mdr_shard(2, equippedWeapon);
  write_file(catalogPath, make_catalog_v2(2, {{0x6310, 1, {0, 1, 2, 3}}},
      {walkShard, walkSplitShard, otherArmorBaseShard, weaponShard},
      {{0x6310, walk, 0, 0, 0}, {0x6310, walkSplit, 1, 1, 0},
       {0x6310, otherArmorBase, 2, 2, 0}, {0x6310, equippedWeapon, 3, 3, 0}}));
  write_file(root / digest_filename(weaponShard.sha256), weaponShard.registry);
  std::filesystem::remove(root / digest_filename(otherArmorBaseShard.sha256), ec);
  expect_true(iee::creature_sprite_x2::prepare(root), "Prepare camera neighborhood fixture");
  const std::array nearLayers{walk, equippedWeapon};
  expect_true(iee::creature_sprite_x2::prefetch_nearby_pose_metadata(0x6310, nearLayers) == 2,
              "Nearby actor should queue both active layers before its movement alternatives");
  expect_true(await([&] { return iee::creature_sprite_x2::pending_catalog_loads() == 0; }),
              "Nearby actor body and equipped weapon should prefetch before its first draw");
  const auto nearReads = iee::creature_sprite_x2::filesystem_access_count();
  expect_true(iee::creature_sprite_x2::resolve_frame(0x6310, walk, 0, 0, mdrFirstHandle) &&
                  iee::creature_sprite_x2::resolve_frame(0x6310, walkSplit, 0, 0, mdrSecondHandle) &&
                  iee::creature_sprite_x2::resolve_frame(0x6310, equippedWeapon, 0, 0, v2MonsterHandle) &&
                  iee::creature_sprite_x2::filesystem_access_count() == nearReads &&
                  iee::creature_sprite_x2::resident_index_bytes() == 0,
              "Nearby equipped layers and movement alternatives should be ready with no frame payload I/O");
  write_file(root / digest_filename(otherArmorBaseShard.sha256), otherArmorBaseShard.registry);
  expect_true(await([&] {
                return iee::creature_sprite_x2::resolve_frame(0x6310, otherArmorBase, 0, 0, mdrFirstHandle);
              }), "Nearby prefetch must leave other equipment families unopened");
  iee::creature_sprite_x2::release();

  // An unrelated missing component must remain unopened by the startup hint.
  auto unrelatedResref = target;
  unrelatedResref[0] = 'U';
  const auto unrelatedShard = make_mdr_shard(2, unrelatedResref);
  write_file(catalogPath, make_catalog_v2(2, {{0x1200, 5, {0}}, {0x6110, 1, {1}}},
      {mdrFirstShard, unrelatedShard},
      {{0x1200, mdrFirst, 0, 0, 0}, {0x6110, unrelatedResref, 1, 1, 0}}));
  std::filesystem::remove(root / digest_filename(unrelatedShard.sha256), ec);
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::prefetch_mdr1_metadata() == 1 &&
                  await([&] { return iee::creature_sprite_x2::pending_catalog_loads() == 0; }) &&
                  iee::creature_sprite_x2::resolve_frame(0x1200, mdrFirst, 0, 0, mdrFirstHandle),
              "MDR1 prefetch should not depend on unrelated shard availability");
  // Creating the previously absent shard after prefetch proves it was not
  // opened/quarantined: its first explicit request must still succeed.
  write_file(root / digest_filename(unrelatedShard.sha256), unrelatedShard.registry);
  expect_true(await([&] {
                return iee::creature_sprite_x2::resolve_frame(
                    0x6110, unrelatedResref, 0, 0, v2MonsterHandle);
              }), "MDR1 prefetch must leave unrelated missing components unprobed");
  iee::creature_sprite_x2::release();

  auto foreignPrefix = mdrSecond;
  foreignPrefix[3] = '2';
  const auto foreignShard = make_mdr_shard(2, foreignPrefix);
  const std::vector<std::vector<std::byte>> rejectedPrefetchCatalogs{
      make_grouped_component_catalog(2, 0x1200, 5, {mdrFirstShard}), // V1
      make_catalog_v2(4, {{0x1200, 5, {0}}}, {make_mdr_shard(4, mdrFirst)},
                      {{0x1200, mdrFirst, 0, 0, 0}}),
      make_catalog_v2(2, {{0x6110, 1, {0}}}, {mdrFirstShard}, {{0x6110, mdrFirst, 0, 0, 0}}),
      add_catalog_v2_directory(
          make_grouped_component_catalog(2, 0x1200, 5, {mdrFirstShard, foreignShard}), 2,
          {{0x1200, mdrFirst, 0, 0, 0}, {0x1200, foreignPrefix, 0, 1, 0}}),
  };
  for (const auto& catalog : rejectedPrefetchCatalogs) {
    write_file(catalogPath, catalog);
    expect_true(iee::creature_sprite_x2::prepare(root) &&
                    iee::creature_sprite_x2::prefetch_mdr1_metadata() == 0 &&
                    iee::creature_sprite_x2::pending_catalog_loads() == 0 &&
                    iee::creature_sprite_x2::resident_catalog_metadata_bytes() == 0,
                "Startup hint must reject V1, x4, absent 0x1200 or a mixed MDR1/MDR2 component atomically");
    iee::creature_sprite_x2::release();
  }
  write_file(catalogPath, mdrCatalog);
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::prefetch_mdr1_metadata() == 2,
              "A new pack epoch should accept fresh MDR1 prefetch work");
  iee::creature_sprite_x2::release();
  expect_true(iee::creature_sprite_x2::pending_catalog_loads() == 0 &&
                  iee::creature_sprite_x2::resident_catalog_metadata_bytes() == 0,
              "Release must join/cancel in-flight prefetch without retaining the old pack");

  // V5 keeps V3's metadata layout but stores each frame independently. The
  // authenticated V2 directory routes directly to a shard, so startup and
  // resolution never have to inflate the rest of an animation.
  const auto write_v5_catalog_case = [&](std::uint32_t scale,
                                          const TestShard& shard,
                                          char marker) {
    auto resref = target;
    resref[0] = marker;
    const std::vector<TestCatalogAnimation> animations{
        {0x6110, 1, {0}},
    };
    const std::vector<TestCatalogDirectoryEntry> directory{
        {0x6110, resref, 0, 0, 0},
    };
    write_file(catalogPath,
               make_catalog_v2(scale, animations, {shard}, directory));
    write_file(root / digest_filename(shard.sha256), shard.registry);
    return resref;
  };
  const std::vector<std::uint8_t> v5LogicalX2(32u * 32u * 4u, 1);
  const auto v5StoredX2 = compress_xpress_huff(v5LogicalX2);
  expect_true(!v5StoredX2.empty() && v5StoredX2.size() < v5LogicalX2.size(),
              "The V5 x2 test frame should have a canonical XPRESS_HUFF payload");
  const auto v5X2 = make_v5_shard(
      2, 'P', 32, 32,
      iee::creature_sprite_x2::kRegistryFrameCodecXpressHuff,
      v5StoredX2, 2);
  const auto v5X2Resref = write_v5_catalog_case(2, v5X2, 'P');
  iee::creature_sprite_x2::FrameHandle v5X2First{};
  iee::creature_sprite_x2::FrameHandle v5X2Second{};
  expect_true(
      iee::creature_sprite_x2::prepare(root) &&
          iee::creature_sprite_x2::loaded_scale() == 2 &&
          iee::creature_sprite_x2::resident_index_bytes() == 0 &&
          await([&] {
            return iee::creature_sprite_x2::resolve_frame(
                0x6110, v5X2Resref, 0, 0, v5X2First);
          }) &&
          iee::creature_sprite_x2::resident_index_bytes() == 0 &&
          iee::creature_sprite_x2::ensure_frame_payload_available(v5X2First) &&
          iee::creature_sprite_x2::resident_index_bytes() ==
              v5LogicalX2.size() &&
          iee::creature_sprite_x2::resolve_frame(
              0x6110, v5X2Resref, 0, 1, v5X2Second) &&
          iee::creature_sprite_x2::resident_index_bytes() ==
              v5LogicalX2.size() &&
          iee::creature_sprite_x2::ensure_frame_payload_available(v5X2Second) &&
          iee::creature_sprite_x2::resident_index_bytes() ==
              v5LogicalX2.size() * 2 &&
          iee::creature_sprite_x2::resident_index_bytes() <=
              iee::creature_sprite_x2::kLazyIndexCacheBudgetBytes,
      "V5 x2 should decompress exactly one requested frame into the bounded LRU");
  const auto hotFilesystemAccesses =
      iee::creature_sprite_x2::filesystem_access_count();
  bool hotFrameStayedResident = true;
  for (std::uint32_t iteration = 0; iteration < 512; ++iteration) {
    iee::creature_sprite_x2::FrameHandle hotHandle{};
    hotFrameStayedResident &=
        iee::creature_sprite_x2::contains_resource(0x6110, v5X2Resref) &&
        iee::creature_sprite_x2::resolve_frame(
            0x6110, v5X2Resref, 0, 0, hotHandle) &&
        iee::creature_sprite_x2::ensure_frame_payload_available(hotHandle);
  }
  expect_true(hotFrameStayedResident &&
                  iee::creature_sprite_x2::filesystem_access_count() ==
                      hotFilesystemAccesses,
              "A hot V5 frame should perform zero catalog stat/open or shard reread");
  iee::creature_sprite_x2::release();

  const std::vector<std::uint8_t> v5LogicalX4(16u * 16u * 16u, 1);
  const auto v5StoredX4 = compress_xpress_huff(v5LogicalX4);
  expect_true(!v5StoredX4.empty() && v5StoredX4.size() < v5LogicalX4.size(),
              "The V5 x4 test frame should have a canonical XPRESS_HUFF payload");
  const auto v5X4 = make_v5_shard(
      4, 'Q', 16, 16,
      iee::creature_sprite_x2::kRegistryFrameCodecXpressHuff,
      v5StoredX4);
  const auto v5X4Resref = write_v5_catalog_case(4, v5X4, 'Q');
  iee::creature_sprite_x2::FrameHandle v5X4Handle{};
  expect_true(
      iee::creature_sprite_x2::prepare(root) &&
          iee::creature_sprite_x2::loaded_scale() == 4 &&
          await([&] {
            return iee::creature_sprite_x2::resolve_frame(
                0x6110, v5X4Resref, 0, 0, v5X4Handle);
          }) &&
          iee::creature_sprite_x2::resident_index_bytes() == 0 &&
          iee::creature_sprite_x2::ensure_frame_payload_available(v5X4Handle) &&
          iee::creature_sprite_x2::resident_index_bytes() ==
              v5LogicalX4.size(),
      "V5 should support independently compressed x4 catalog frames");
  iee::creature_sprite_x2::release();

  // The Character render path waits for its exact cold V2 resource instead
  // of returning false until a later draw. Cover body/equipment, both scales,
  // unrelated native actors, and a hot call with no new filesystem work.
  for (const auto scale : {2u, 4u}) {
    const std::vector<std::uint8_t> indices(16u * 16u * scale * scale, 1);
    const auto stored = compress_xpress_huff(indices);
    std::vector<TestShard> layers;
    std::vector<TestCatalogDirectoryEntry> directory;
    for (std::uint32_t layer = 0; layer < 4; ++layer) {
      const char marker = static_cast<char>('A' + layer);
      layers.push_back(make_v5_shard(
          scale, marker, 16, 16,
          iee::creature_sprite_x2::kRegistryFrameCodecXpressHuff, stored));
      auto resref = target;
      resref[0] = marker;
      directory.push_back({0x6110, resref, layer, layer, 0});
      write_file(root / digest_filename(layers.back().sha256), layers.back().registry);
    }
    write_file(catalogPath, make_catalog_v2(
        scale, {{0x6110, 1, {0, 1, 2, 3}}}, layers, directory));
    expect_true(iee::creature_sprite_x2::prepare(root) &&
                    iee::creature_sprite_x2::resident_catalog_metadata_bytes() == 0,
                "The cold Character test must begin with no resident layer metadata");
    std::array<iee::creature_sprite_x2::FrameHandle, 4> handles{};
    bool firstDrawReady = true;
    for (std::size_t layer = 0; layer < handles.size(); ++layer) {
      firstDrawReady &= iee::creature_sprite_x2::resolve_frame(
          0x6110, directory[layer].resref, 0, 0, handles[layer],
          iee::creature_sprite_x2::FrameResolveMode::WaitForCharacterMetadata);
    }
    expect_true(firstDrawReady &&
                    iee::creature_sprite_x2::pending_catalog_loads() == 0 &&
                    iee::creature_sprite_x2::resident_index_bytes() == 0 &&
                    iee::creature_sprite_x2::resident_catalog_metadata_bytes() <=
                        iee::creature_sprite_x2::kCatalogMetadataCacheBudgetBytes,
                "All four cold x2/x4 layers must resolve on their first render call "
                "without inflating their payloads or the entire catalog");
    const auto accesses = iee::creature_sprite_x2::filesystem_access_count();
    iee::creature_sprite_x2::FrameHandle repeated{};
    auto absent = target;
    absent[0] = 'Z';
    expect_true(iee::creature_sprite_x2::resolve_frame(
                    0x6110, directory[0].resref, 0, 0, repeated,
                    iee::creature_sprite_x2::FrameResolveMode::WaitForCharacterMetadata) &&
                    repeated == handles[0] &&
                    !iee::creature_sprite_x2::resolve_frame(
                        0x6010, directory[0].resref, 0, 0, repeated,
                        iee::creature_sprite_x2::FrameResolveMode::WaitForCharacterMetadata) &&
                    !iee::creature_sprite_x2::resolve_frame(
                        0x6110, absent, 0, 0, repeated,
                        iee::creature_sprite_x2::FrameResolveMode::WaitForCharacterMetadata) &&
                    !iee::creature_sprite_x2::resolve_frame(
                        0x6110, directory[0].resref, 0, 1, repeated,
                        iee::creature_sprite_x2::FrameResolveMode::WaitForCharacterMetadata) &&
                    iee::creature_sprite_x2::pending_catalog_loads() == 0 &&
                    iee::creature_sprite_x2::filesystem_access_count() == accesses,
                "Hot render resolution stays filesystem-free; Garlena, absent "
                "resources and invalid slots keep their native fallback");
    iee::creature_sprite_x2::release();
  }

  const std::vector<std::uint8_t> v5RawIndices(16u * 16u * 4u, 1);
  const auto v5Raw = make_v5_shard(
      2, 'R', 16, 16,
      iee::creature_sprite_x2::kRegistryFrameCodecRaw, v5RawIndices);
  const auto v5RawResref = write_v5_catalog_case(2, v5Raw, 'R');
  iee::creature_sprite_x2::FrameHandle v5RawHandle{};
  expect_true(
      iee::creature_sprite_x2::prepare(root) &&
          await([&] {
            return iee::creature_sprite_x2::resolve_frame(
                0x6110, v5RawResref, 0, 0, v5RawHandle);
          }) &&
          iee::creature_sprite_x2::ensure_frame_payload_available(v5RawHandle) &&
          iee::creature_sprite_x2::resident_index_bytes() ==
              v5RawIndices.size(),
      "V5 codec 0 should retain an exact raw-frame fallback");
  iee::creature_sprite_x2::release();

  // Digest verification is over stored bytes, before decompression, even when
  // a same-size replacement preserves the weak file identity.
  write_v5_catalog_case(4, v5X4, 'Q');
  expect_true(iee::creature_sprite_x2::prepare(root),
              "V5 should prepare before stored-block identity testing");
  iee::creature_sprite_x2::FrameHandle changedV5Handle{};
  expect_true(await([&] {
                return iee::creature_sprite_x2::resolve_frame(
                    0x6110, v5X4Resref, 0, 0, changedV5Handle);
              }),
              "V5 metadata should resolve before its payload is materialized");
  const auto v5X4Path = root / digest_filename(v5X4.sha256);
  const auto v5X4Stamp = std::filesystem::last_write_time(v5X4Path);
  auto changedV5Registry = v5X4.registry;
  changedV5Registry[600] ^= std::byte{1};
  const auto changedV5Written = write_file(v5X4Path, changedV5Registry);
  std::filesystem::last_write_time(v5X4Path, v5X4Stamp);
  expect_true(!changedV5Written &&
                  iee::creature_sprite_x2::ensure_frame_payload_available(
                      changedV5Handle) &&
                  iee::creature_sprite_x2::ready(),
              "A resident V5 shard lease should reject payload replacement and "
              "retain its validated frame");
  iee::creature_sprite_x2::release();
  write_file(v5X4Path, v5X4.registry);

  // A fully rehashed but malformed compressed stream reaches the decoder and
  // must still fail closed; compressed palette representatives are checked on
  // the exact decompressed output.
  const std::vector<std::uint8_t> malformedV5Stored(v5StoredX4.size(), 0);
  const auto malformedV5 = make_v5_shard(
      4, 'U', 16, 16,
      iee::creature_sprite_x2::kRegistryFrameCodecXpressHuff,
      malformedV5Stored);
  auto malformedV5Resref = target;
  malformedV5Resref[0] = 'U';
  const std::vector<TestCatalogAnimation> isolatedV5Animation{
      {0x6110, 1, {0, 1}},
  };
  const std::vector<TestCatalogDirectoryEntry> isolatedV5Directory{
      {0x6110, v5X4Resref, 0, 0, 0},
      {0x6110, malformedV5Resref, 1, 1, 0},
  };
  write_file(catalogPath,
             make_catalog_v2(4, isolatedV5Animation,
                             {v5X4, malformedV5}, isolatedV5Directory));
  write_file(root / digest_filename(v5X4.sha256), v5X4.registry);
  write_file(root / digest_filename(malformedV5.sha256),
             malformedV5.registry);
  iee::creature_sprite_x2::FrameHandle survivingV5Handle{};
  iee::creature_sprite_x2::FrameHandle malformedV5Handle{};
  expect_true(
      iee::creature_sprite_x2::prepare(root) &&
          await([&] {
            return iee::creature_sprite_x2::resolve_frame(
                0x6110, v5X4Resref, 0, 0, survivingV5Handle);
          }) &&
          iee::creature_sprite_x2::ensure_frame_payload_available(
              survivingV5Handle) &&
          await([&] {
            return iee::creature_sprite_x2::resolve_frame(
                0x6110, malformedV5Resref, 0, 0, malformedV5Handle);
          }) &&
          !iee::creature_sprite_x2::ensure_frame_payload_available(
              malformedV5Handle) &&
          iee::creature_sprite_x2::resident_index_bytes() ==
              v5LogicalX4.size() &&
          iee::creature_sprite_x2::ensure_frame_payload_available(
              survivingV5Handle) &&
          iee::creature_sprite_x2::ready(),
      "Malformed XPRESS_HUFF bytes should quarantine only their shard and "
      "preserve an unrelated frame cache");
  iee::creature_sprite_x2::release();

  const std::vector<std::uint8_t> unrepresentedLogical(v5LogicalX2.size(), 2);
  const auto unrepresentedStored = compress_xpress_huff(unrepresentedLogical);
  const auto unrepresentedV5 = make_v5_shard(
      2, 'V', 32, 32,
      iee::creature_sprite_x2::kRegistryFrameCodecXpressHuff,
      unrepresentedStored);
  const auto unrepresentedResref =
      write_v5_catalog_case(2, unrepresentedV5, 'V');
  iee::creature_sprite_x2::FrameHandle unrepresentedHandle{};
  expect_true(
      iee::creature_sprite_x2::prepare(root) &&
          await([&] {
            return iee::creature_sprite_x2::resolve_frame(
                0x6110, unrepresentedResref, 0, 0,
                unrepresentedHandle);
          }) &&
          !iee::creature_sprite_x2::ensure_frame_payload_available(
              unrepresentedHandle) &&
          iee::creature_sprite_x2::ready(),
      "V5 should validate palette representatives after decompression");
  iee::creature_sprite_x2::release();

  const auto expect_v5_metadata_quarantine = [&](const TestShard& shard,
                                                  std::uint32_t scale,
                                                  char marker) {
    const auto resref = write_v5_catalog_case(scale, shard, marker);
    if (!iee::creature_sprite_x2::prepare(root)) return false;
    (void)iee::creature_sprite_x2::contains_resource(0x6110, resref);
    const auto quarantined = await([&] {
      return iee::creature_sprite_x2::pending_catalog_loads() == 0;
    }) && !iee::creature_sprite_x2::contains_resource(0x6110, resref) &&
        iee::creature_sprite_x2::ready();
    iee::creature_sprite_x2::release();
    return quarantined;
  };
  const auto unknownCodecV5 = make_v5_shard(2, 'W', 32, 32, 2,
                                             v5StoredX2);
  expect_true(expect_v5_metadata_quarantine(unknownCodecV5, 2, 'W'),
              "V5 should quarantine an unknown frame codec on demand");
  const auto reservedV5 = make_v5_shard(
      2, 'X', 32, 32,
      iee::creature_sprite_x2::kRegistryFrameCodecXpressHuff,
      v5StoredX2, 1, std::nullopt,
      {std::byte{1}, std::byte{0}});
  expect_true(expect_v5_metadata_quarantine(reservedV5, 2, 'X'),
              "V5 should reject nonzero reserved frame bytes");
  const auto noncanonicalCompressedV5 = make_v5_shard(
      2, 'Y', 32, 32,
      iee::creature_sprite_x2::kRegistryFrameCodecXpressHuff,
      v5LogicalX2);
  expect_true(expect_v5_metadata_quarantine(noncanonicalCompressedV5, 2, 'Y'),
              "V5 XPRESS_HUFF storage must be smaller than its logical frame");
  const auto shortRawV5 = make_v5_shard(
      2, 'Z', 32, 32,
      iee::creature_sprite_x2::kRegistryFrameCodecRaw, v5StoredX2);
  expect_true(expect_v5_metadata_quarantine(shortRawV5, 2, 'Z'),
              "V5 raw storage must exactly match its logical frame size");
  const auto truncatedV5 = make_v5_shard(
      2, 'J', 32, 32,
      iee::creature_sprite_x2::kRegistryFrameCodecXpressHuff,
      v5StoredX2, 1,
      static_cast<std::uint32_t>(v5StoredX2.size() + 1024));
  expect_true(expect_v5_metadata_quarantine(truncatedV5, 2, 'J'),
              "V5 should quarantine a truncated stored frame range");
  const std::vector<std::uint8_t> oneStoredByte{1};
  const auto bombV5 = make_v5_shard(
      4, 'K', 3000, 3000,
      iee::creature_sprite_x2::kRegistryFrameCodecXpressHuff,
      oneStoredByte);
  expect_true(expect_v5_metadata_quarantine(bombV5, 4, 'K'),
              "V5 should reject a decompression bomb above the frame-cache bound "
              "before allocation");
  const auto oversizedV5 = make_v5_shard(
      4, 'L', 65535, 65535,
      iee::creature_sprite_x2::kRegistryFrameCodecXpressHuff,
      oneStoredByte);
  write_v5_catalog_case(4, oversizedV5, 'L');
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "V5 logical byte totals above the scale-specific shard bound should "
              "fail at catalog validation");

  // V5 is intentionally unavailable through legacy monolith/set discovery;
  // those paths keep their V3/V4 contracts and cannot bypass Catalog V2.
  write_file(catalogPath,
             make_catalog(2, {{0x6110, 1, {0}}}, {v5X2}));
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A Catalog V1 manifest must reject compressed logical/physical totals");
  std::filesystem::remove(catalogPath, ec);
  std::filesystem::remove(setPath, ec);
  write_file(xnPath, v5Raw.registry);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A V5 registry must never activate as a monolith");
  write_set_case(2, {v5Raw});
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A V5 registry must never activate through a standard registry-set");
  std::filesystem::remove(setPath, ec);

  write_file(catalogPath,
             make_grouped_component_catalog(
                 4, 0x6110, 1, {catalogCharacter, catalogMonster}));
  write_file(root / digest_filename(catalogCharacter.sha256),
             catalogCharacter.registry);
  write_file(root / digest_filename(catalogMonster.sha256),
             catalogMonster.registry);
  expect_true(
      iee::creature_sprite_x2::prepare(root) &&
          iee::creature_sprite_x2::target_animation_id() == 0x6110 &&
          await([&] {
            return iee::creature_sprite_x2::contains_resource(
                0x6110, catalogCharacterResref);
          }) &&
          await([&] {
            return iee::creature_sprite_x2::contains_resource(
                0x6110, catalogMonsterResref);
          }),
      "One catalog component should bind multiple ordered shards to one animation");
  iee::creature_sprite_x2::release();

  const auto catalogX2 = [&] {
    TestShard shard;
    shard.registry = make_registry(xnMagic, 3, 2, 0xFFFFu, 1, 0, 'X');
    shard.resourceCount = 1;
    shard.frameCount = 1;
    shard.indexBytes = 4;
    shard.sha256 = test_sha256(shard.registry);
    return shard;
  }();
  auto catalogX2Resref = target;
  catalogX2Resref[0] = 'X';
  write_file(catalogPath,
             make_grouped_component_catalog(2, 0x6110, 1, {catalogX2}));
  write_file(root / digest_filename(catalogX2.sha256), catalogX2.registry);
  iee::creature_sprite_x2::FrameHandle catalogX2Handle{};
  expect_true(
      iee::creature_sprite_x2::prepare(root) &&
          iee::creature_sprite_x2::loaded_scale() == 2 &&
          await([&] {
            return iee::creature_sprite_x2::resolve_frame(
                0x6110, catalogX2Resref, 0, 0, catalogX2Handle);
          }) &&
          iee::creature_sprite_x2::ensure_frame_payload_available(
              catalogX2Handle) &&
          iee::creature_sprite_x2::resident_index_bytes() == 4,
      "A single-animation x2 catalog should preserve compatibility and lazy payloads");
  iee::creature_sprite_x2::release();

  const std::vector<TestCatalogAnimation> sharedComponentAnimations{
      {0x6110, 1, {0}},
      {0xE400, 2, {0}},
  };
  write_catalog_case(4, sharedComponentAnimations, {catalogCharacter});
  expect_true(
      iee::creature_sprite_x2::prepare(root) &&
          await([&] {
            return iee::creature_sprite_x2::contains_resource(
                0x6110, catalogCharacterResref);
          }) &&
          await([&] {
            return iee::creature_sprite_x2::contains_resource(
                0xE400, catalogCharacterResref);
          }),
      "Two animations should be allowed to share one immutable component");
  iee::creature_sprite_x2::FrameHandle sharedCharacterHandle{};
  iee::creature_sprite_x2::FrameHandle sharedMonsterHandle{};
  expect_true(
      await([&] {
        return iee::creature_sprite_x2::resolve_frame(
            0x6110, catalogCharacterResref, 0, 0, sharedCharacterHandle);
      }) &&
          await([&] {
            return iee::creature_sprite_x2::resolve_frame(
                0xE400, catalogCharacterResref, 0, 0,
                sharedMonsterHandle);
          }) &&
          sharedCharacterHandle.animationId == 0x6110 &&
          sharedMonsterHandle.animationId == 0xE400 &&
          sharedCharacterHandle.resourceIndex ==
              sharedMonsterHandle.resourceIndex &&
          sharedCharacterHandle.frameIndex == sharedMonsterHandle.frameIndex &&
          sharedCharacterHandle != sharedMonsterHandle,
      "A shared resref/frame should retain distinct animation-scoped handles for QA");
  iee::creature_sprite_x2::FrameHandle changedShardHandle{};
  expect_true(await([&] {
                return iee::creature_sprite_x2::resolve_frame(
                    0x6110, catalogCharacterResref, 0, 0,
                    changedShardHandle);
              }),
              "A shared catalog component should resolve before identity testing");
  const auto activeShardPath =
      root / digest_filename(catalogCharacter.sha256);
  const auto activeShardStamp = std::filesystem::last_write_time(activeShardPath);
  auto changedActiveShard = catalogCharacter.registry;
  changedActiveShard[changedActiveShard.size() - 9] = std::byte{2};
  const auto changedActiveShardWritten =
      write_file(activeShardPath, changedActiveShard);
  std::filesystem::last_write_time(activeShardPath, activeShardStamp);
  expect_true(
      !changedActiveShardWritten &&
          std::filesystem::file_size(activeShardPath) ==
              catalogCharacter.registry.size() &&
          std::filesystem::last_write_time(activeShardPath) == activeShardStamp,
      "A resident catalog shard lease should reject same-identity replacement");
  expect_true(iee::creature_sprite_x2::ensure_frame_payload_available(
                  changedShardHandle) &&
                   iee::creature_sprite_x2::ready(),
               "A blocked shard replacement should preserve the validated lazy frame");
  iee::creature_sprite_x2::release();
  write_file(activeShardPath, catalogCharacter.registry);

  // Component materialization rechecks the whole shard cryptographically,
  // even when an attacker preserves the size/mtime identity used by polling.
  expect_true(iee::creature_sprite_x2::prepare(root),
              "The catalog should prepare before the materialization mutation test");
  const auto materializationStamp =
      std::filesystem::last_write_time(activeShardPath);
  auto changedBeforeMaterialization = catalogCharacter.registry;
  changedBeforeMaterialization[32] ^= std::byte{1};
  write_file(activeShardPath, changedBeforeMaterialization);
  std::filesystem::last_write_time(activeShardPath, materializationStamp);
  (void)iee::creature_sprite_x2::contains_resource(
      0x6110, catalogCharacterResref);
  expect_true(
      await([&] {
        return iee::creature_sprite_x2::pending_catalog_loads() == 0;
      }) &&
          std::filesystem::last_write_time(activeShardPath) ==
              materializationStamp &&
          !iee::creature_sprite_x2::contains_resource(
              0x6110, catalogCharacterResref) &&
          iee::creature_sprite_x2::ready(),
      "A same-size, same-timestamp shard mutation should fail SHA-256/CRC-32 "
      "revalidation before component materialization");
  iee::creature_sprite_x2::release();
  write_file(activeShardPath, catalogCharacter.registry);

  const auto animationBytes = catalogAnimations.size() * 16;
  const auto membershipBytes = std::size_t{2} * sizeof(std::uint32_t);
  const auto componentTableOffset = std::size_t{64} + animationBytes + membershipBytes;
  const auto shardTableOffset = componentTableOffset + std::size_t{2} * 72;

  auto duplicateResrefShard = catalogCharacter;
  duplicateResrefShard.registry[32] ^= std::byte{1};
  duplicateResrefShard.sha256 = test_sha256(duplicateResrefShard.registry);
  const std::vector<TestCatalogAnimation> duplicateResrefAnimation{
      {0x6110, 1, {0, 1}},
  };
  write_catalog_case(4, duplicateResrefAnimation,
                     {catalogCharacter, duplicateResrefShard});
  expect_true(iee::creature_sprite_x2::prepare(root),
              "A V1 catalog should activate without scanning duplicate shard content");
  (void)iee::creature_sprite_x2::contains_resource(
      0x6110, catalogCharacterResref);
  expect_true(await([&] {
                return iee::creature_sprite_x2::pending_catalog_loads() == 0;
              }) &&
                  !iee::creature_sprite_x2::contains_resource(
                      0x6110, catalogCharacterResref) &&
                  iee::creature_sprite_x2::ready(),
              "A duplicate V1 resref should quarantine only its components on demand");
  iee::creature_sprite_x2::release();

  const auto catalogGenericMonster = [&] {
    TestShard shard;
    shard.registry = make_registry(xnMagic, 3, 4, 0xFFFFu, 1, 0, 'G');
    shard.resourceCount = 1;
    shard.frameCount = 1;
    shard.indexBytes = 16;
    shard.sha256 = test_sha256(shard.registry);
    return shard;
  }();
  const std::vector<TestCatalogAnimation> genericMonsterAnimation{
      {0x7F07, 3, {0}},
  };
  auto genericMonsterResref = target;
  genericMonsterResref[0] = 'G';
  write_catalog_case(4, genericMonsterAnimation, {catalogGenericMonster});
  expect_true(
      iee::creature_sprite_x2::prepare(root) &&
          iee::creature_sprite_x2::contains_animation(0x7F07) &&
          iee::creature_sprite_x2::animation_targets_monster(0x7F07) &&
          !iee::creature_sprite_x2::animation_targets_character(0x7F07) &&
          !iee::creature_sprite_x2::animation_targets_monster_icewind(0x7F07) &&
          iee::creature_sprite_x2::targets_monster() &&
          !iee::creature_sprite_x2::targets_character() &&
          !iee::creature_sprite_x2::targets_monster_icewind() &&
          await([&] {
            return iee::creature_sprite_x2::contains_resource(
                0x7F07, genericMonsterResref);
          }),
      "A 0x7000 catalog should select only the generic Monster owner scope");
  iee::creature_sprite_x2::release();
  expect_true(!iee::creature_sprite_x2::targets_monster() &&
                  !iee::creature_sprite_x2::animation_targets_monster(0x7F07),
              "Releasing a generic Monster catalog should clear its owner scope");

  const std::vector<TestCatalogAnimation> multipartAnimations{
      {0x1000, 4, {0}},
      {0x1200, 5, {1}},
      {0x1300, 5, {1}},
  };
  write_catalog_case(4, multipartAnimations,
                     {catalogCharacter, catalogMonster});
  expect_true(
      iee::creature_sprite_x2::prepare(root) &&
          iee::creature_sprite_x2::animation_targets_monster_quadrant(0x1000) &&
          !iee::creature_sprite_x2::animation_targets_multi_new(0x1000) &&
          iee::creature_sprite_x2::animation_targets_multi_new(0x1200) &&
          iee::creature_sprite_x2::animation_targets_multi_new(0x1300) &&
          !iee::creature_sprite_x2::animation_targets_monster_quadrant(0x1200) &&
          iee::creature_sprite_x2::targets_monster_quadrant() &&
          iee::creature_sprite_x2::targets_multi_new() &&
          !iee::creature_sprite_x2::targets_character() &&
          !iee::creature_sprite_x2::targets_monster() &&
          !iee::creature_sprite_x2::targets_monster_icewind(),
      "A 0x1000 catalog should keep MonsterQuadrant and MultiNew owner scopes distinct");
  iee::creature_sprite_x2::release();
  expect_true(!iee::creature_sprite_x2::targets_monster_quadrant() &&
                  !iee::creature_sprite_x2::targets_multi_new() &&
                  !iee::creature_sprite_x2::animation_targets_monster_quadrant(0x1000) &&
                  !iee::creature_sprite_x2::animation_targets_multi_new(0x1200),
              "Releasing a multipart catalog should clear both new owner scopes");

  std::filesystem::remove(catalogPath, ec);
  std::filesystem::remove(setPath, ec);
  write_file(xnPath, make_registry(xnMagic, 3, 4, 0x1000));
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::targets_monster_quadrant() &&
                  iee::creature_sprite_x2::animation_targets_monster_quadrant(0x1000) &&
                  !iee::creature_sprite_x2::targets_multi_new(),
              "A legacy monolithic 0x1000 pack should derive MonsterQuadrant ownership");
  iee::creature_sprite_x2::release();
  write_file(xnPath, make_registry(xnMagic, 3, 4, 0x1200));
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::targets_multi_new() &&
                  iee::creature_sprite_x2::animation_targets_multi_new(0x1200) &&
                  !iee::creature_sprite_x2::targets_monster_quadrant(),
              "A legacy monolithic 0x1200 pack should derive MultiNew ownership");
  iee::creature_sprite_x2::release();

  auto invalidOwner =
      make_catalog(4, catalogAnimations, {catalogCharacter, catalogMonster});
  overwrite_u32(invalidOwner, 64 + sizeof(std::uint32_t), 6);
  write_file(catalogPath, invalidOwner);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "An unknown catalog owner should fail closed");

  const std::vector<TestCatalogAnimation> wrongMultipartClass{
      {0x1200, 4, {0}},
  };
  write_catalog_case(4, wrongMultipartClass, {catalogCharacter});
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A MonsterQuadrant owner on a MultiNew animation should fail closed");

  const std::vector<TestCatalogAnimation> unknownQuadrantId{
      {0x1001, 4, {0}},
  };
  write_catalog_case(4, unknownQuadrantId, {catalogCharacter});
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "MonsterQuadrant ownership must not accept the whole 0x1000 nibble");

  const std::vector<TestCatalogAnimation> unknownMultiNewId{
      {0x1301, 5, {0}},
  };
  write_catalog_case(4, unknownMultiNewId, {catalogCharacter});
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "MultiNew ownership must not accept the whole 0x1000 nibble");

  auto wrongFamilyOwner =
      make_catalog(4, catalogAnimations, {catalogCharacter, catalogMonster});
  overwrite_u32(wrongFamilyOwner, 64 + sizeof(std::uint32_t), 2);
  write_file(catalogPath, wrongFamilyOwner);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A MonsterIcewind owner on a Character animation family should fail "
              "closed");

  auto wrongGenericMonsterFamilyOwner =
      make_catalog(4, catalogAnimations, {catalogCharacter, catalogMonster});
  overwrite_u32(wrongGenericMonsterFamilyOwner,
                64 + sizeof(std::uint32_t), 3);
  write_file(catalogPath, wrongGenericMonsterFamilyOwner);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A generic Monster owner on a Character animation family should fail "
              "closed");

  const std::vector<TestCatalogAnimation> reversedAnimations{
      {0xE400, 2, {1}},
      {0x6110, 1, {0}},
  };
  write_catalog_case(4, reversedAnimations,
                     {catalogCharacter, catalogMonster});
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "Catalog animation ids should be strictly increasing");

  auto permutedMembershipRanges =
      make_catalog(4, catalogAnimations, {catalogCharacter, catalogMonster});
  overwrite_u32(permutedMembershipRanges, 64 + 8, 1);
  overwrite_u32(permutedMembershipRanges, 64 + 16 + 8, 0);
  write_file(catalogPath, permutedMembershipRanges);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "Animation membership ranges should be one canonical ordered partition");

  const std::vector<TestCatalogAnimation> permutedMemberships{
      {0x6110, 1, {1, 0}},
  };
  write_catalog_case(4, permutedMemberships,
                     {catalogCharacter, catalogMonster});
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "Component memberships should be sorted, unique, and canonical");

  auto duplicateAnimationId =
      make_catalog(4, catalogAnimations, {catalogCharacter, catalogMonster});
  overwrite_u32(duplicateAnimationId, 64 + 16, 0x6110);
  write_file(catalogPath, duplicateAnimationId);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A duplicate catalog animation id should fail closed");

  auto permutedShardRanges =
      make_catalog(4, catalogAnimations, {catalogCharacter, catalogMonster});
  overwrite_u32(permutedShardRanges, componentTableOffset + 32, 1);
  overwrite_u32(permutedShardRanges, componentTableOffset + 72 + 32, 0);
  write_file(catalogPath, permutedShardRanges);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "Component shard ranges should form one canonical ordered partition");

  auto invalidRelation =
      make_catalog(4, catalogAnimations, {catalogCharacter, catalogMonster});
  overwrite_u32(invalidRelation, 64 + animationBytes, 2);
  write_file(catalogPath, invalidRelation);
  expect_true(!iee::creature_sprite_x2::prepare(root) &&
                  !iee::creature_sprite_x2::ready(),
              "An out-of-range catalog membership should fail closed without using the set");

  auto invalidComponentHash =
      make_catalog(4, catalogAnimations, {catalogCharacter, catalogMonster});
  invalidComponentHash[componentTableOffset] ^= std::byte{1};
  write_file(catalogPath, invalidComponentHash);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A catalog component digest mismatch should fail closed");

  auto invalidCatalogCrc =
      make_catalog(4, catalogAnimations, {catalogCharacter, catalogMonster});
  overwrite_u32(invalidCatalogCrc, shardTableOffset + 32,
                test_crc32(catalogCharacter.registry) ^ 1u);
  const auto crcComponentDigest = make_component_digest_from_entry(
      4, invalidCatalogCrc.data() + shardTableOffset, 64);
  std::memcpy(invalidCatalogCrc.data() + componentTableOffset,
              crcComponentDigest.data(), crcComponentDigest.size());
  write_file(catalogPath, invalidCatalogCrc);
  expect_true(iee::creature_sprite_x2::prepare(root),
              "Catalog activation must not hash a shard with a stale CRC");
  (void)iee::creature_sprite_x2::contains_resource(
      0x6110, catalogCharacterResref);
  expect_true(await([&] {
                return iee::creature_sprite_x2::pending_catalog_loads() == 0;
              }) &&
                  !iee::creature_sprite_x2::contains_resource(
                      0x6110, catalogCharacterResref) &&
                  iee::creature_sprite_x2::ready(),
              "A stale shard CRC should fail closed at component scope on demand");
  iee::creature_sprite_x2::release();

  auto changedCatalogShard = catalogCharacter.registry;
  changedCatalogShard[32] ^= std::byte{1};
  auto staleCatalogSha =
      make_catalog(4, catalogAnimations, {catalogCharacter, catalogMonster});
  overwrite_u32(staleCatalogSha, shardTableOffset + 32,
                test_crc32(changedCatalogShard));
  const auto staleShaComponentDigest = make_component_digest_from_entry(
      4, staleCatalogSha.data() + shardTableOffset, 64);
  std::memcpy(staleCatalogSha.data() + componentTableOffset,
              staleShaComponentDigest.data(), staleShaComponentDigest.size());
  write_file(catalogPath, staleCatalogSha);
  write_file(root / digest_filename(catalogCharacter.sha256), changedCatalogShard);
  expect_true(iee::creature_sprite_x2::prepare(root),
              "Catalog activation must remain independent from stale shard SHA bytes");
  (void)iee::creature_sprite_x2::contains_resource(
      0x6110, catalogCharacterResref);
  expect_true(await([&] {
                return iee::creature_sprite_x2::pending_catalog_loads() == 0;
              }) &&
                  !iee::creature_sprite_x2::contains_resource(
                      0x6110, catalogCharacterResref) &&
                  iee::creature_sprite_x2::ready(),
              "A stale shard SHA-256 should quarantine its component on demand");
  iee::creature_sprite_x2::release();

  auto noncanonicalResref = catalogCharacter;
  noncanonicalResref.registry[24 + 5] = static_cast<std::byte>('Q');
  noncanonicalResref.sha256 = test_sha256(noncanonicalResref.registry);
  write_catalog_case(4, catalogAnimations,
                     {noncanonicalResref, catalogMonster});
  expect_true(iee::creature_sprite_x2::prepare(root),
              "Catalog V1 activation should not scan resref padding");
  (void)iee::creature_sprite_x2::contains_resource(
      0x6110, catalogCharacterResref);
  expect_true(await([&] {
                return iee::creature_sprite_x2::pending_catalog_loads() == 0;
              }) &&
                  !iee::creature_sprite_x2::contains_resource(
                      0x6110, catalogCharacterResref),
              "Catalog resrefs should reject nonzero bytes after NUL padding on demand");
  iee::creature_sprite_x2::release();

  auto lowercaseResref = catalogCharacter;
  lowercaseResref.registry[24] = static_cast<std::byte>('c');
  lowercaseResref.sha256 = test_sha256(lowercaseResref.registry);
  write_catalog_case(4, catalogAnimations,
                     {lowercaseResref, catalogMonster});
  expect_true(iee::creature_sprite_x2::prepare(root),
              "Catalog V1 activation should defer resref character validation");
  (void)iee::creature_sprite_x2::contains_resource(
      0x6110, catalogCharacterResref);
  expect_true(await([&] {
                return iee::creature_sprite_x2::pending_catalog_loads() == 0;
              }) &&
                  !iee::creature_sprite_x2::contains_resource(
                      0x6110, catalogCharacterResref),
              "Catalog resrefs should use uppercase BAM characters on demand");
  iee::creature_sprite_x2::release();

  auto emptyCatalogCycle = catalogCharacter;
  emptyCatalogCycle.registry.resize(emptyCatalogCycle.registry.size() -
                                    sizeof(std::uint32_t));
  overwrite_u32(emptyCatalogCycle.registry,
                emptyCatalogCycle.registry.size() - sizeof(std::uint32_t), 0);
  emptyCatalogCycle.sha256 = test_sha256(emptyCatalogCycle.registry);
  write_catalog_case(4, catalogAnimations,
                     {emptyCatalogCycle, catalogMonster});
  expect_true(iee::creature_sprite_x2::prepare(root),
              "Catalog V1 activation should defer cycle validation");
  (void)iee::creature_sprite_x2::contains_resource(
      0x6110, catalogCharacterResref);
  expect_true(await([&] {
                return iee::creature_sprite_x2::pending_catalog_loads() == 0;
              }) &&
                  iee::creature_sprite_x2::contains_resource(
                      0x6110, catalogCharacterResref),
              "Catalog shards should preserve empty native animation cycles");
  iee::creature_sprite_x2::release();

  auto invalidSentinel = catalogCharacter;
  invalidSentinel.registry = make_registry(xnMagic, 3, 4, 0x6110, 1, 0, 'C');
  invalidSentinel.sha256 = test_sha256(invalidSentinel.registry);
  write_catalog_case(4, catalogAnimations, {invalidSentinel, catalogMonster});
  expect_true(iee::creature_sprite_x2::prepare(root),
              "Catalog V1 activation should defer V3 sentinel validation");
  (void)iee::creature_sprite_x2::contains_resource(
      0x6110, catalogCharacterResref);
  expect_true(await([&] {
                return iee::creature_sprite_x2::pending_catalog_loads() == 0;
              }) &&
                  !iee::creature_sprite_x2::contains_resource(
                      0x6110, catalogCharacterResref),
              "A V3 shard without sentinel 0xFFFF should fail closed on demand");
  iee::creature_sprite_x2::release();
  std::filesystem::remove(catalogPath, ec);

  ec.clear();
  std::filesystem::create_symlink(root / "missing-catalog-target", catalogPath,
                                  ec);
  if (!ec) {
    expect_true(!iee::creature_sprite_x2::prepare(root),
                "A dangling catalog symlink should remain present and block fallback");
    iee::creature_sprite_x2::release();
    std::filesystem::remove(catalogPath, ec);
  } else {
    // Windows may deny symlink creation outside Developer Mode. A directory at
    // the same priority path exercises the same present-but-unopenable gate.
    ec.clear();
    std::filesystem::create_directory(catalogPath, ec);
    expect_true(!ec && !iee::creature_sprite_x2::prepare(root),
                "A present non-file catalog entry should block every fallback");
    iee::creature_sprite_x2::release();
    std::filesystem::remove(catalogPath, ec);
  }

  // A valid set has strict priority over both monolithic formats and keeps
  // only metadata resident until a frame payload is requested.
  write_file(legacyPath, make_registry(legacyMagic, 2, 2, 0xE400));
  write_file(xnPath, make_registry(xnMagic, 3, 2, 0x6220));
  const auto x4ShardA = make_shard(4, 'A');
  const auto x4ShardB = make_shard(4, 'B');
  expect_eq(x4ShardA.registry.size(), std::size_t{624},
            "The synthetic x4 shard should retain its exact binary layout");
  constexpr std::array<std::byte, 32> expectedX4ShardAHash{{
      std::byte{0xE1}, std::byte{0x6E}, std::byte{0x97}, std::byte{0x54},
      std::byte{0x68}, std::byte{0xE1}, std::byte{0x3C}, std::byte{0x34},
      std::byte{0xD3}, std::byte{0xA3}, std::byte{0xDD}, std::byte{0x0F},
      std::byte{0x56}, std::byte{0x62}, std::byte{0xC8}, std::byte{0xFF},
      std::byte{0x04}, std::byte{0xBD}, std::byte{0x44}, std::byte{0x86},
      std::byte{0x68}, std::byte{0xDD}, std::byte{0x13}, std::byte{0xD7},
      std::byte{0xF5}, std::byte{0x82}, std::byte{0x7E}, std::byte{0x5A},
      std::byte{0x50}, std::byte{0x0C}, std::byte{0x69}, std::byte{0xB8},
  }};
  expect_true(x4ShardA.sha256 == expectedX4ShardAHash,
              "The registry-set test fixture should use standard SHA-256 bytes");
  expect_eq(test_crc32(x4ShardA.registry), std::uint32_t{0x10F08F54},
            "The registry-set test fixture should use standard IEEE CRC-32");
  expect_eq(make_set(4, {x4ShardA}).size(), std::size_t{120},
            "A one-shard set should be exactly 56 header plus 64 entry bytes");
  expect_eq(make_set(4, {x4ShardA, x4ShardB}).size(), std::size_t{184},
            "Set entries should remain contiguous fixed 64-byte records");
  write_set_case(4, {x4ShardA, x4ShardB});
  auto targetA = target;
  targetA[0] = 'A';
  auto targetB = target;
  targetB[0] = 'B';
  expect_true(iee::creature_sprite_x2::prepare(root),
              "A valid x4 registry-set should load atomically");
  expect_true(iee::creature_sprite_x2::target_animation_id() == 0x6110 &&
                  iee::creature_sprite_x2::loaded_scale() == 4 &&
                  iee::creature_sprite_x2::contains_resource(targetA) &&
                  iee::creature_sprite_x2::contains_resource(targetB),
              "The set should override monolithic registries and expose every shard resref");
  expect_eq(iee::creature_sprite_x2::resident_index_bytes(), std::uint64_t{0},
            "Registry-set prepare should not retain multi-gigabyte frame payloads");
  iee::creature_sprite_x2::FrameHandle lazyHandle{};
  expect_true(iee::creature_sprite_x2::resolve_frame(targetA, 0, 0, lazyHandle) &&
                  iee::creature_sprite_x2::ensure_frame_payload_available(lazyHandle),
              "A set frame should materialize lazily from its owning shard");
  expect_eq(iee::creature_sprite_x2::resident_index_bytes(), std::uint64_t{16},
            "One synthetic x4 frame should occupy only its 16-byte lazy payload");
  ec.clear();
  const auto activeSetShardRemoved =
      std::filesystem::remove(root / "CreatureSprites-XN-0000.registry", ec);
  expect_true(!activeSetShardRemoved && ec &&
                  iee::creature_sprite_x2::ensure_frame_payload_available(lazyHandle) &&
                  iee::creature_sprite_x2::ready() &&
                  iee::creature_sprite_x2::loaded_scale() == 4,
              "A retained set-shard lease should block deletion and preserve its "
              "cached frame");
  iee::creature_sprite_x2::release();
  expect_true(!iee::creature_sprite_x2::ready() &&
                  iee::creature_sprite_x2::loaded_scale() == 0 &&
                  iee::creature_sprite_x2::target_animation_id() == 0 &&
                  iee::creature_sprite_x2::resident_index_bytes() == 0,
              "Releasing a registry-set should clear identity, scale, and lazy payloads");

  write_set_case(4, {x4ShardA});
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::resolve_frame(targetA, 0, 0, lazyHandle) &&
                  iee::creature_sprite_x2::ensure_frame_payload_available(lazyHandle),
              "A resolution failure test should materialize a valid cached payload first");
  ec.clear();
  const auto resolvedSetShardRemoved =
      std::filesystem::remove(root / "CreatureSprites-XN-0000.registry", ec);
  iee::creature_sprite_x2::FrameHandle changedSourceHandle{};
  expect_true(!resolvedSetShardRemoved && ec &&
                  iee::creature_sprite_x2::resolve_frame(
                      targetA, 0, 0, changedSourceHandle) &&
                  iee::creature_sprite_x2::ready() &&
                  iee::creature_sprite_x2::loaded_scale() == 4 &&
                  changedSourceHandle != iee::creature_sprite_x2::FrameHandle{},
              "A blocked set-shard deletion should keep new resolutions stable");
  iee::creature_sprite_x2::release();

  const auto x2ShardA = make_shard(2, 'A');
  const auto x2ShardB = make_shard(2, 'B');
  write_set_case(2, {x2ShardA, x2ShardB});
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::loaded_scale() == 2,
              "A valid x2 registry-set should share the same atomic lazy path");
  expect_true(iee::creature_sprite_x2::resolve_frame(targetB, 0, 0, lazyHandle) &&
                  iee::creature_sprite_x2::ensure_frame_payload_available(lazyHandle) &&
                  iee::creature_sprite_x2::resident_index_bytes() == 4,
              "An x2 set frame should materialize its exact four-byte payload");
  iee::creature_sprite_x2::release();

  write_set_case(4, {x4ShardA, x4ShardB});
  std::filesystem::remove(root / "CreatureSprites-XN-0001.registry", ec);
  expect_true(!iee::creature_sprite_x2::prepare(root) &&
                  !iee::creature_sprite_x2::ready(),
              "A present set with a missing contiguous shard should fail closed");

  write_set_case(4, {x4ShardA});
  auto crcMismatch = make_set(4, {x4ShardA});
  overwrite_u32(crcMismatch, 56 + 32, test_crc32(x4ShardA.registry) ^ 1u);
  write_file(setPath, crcMismatch);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A set CRC that differs from an otherwise valid shard should fail closed");

  write_set_case(4, {x4ShardA});
  auto counterMismatch = make_set(4, {x4ShardA});
  overwrite_u32(counterMismatch, 20, 2);
  overwrite_u32(counterMismatch, 56 + 36, 2);
  write_file(setPath, counterMismatch);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A set entry count that disagrees with its shard header should fail closed");

  write_set_case(4, {x4ShardA});
  auto zeroHash = make_set(4, {x4ShardA});
  std::fill(zeroHash.begin() + 56, zeroHash.begin() + 88, std::byte{0});
  write_file(setPath, zeroHash);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "An all-zero registry-set SHA-256 should fail closed");

  const auto duplicateShard = make_shard(4, 'A');
  write_set_case(4, {x4ShardA, duplicateShard});
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A resref duplicated across two valid shards should fail closed");

  write_set_case(4, {x4ShardA, x2ShardB});
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A shard whose xN scale differs from its set should fail closed");

  // Keep the expected SHA unchanged but acknowledge the modified file in the
  // CRC field: runtime SHA verification must still reject the shard.
  write_set_case(4, {x4ShardA});
  auto shaMismatchShard = x4ShardA.registry;
  shaMismatchShard[32] ^= std::byte{2};
  auto shaMismatchSet = make_set(4, {x4ShardA});
  overwrite_u32(shaMismatchSet, 56 + 32, test_crc32(shaMismatchShard));
  write_file(setPath, shaMismatchSet);
  write_file(root / "CreatureSprites-XN-0000.registry", shaMismatchShard);
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "A shard with an adjusted CRC but stale SHA-256 should fail closed");

  std::filesystem::remove(setPath, ec);
  std::filesystem::remove(root / "CreatureSprites-XN-0000.registry", ec);
  std::filesystem::remove(root / "CreatureSprites-XN-0001.registry", ec);

  write_file(legacyPath, make_registry(legacyMagic, 2, 2, 0xE400));
  write_file(xnPath, make_registry(xnMagic, 3, 4, 0x6110));
  expect_true(iee::creature_sprite_x2::prepare(root),
              "The creature registry parser should prefer a valid v3 xN pack");
  expect_true(iee::creature_sprite_x2::target_animation_id() == 0x6110 &&
                  iee::creature_sprite_x2::loaded_scale() == 4 &&
                  iee::creature_sprite_x2::contains_resource(target),
              "A v3 x4 pack should expose its animation, scale, and registered resrefs");
  expect_eq(iee::creature_sprite_x2::resident_index_bytes(), std::uint64_t{0},
            "A monolithic xN pack should also keep its frame payloads lazy");
  iee::creature_sprite_x2::FrameHandle handle{};
  expect_true(iee::creature_sprite_x2::resolve_frame(target, 0, 0, handle) &&
                  handle.resourceIndex == 0 && handle.frameIndex == 0 &&
                  iee::creature_sprite_x2::ensure_frame_payload_available(handle) &&
                  iee::creature_sprite_x2::resident_index_bytes() == 16,
              "A v3 creature registry cycle should resolve and lazily load its frame");
  iee::creature_sprite_x2::release();
  expect_true(iee::creature_sprite_x2::loaded_scale() == 0,
              "Releasing a creature pack should clear its physical scale");

  std::filesystem::remove(xnPath, ec);
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::target_animation_id() == 0xE400 &&
                  iee::creature_sprite_x2::loaded_scale() == 2 &&
                  iee::creature_sprite_x2::contains_resource(target) &&
                  iee::creature_sprite_x2::resident_index_bytes() == 4,
              "The parser should fall back to the legacy x2 file only when xN is absent");
  iee::creature_sprite_x2::release();

  write_file(xnPath, make_registry(xnMagic, 3, 2, 0x6110));
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::loaded_scale() == 2,
              "The v3 xN registry should support scale x2");
  iee::creature_sprite_x2::release();

  write_file(xnPath, make_registry(xnMagic, 4, 2, 0x6102));
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::target_animation_id() == 0x6102 &&
                  iee::creature_sprite_x2::loaded_scale() == 2 &&
                  iee::creature_sprite_x2::resident_index_bytes() == 4,
              "A V4 xBR Antialias monolith should retain its base indices resident");
  iee::creature_sprite_x2::release();

  write_file(xnPath, make_registry(xnMagic, 4, 4, 0x6102));
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "The initial V4 Antialias contract should reject unsupported x4 packs");

  write_file(xnPath, make_registry(xnMagic, 3, 3, 0x6110));
  expect_true(!iee::creature_sprite_x2::prepare(root) &&
                  !iee::creature_sprite_x2::ready() &&
                  iee::creature_sprite_x2::loaded_scale() == 0,
              "An existing xN file with an unsupported scale should fail closed instead of "
              "falling back to legacy x2");

  write_file(xnPath, make_registry(xnMagic, 3, 4, 0x6110, 1, 2));
  expect_true(!iee::creature_sprite_x2::prepare(root) &&
                  !iee::creature_sprite_x2::ready(),
              "An x4 registry carrying an x2-sized frame payload should fail closed");

  write_file(xnPath, make_registry(xnMagic, 2, 2, 0x6110));
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "The xN filename and magic should reject unsupported registry versions");

  std::filesystem::remove(xnPath, ec);
  write_file(legacyPath, make_registry(legacyMagic, 2, 2, 0x6110, 92));
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::loaded_scale() == 2 &&
                  iee::creature_sprite_x2::contains_resource(target),
              "The legacy parser should retain the 92-resource Character armor-set path");
  iee::creature_sprite_x2::release();

  write_file(legacyPath, make_registry(legacyMagic, 1, 2, 0));
  expect_true(iee::creature_sprite_x2::prepare(root) &&
                  iee::creature_sprite_x2::target_animation_id() == 0xE400 &&
                  iee::creature_sprite_x2::loaded_scale() == 2,
              "A legacy v1 pack should remain scoped to MGO1 animation 0xE400");
  iee::creature_sprite_x2::release();

  write_file(legacyPath, make_registry(legacyMagic, 2, 4, 0x6110));
  expect_true(!iee::creature_sprite_x2::prepare(root),
              "The legacy filename and magic should reject scale x4");

  write_file(legacyPath, make_registry(legacyMagic, 2, 2, 0));
  expect_true(!iee::creature_sprite_x2::prepare(root) &&
                  !iee::creature_sprite_x2::ready(),
              "A legacy v2 pack without an animation id should fail closed");
  std::filesystem::remove_all(root, ec);
#endif
}

void test_performance_sample_summary() {
  iee::core::PerformanceSamples<4> samples;
  samples.add(4.0);
  samples.add(1.0);
  samples.add(3.0);
  samples.add(2.0);
  samples.add(99.0);

  const auto summary = samples.summarize();
  expect_eq(summary.count, std::size_t{4}, "Performance samples should stay bounded");
  expect_eq(summary.dropped, std::size_t{1}, "Overflow samples should be reported");
  expect_eq(summary.average, 2.5, "Performance sample average should be exact");
  expect_eq(summary.percentile95, 4.0, "Nearest-rank index should report the bounded p95");
  expect_eq(summary.maximum, 4.0, "Performance sample maximum should be retained");

  samples.reset();
  expect_eq(samples.summarize().count, std::size_t{0}, "Reset should clear the sample window");
}

const iee::core::AreaAnimationClockGroupSnapshot* find_clock_group(
    const iee::core::AreaAnimationClockReport& report, const std::array<char, 8>& resref,
    int sequence) {
  for (std::size_t index = 0; index < report.groupCount; ++index) {
    if (report.groups[index].resref == resref && report.groups[index].sequence == sequence) {
      return &report.groups[index];
    }
  }
  return nullptr;
}

void test_area_animation_clock_probe() {
  constexpr std::array<char, 8> portl1a{{'P', 'O', 'R', 'T', 'L', '1', 'A', '\0'}};
  iee::core::AreaAnimationClockProbe probe(1000);
  probe.begin_area(7);

  const auto observe = [&](int sequence, int slot, std::uint64_t epoch, std::int64_t ticks,
                           int worldActive = 1) {
    probe.observe({.instance = 0x1234,
                   .resref = portl1a,
                   .sequence = sequence,
                   .slot = slot,
                   .presentationEpoch = epoch,
                   .clockTicks = ticks,
                   .worldActive = worldActive});
  };

  observe(0, 0, 10, 0);
  observe(0, 0, 11, 10);
  observe(0, 0, 11, 11);
  observe(0, 0, 12, 20);
  observe(0, 1, 14, 100);
  observe(0, 2, 15, 170);
  observe(0, 0, 16, 240, 0);
  observe(1, 0, 17, 300);

  const auto report = probe.take_report();
  expect_eq(report.areaGeneration, std::uint64_t{7},
            "Clock probe should retain the current area generation");
  expect_eq(report.groupCount, std::size_t{2},
            "Clock probe should separate animation sequences");
  const auto* sequence0 = find_clock_group(report, portl1a, 0);
  const auto* sequence1 = find_clock_group(report, portl1a, 1);
  expect_true(sequence0 != nullptr && sequence1 != nullptr,
              "Clock probe reports should retain resref and sequence keys");
  if (sequence0) {
    expect_eq(sequence0->calls, std::uint64_t{7}, "Clock probe should count RenderBam calls");
    expect_eq(sequence0->occurrenceEpochs, std::uint64_t{6},
              "Clock probe should deduplicate repeated calls in one presentation epoch");
    expect_eq(sequence0->sameEpochCalls, std::uint64_t{1},
              "Clock probe should expose same-epoch calls");
    expect_eq(sequence0->completedSlots, std::uint64_t{4},
              "Slot changes and sequence resets should finalize slot visits");
    expect_eq(sequence0->slotEpochsTotal, std::uint64_t{6},
              "Completed slots should accumulate their distinct presentation epochs");
    expect_eq(sequence0->slotEpochsMinimum, std::uint32_t{1},
              "Clock probe should retain the minimum epochs per slot");
    expect_eq(sequence0->slotEpochsMaximum, std::uint32_t{3},
              "Clock probe should retain the maximum epochs per slot");
    expect_eq(sequence0->validSlotDurations, std::uint64_t{4},
              "Ordinary slot visits should contribute timing samples");
    expect_eq(sequence0->slotDurationTicksTotal, std::uint64_t{300},
              "Clock probe should accumulate raw integer clock ticks");
    expect_eq(sequence0->sequentialTransitions, std::uint64_t{2},
              "Clock probe should recognize sequential slot advances");
    expect_eq(sequence0->wraps, std::uint64_t{1},
              "Clock probe should recognize a transition back to slot zero as a wrap");
    expect_eq(sequence0->sequenceChanges, std::uint64_t{1},
              "Clock probe should reset occurrence state on a sequence change");
    expect_eq(sequence0->worldActiveCalls, std::uint64_t{6},
              "Clock probe should aggregate active-world calls");
    expect_eq(sequence0->worldInactiveCalls, std::uint64_t{1},
              "Clock probe should aggregate paused-world calls");
    expect_eq(sequence0->worldActiveTransitions, std::uint64_t{1},
              "Clock probe should expose changes in the candidate pause signal");
  }
  if (sequence1) {
    expect_eq(sequence1->calls, std::uint64_t{1},
              "The first call in a new sequence should be counted once");
    expect_eq(sequence1->occurrenceStarts, std::uint64_t{1},
              "A sequence change should start a fresh occurrence clock");
  }

  expect_eq(probe.take_report().groupCount, std::size_t{0},
            "Taking a report should reset window counters without reallocating state");

  probe.begin_area(8);
  observe(0, 0, 20, 1000);
  const auto nextArea = probe.take_report();
  expect_eq(nextArea.areaGeneration, std::uint64_t{8},
            "Beginning an area should publish the new lifecycle generation");
  const auto* restarted = find_clock_group(nextArea, portl1a, 0);
  expect_true(restarted && restarted->occurrenceStarts == 1,
              "Beginning an area should discard occurrence pointer history");

  iee::core::AreaAnimationClockProbe stalledProbe(1000);
  stalledProbe.begin_area(1);
  stalledProbe.observe({.instance = 0x5678,
                        .resref = portl1a,
                        .sequence = 0,
                        .slot = 0,
                        .presentationEpoch = 1,
                        .clockTicks = 0,
                        .worldActive = 1});
  stalledProbe.observe({.instance = 0x5678,
                        .resref = portl1a,
                        .sequence = 0,
                        .slot = 1,
                        .presentationEpoch = 2,
                        .clockTicks = 300,
                        .worldActive = 1});
  const auto stalledReport = stalledProbe.take_report();
  const auto* stalled = find_clock_group(stalledReport, portl1a, 0);
  expect_true(stalled && stalled->stalledSlots == 1 && stalled->longGaps == 1,
              "Clock probe should quarantine pause, culling or hitch gaps over 250 ms");
}

void test_creature_interpolation_clock() {
  using iee::core::CreatureInterpolationClock;
  constexpr std::int64_t frequency = 120000;
  for (const auto fps : {30u, 60u, 120u}) {
    CreatureInterpolationClock clock;
    clock.sample(1, frequency, frequency);
    const auto source = clock.stamp();
    expect_eq(clock.phase_since(source), 0u, "A new creature slot starts at its native pose");
    expect_true(!clock.needs_sample(1), "All layers in a presentation share one clock sample");
    for (unsigned index = 1; index <= fps / 10u; ++index) {
      const auto elapsed = static_cast<std::int64_t>(index) * frequency / fps;
      clock.sample(1 + index, frequency + elapsed, frequency);
      const auto expected = std::min(3u, index * 30u / fps);
      expect_eq(clock.phase_since(source), expected,
                "Creature pose and movement phases must stay at 30 Hz at any presentation rate");
      clock.sample(1 + index, frequency + elapsed + 3000, frequency);
      expect_eq(clock.phase_since(source), expected,
                "A second layer cannot change the phase within the same presentation");
    }
    expect_eq(clock.phase_since(clock.stamp()), 0u, "A new native slot or position re-anchors the clock");
  }

  CreatureInterpolationClock jittered;
  jittered.sample(1, 1000000, 1000000);
  const auto source = jittered.stamp();
  jittered.sample(2, 1032200, 1000000);
  expect_eq(jittered.phase_since(source), 1u, "Normal 30 Hz jitter must not miss the half-step");
  jittered.sample(3, 1066500, 1000000);
  expect_eq(jittered.phase_since(source), 2u, "A late hold retains the second intermediate pose phase");
  jittered.sample(4, 1250000, 1000000);
  expect_eq(jittered.phase_since(source), 3u, "A stalled or paused slot expires instead of flashing a midpoint");

  for (const auto fps : {60u, 120u}) {
    CreatureInterpolationClock attackStart;
    attackStart.sample(1, frequency, frequency);
    const auto first = attackStart.stamp();
    expect_eq(attackStart.phase_since(first, true), 0u, "The attack opens on the native pose");
    attackStart.sample(2, frequency + frequency / fps, frequency);
    expect_eq(attackStart.phase_since(first), 0u, "Standard pose timing is preserved");
    expect_eq(attackStart.phase_since(first, true), fps == 60u ? 1u : 0u,
              "Use the attack midpoint on the first presentation near 16.7 ms");
    if (fps == 120u) {
      attackStart.sample(3, frequency + frequency / 60, frequency);
      expect_eq(attackStart.phase_since(first, true), 1u, "The midpoint can be drawn before a 33 ms slot ends");
    }
    attackStart.sample(4, frequency + frequency / 30, frequency);
    expect_eq(attackStart.phase_since(attackStart.stamp(), true), 0u, "A new attack slot starts on its native pose");
    attackStart.sample(5, frequency + frequency / 4, frequency);
    expect_eq(attackStart.phase_since(first, true), 3u, "An old attack slot expires after a long hold");
  }

  using iee::core::CreatureConfirmedMotion;
  constexpr std::int64_t ms = 1000;
  CreatureConfirmedMotion slowed;
  slowed.reset(100, 50, 0);
  slowed.confirm(108, 46, 132, ms, true);
  expect_eq(108 + slowed.offset_x(132), 100, "A slowed step starts at the last confirmed position");
  expect_eq(108 + slowed.offset_x(198), 104, "The midpoint follows the measured slow interval");
  expect_eq(46 + slowed.offset_y(198), 48, "Both axes share the same progress");
  expect_eq(108 + slowed.offset_x(264), 108, "The visual position reaches the confirmed destination");
  expect_eq(108 + slowed.offset_x(400), 108, "A long hold cannot send the sprite backwards");
  slowed.confirm(115, 46, 402, ms, true);
  const int beforeRetarget = 115 + slowed.offset_x(430);
  slowed.confirm(120, 46, 430, ms, false);
  expect_eq(120 + slowed.offset_x(430), beforeRetarget,
            "Effect expiry during a step continues from the visual position");
  expect_eq(120 + slowed.offset_x(463), 120, "Effect expiry drains the remaining visual offset");
  expect_true(!slowed.pending(463), "Native cadence can resume once the visual offset reaches zero");
  slowed.confirm(200, 46, 500, ms, true);
  expect_eq(slowed.offset_x(500), 0, "A teleport cannot be treated as a slow walk");

  using Cadence = iee::core::CreatureVisualCadence;
  iee::core::CreatureVisualMotion visual;
  visual.observe(100, 50, 0, ms, true, Cadence::Walking);
  visual.observe(108, 46, 66, ms, true, Cadence::Walking);
  expect_eq(108 + visual.segment.offset_x(66), 100, "Walking starts at the last confirmed point");
  expect_eq(108 + visual.segment.offset_x(82), 102, "Walking moves before the next 30 Hz pose");
  expect_eq(108 + visual.segment.offset_x(115), 106, "Walking moves at the third presentation");
  visual.observe(108, 46, 115, ms, true, Cadence::Walking);
  visual.observe(108, 46, 147, ms, false, Cadence::Walking);
  expect_eq(108 + visual.segment.offset_x(147), 106, "Paused placement holds the visual point");
  visual.observe(108, 46, 247, ms, true, Cadence::Walking);
  expect_eq(108 + visual.segment.offset_x(247), 106, "Resuming discards the paused time");
  visual.observe(108, 46, 264, ms, true, Cadence::Walking);
  expect_eq(108 + visual.segment.offset_x(264), 108, "A stopped actor settles on the native point");

  iee::core::CreatureVisualMotion transition;
  transition.observe(100, 50, 0, ms, true, Cadence::Walking);
  transition.observe(108, 46, 66, ms, true, Cadence::Walking);
  const int beforeSlow = 108 + transition.segment.offset_x(100);
  transition.observe(110, 45, 100, ms, true, Cadence::Slowed);
  expect_eq(110 + transition.segment.offset_x(100), beforeSlow, "Entering slow retains the visual point");
  transition.observe(114, 43, 232, ms, true, Cadence::Slowed);
  expect_eq(114 + transition.segment.offset_x(232), 110, "Slow follows its confirmed steps");
  expect_eq(114 + transition.segment.offset_x(298), 112, "Slow uses the measured longer step");
  transition.observe(200, 43, 310, ms, true, Cadence::Slowed);
  expect_eq(transition.segment.offset_x(310), 0, "Teleport resets the visual path");
  transition.observe(204, 43, 800, ms, true, Cadence::Walking);
  expect_eq(transition.segment.offset_x(800), 0, "A new visible actor starts on its native point");

  // 6000 clock ticks/s, one presentation every 100 ticks at 60 Hz.
  iee::core::CreatureVisualMotion slowWalk;
  slowWalk.observe(10, 20, 0, 6000, true, Cadence::Slowed);
  slowWalk.observe(10, 20, 1200, 6000, true, Cadence::Slowed);
  slowWalk.observe(18, 17, 2000, 6000, true, Cadence::Slowed);
  for (int i = 0; i <= 8; ++i) {
    const auto offset = slowWalk.segment.offset(2000 + i * 100);
    expect_near(18 + offset.x, 10 + i, 1e-9, "Slow restart spans all eight presentations");
    expect_near(17 + offset.y, 20 - i * 0.375, 1e-9, "Float circle keeps diagonal fractions");
    expect_true(std::abs(offset.y - offset.rounded_y()) <= 0.5, "Packed circle follows sprite rounding");
  }
  slowWalk.observe(26, 14, 2700, 6000, true, Cadence::Slowed);
  expect_near(slowWalk.segment.duration, 775, 0, "One early sample only partially adjusts the slow period");
  expect_near(26 + slowWalk.segment.offset(2700).x, 17, 1e-9, "Early retarget preserves position");
  slowWalk.observe(26, 14, 2800, 6000, false, Cadence::Slowed);
  slowWalk.observe(26, 14, 5800, 6000, true, Cadence::Slowed);
  slowWalk.observe(34, 11, 6600, 6000, true, Cadence::Slowed);
  expect_near(slowWalk.segment.duration, 781, 0, "Paused time is excluded from cadence");
  slowWalk.observe(42, 8, 7000, 6000, true, Cadence::Walking);
  expect_near(slowWalk.segment.duration, 400, 0, "Walking immediately restores normal speed");
  slowWalk.observe(50, 5, 7400, 6000, true, Cadence::Slowed);
  expect_near(slowWalk.segment.duration, 800, 0, "Entering slow discards ordinary step timing");
  slowWalk.observe(58, 2, 8100, 6000, true, Cadence::Otyugh);
  expect_near(slowWalk.segment.duration, 700, 0, "Otyugh retains measured movement timing");
  const iee::core::CreatureVisualOffset fine{0.25, -0.375};
  expect_true(!fine.zero() && !fine.rounded_x() && !fine.rounded_y(),
              "Subpixel-only corrections survive the integer sprite projection");
  using iee::core::SelectionCircleProjection;
  const SelectionCircleProjection zoom{4.72f, 4.72f};
  const auto screen = zoom.project(fine);
  expect_near(screen.x, 1.18, 1e-5, "Float vertices keep the projected fractional correction");
  expect_near(screen.y, -1.77, 1e-5, "Zoom preserves negative fractional corrections");
  expect_eq(screen.rounded_x(), 1, "Packed X rounds after projection");
  expect_eq(screen.rounded_y(), -2, "Packed Y rounds after projection");
  const auto full = zoom.project({-6.0, -5.0});
  expect_eq(full.rounded_x(), -28, "Zoomed slow step compensates the full native X jump");
  expect_eq(full.rounded_y(), -24, "Zoomed slow step compensates the full native Y jump");
  const auto normal = SelectionCircleProjection{}.project(fine);
  expect_near(normal.x, fine.x, 0, "Unscaled circles retain native geometry");
  const auto nonUniform = SelectionCircleProjection{2.0f, 1.5f}.project({-3.5, 2.0});
  expect_near(nonUniform.x, -7.0, 0, "X scale is independent of Y");
  expect_near(nonUniform.y, 3.0, 0, "Y scale is independent of X");
  const auto invalid = SelectionCircleProjection{0.0f, 2.0f}.project(fine);
  expect_near(invalid.y, fine.y, 0, "Incomplete viewport scale falls back on both axes");
}

void test_area_animation_timeline_clock() {
  constexpr std::array<char, 8> portl1a{{'P', 'O', 'R', 'T', 'L', '1', 'A', '\0'}};
  iee::core::AreaAnimationTimelineClock clock;
  clock.begin_area(11);

  const auto select = [&](int slot, std::uint64_t epoch, std::int64_t ticks,
                          int worldActive = 1) {
    return clock.select({.instance = 0x1234,
                         .resref = portl1a,
                         .sequence = 0,
                         .nativeSlot = slot,
                         .presentationEpoch = epoch,
                         .clockTicks = ticks,
                         .ticksPerSecond = 1000,
                         .worldActive = worldActive,
                         .nativeFpsNumerator = 15,
                         .nativeFpsDenominator = 1,
                         .targetFpsNumerator = 30,
                         .targetFpsDenominator = 1,
                         .timelinePhaseCount = 12});
  };

  auto result = select(0, 1, 0);
  expect_true(result.valid && result.occurrenceReset && result.phase == 0,
              "A new 30 fps timeline should start on its exact native anchor");
  expect_eq(select(0, 2, 20).phase, std::uint32_t{0},
            "The first half of a native slot should retain its native phase");
  expect_eq(select(0, 3, 34).phase, std::uint32_t{1},
            "The second half of a native slot should select its interpolated phase");
  expect_eq(select(0, 3, 50).phase, std::uint32_t{1},
            "Repeated RenderBam calls in one presentation epoch should retain one phase");

  result = select(1, 4, 67);
  expect_true(result.valid && result.occurrenceReset && result.phase == 2,
              "A native slot transition should authoritatively re-anchor the 2:1 timeline");
  expect_eq(select(1, 5, 101).phase, std::uint32_t{3},
            "A 2:1 timeline should expose the intermediate phase of slot one");

  result = select(1, 6, 110, 0);
  expect_true(result.valid && result.paused && result.phase == 3,
              "Entering a world pause should freeze the currently selected phase");
  result = select(1, 7, 500, 0);
  expect_true(result.valid && result.paused && result.phase == 3,
              "A paused world should not advance an area animation timeline");
  result = select(1, 8, 600, 1);
  expect_true(result.valid && !result.paused && result.phase == 3,
              "Resuming should preserve phase without a QPC-driven jump");
  expect_eq(select(2, 9, 650).phase, std::uint32_t{4},
            "The next native slot should resume on its exact source anchor");

  clock.begin_area(12);
  expect_eq(clock.area_generation(), std::uint64_t{12},
            "A zone boundary should publish the new timeline generation");
  result = select(0, 10, 1000);
  expect_true(result.valid && result.occurrenceReset && result.phase == 0,
              "A zone boundary should discard occurrence pointer history");

  const auto unknownPause = clock.select({.instance = 0x1234,
                                          .resref = portl1a,
                                          .sequence = 0,
                                          .nativeSlot = 0,
                                          .presentationEpoch = 11,
                                          .clockTicks = 1010,
                                          .ticksPerSecond = 1000,
                                          .worldActive = -1,
                                          .nativeFpsNumerator = 15,
                                          .nativeFpsDenominator = 1,
                                          .targetFpsNumerator = 30,
                                          .targetFpsDenominator = 1,
                                          .timelinePhaseCount = 12});
  expect_true(!unknownPause.valid,
              "A missing pause signal should fail closed to the native registry frame");

  // Slightly short 60 Hz refresh must give 2/2 swaps, never 3/1.
  iee::core::AreaAnimationTimelineClock effectClock;
  effectClock.begin_area(1);
  for (int refresh = 0; refresh < 240; ++refresh) {
    const auto selection = effectClock.select({.instance = 0x8765, .resref = portl1a,
        .sequence = 0, .nativeSlot = (refresh / 4) % 6,
        .presentationEpoch = static_cast<std::uint64_t>(refresh + 1),
        .clockTicks = refresh * 16600LL, .ticksPerSecond = 1000000, .worldActive = 1,
        .nativeFpsNumerator = 15, .nativeFpsDenominator = 1,
        .targetFpsNumerator = 30, .targetFpsDenominator = 1,
        .timelinePhaseCount = 12, .roundToPresentation = true});
    expect_true(selection.valid && selection.phase == static_cast<std::uint32_t>((refresh / 2) % 12),
                "Effects must present each 30 fps phase for two short 60 Hz swaps");
  }
  for (const int swapsPerPhase : {1, 4}) {
    iee::core::AreaAnimationTimelineClock cadenceClock;
    cadenceClock.begin_area(1);
    for (int refresh = 0; refresh < 240; ++refresh) {
      const auto selection = cadenceClock.select({.instance = 0x8766, .resref = portl1a,
          .sequence = 0, .nativeSlot = (refresh / (2 * swapsPerPhase)) % 6,
          .presentationEpoch = static_cast<std::uint64_t>(refresh + 1),
          .clockTicks = refresh * (33200LL / swapsPerPhase), .ticksPerSecond = 1000000, .worldActive = 1,
          .nativeFpsNumerator = 15, .nativeFpsDenominator = 1,
          .targetFpsNumerator = 30, .targetFpsDenominator = 1,
          .timelinePhaseCount = 12, .roundToPresentation = true});
      expect_true(selection.valid && selection.phase == static_cast<std::uint32_t>((refresh / swapsPerPhase) % 12),
                  "Effect phase cadence must also be regular at 30 and 120 Hz");
    }
  }
  iee::core::AreaAnimationTimelineClock pauseClock;
  const auto pauseSample = [&](int epoch, long long ticks, int active) {
    return pauseClock.select({.instance = 0x8767, .resref = portl1a, .sequence = 0, .nativeSlot = 0,
        .presentationEpoch = static_cast<std::uint64_t>(epoch), .clockTicks = ticks,
        .ticksPerSecond = 1000000, .worldActive = active,
        .nativeFpsNumerator = 15, .nativeFpsDenominator = 1,
        .targetFpsNumerator = 30, .targetFpsDenominator = 1,
        .timelinePhaseCount = 12, .roundToPresentation = true});
  };
  pauseSample(1, 0, 1); pauseSample(2, 16600, 1);
  expect_true(pauseSample(3, 33200, 1).phase == 1 && pauseSample(4, 33300, 0).phase == 1 &&
      pauseSample(5, 600000, 0).phase == 1 && pauseSample(6, 600100, 1).phase == 1,
      "Rounded intermediate phase must remain frozen through pause and resume");
  iee::core::AreaAnimationTimelineClock twentyFpsClock;
  twentyFpsClock.begin_area(1);
  constexpr std::array<std::uint32_t, 6> expectedAnchors{{0, 1, 2, 4, 5, 6}};
  for (int slot = 0; slot < 6; ++slot) {
    const auto phase = twentyFpsClock.select({.instance = 0x5678,
                                               .resref = portl1a,
                                               .sequence = 0,
                                               .nativeSlot = slot,
                                               .presentationEpoch =
                                                   static_cast<std::uint64_t>(slot + 1),
                                               .clockTicks = slot * 67,
                                               .ticksPerSecond = 1000,
                                               .worldActive = 1,
                                               .nativeFpsNumerator = 15,
                                               .nativeFpsDenominator = 1,
                                               .targetFpsNumerator = 20,
                                               .targetFpsDenominator = 1,
                                               .timelinePhaseCount = 8});
    expect_true(phase.valid && phase.phase == expectedAnchors[slot],
                "A rational 20 fps schedule should use timeline time, not integer subdivision");
  }
}

void test_area_animation_registry_formats() {
#ifdef _WIN32
  const auto root = std::filesystem::current_path() / "area-animation-registry-format-test";
  std::error_code ec;
  std::filesystem::remove_all(root, ec);
  std::filesystem::create_directory(root);

  const auto append = [](std::vector<std::byte>& bytes, const auto& value) {
    const auto* first = reinterpret_cast<const std::byte*>(&value);
    bytes.insert(bytes.end(), first, first + sizeof(value));
  };
  const auto append_raw = [](std::vector<std::byte>& bytes, const void* value,
                             std::size_t size) {
    const auto* first = reinterpret_cast<const std::byte*>(value);
    bytes.insert(bytes.end(), first, first + size);
  };
  const auto write_file = [](const std::filesystem::path& path,
                             const std::vector<std::byte>& bytes) {
    std::ofstream output(path, std::ios::binary);
    output.write(reinterpret_cast<const char*>(bytes.data()),
                 static_cast<std::streamsize>(bytes.size()));
  };
  constexpr std::array<char, 8> magic{{'I', 'E', 'E', 'A', 'A', 'X', '4', '\0'}};
  constexpr std::array<char, 8> target{{'T', 'E', 'S', 'T', 'A', '\0', '\0', '\0'}};
  const auto make_header = [&](std::uint32_t version) {
    std::vector<std::byte> bytes;
    append_raw(bytes, magic.data(), magic.size());
    for (const auto value : std::array<std::uint32_t, 4>{{version, 4, 1, 0}}) {
      append(bytes, value);
    }
    return bytes;
  };
  const std::vector<std::byte> rgba(4 * 4 * 4, std::byte{0x7f});
  write_file(root / "AAX4-TESTA-frame000.rgba", rgba);
  write_file(root / "AAX4-TESTA-frame001.rgba", rgba);

  auto v2 = make_header(2);
  append_raw(v2, target.data(), target.size());
  for (const auto value : std::array<std::uint32_t, 2>{{2, 1}}) append(v2, value);
  for (const auto value : std::array<std::uint32_t, 5>{{1, 15, 1, 30, 1}}) append(v2, value);
  for (const auto value : std::array<std::uint32_t, 4>{{1, 1, 1, 1}}) append(v2, value);
  for (const auto value : std::array<std::uint32_t, 5>{{1, 0, 2, 0, 1}}) append(v2, value);
  write_file(root / "AreaAnimations-X4.registry", v2);

  iee::area_animation_x4::PackPreparationStats preparationStats{};
  expect_true(iee::area_animation_x4::prepare(root, &preparationStats),
              "The production registry parser should accept a valid v2 TimedTimeline");
  expect_eq(preparationStats.registryBytes, static_cast<std::uint64_t>(v2.size()),
            "Pack telemetry should report the exact registry byte count");
  expect_eq(preparationStats.frameFiles, std::uint64_t{2},
            "Pack telemetry should count every raw frame file");
  expect_eq(preparationStats.frameBytes,
            static_cast<std::uint64_t>(rgba.size() * 2),
            "Pack telemetry should report the exact raw frame payload");
  expect_true(!preparationStats.slowestFrame.empty(), "Profile identifies an actual frame file");
  expect_eq(preparationStats.slowestFrameBytes, static_cast<std::uint64_t>(rgba.size()),
            "Slowest frame size must match a loaded payload");
  const double phaseTotal = preparationStats.frameOpenMilliseconds +
      preparationStats.frameAllocateMilliseconds + preparationStats.frameStreamReadMilliseconds +
      preparationStats.frameCloseMilliseconds;
  expect_true(phaseTotal >= 0 && phaseTotal <= preparationStats.frameReadMilliseconds + 0.001,
              "Read subphases must remain inside the existing frameRead measurement");
  expect_true(preparationStats.slowestFrameMilliseconds <= phaseTotal + 0.001,
              "A single frame cannot exceed the aggregate of all measured reads");
  expect_eq(preparationStats.outgoingRawBytes, std::uint64_t{0},
            "The first pack should have no outgoing raw payload");
  expect_eq(preparationStats.residentRawBytes, preparationStats.frameBytes,
            "The resident raw payload should equal the loaded frame bytes");
  expect_eq(preparationStats.peakRawBytes, preparationStats.frameBytes,
            "The first pack peak should contain only its incoming payload");
  expect_eq(preparationStats.resourceCount, std::uint64_t{1},
            "Pack telemetry should preserve the validated resource count");
  expect_eq(preparationStats.timedResourceCount, std::uint64_t{1},
            "Pack telemetry should identify TimedTimeline resources");
  expect_eq(preparationStats.frameCount, std::uint64_t{2},
            "Pack telemetry should preserve the validated frame count");
#ifdef _WIN32
  expect_true(preparationStats.processBefore.memoryAvailable &&
                  preparationStats.processAtCoexistence.memoryAvailable &&
                  preparationStats.processAfterSwap.memoryAvailable,
              "Pack telemetry should sample Windows process memory at all three gates");
  expect_true(preparationStats.processBefore.ioAvailable &&
                  preparationStats.processAtCoexistence.ioAvailable &&
                  preparationStats.processAfterSwap.ioAvailable,
              "Pack telemetry should sample Windows process I/O at all three gates");
#endif
  const auto initialTextureCacheStats =
      iee::area_animation_x4::texture_cache_telemetry_snapshot();
  expect_true(initialTextureCacheStats.active,
              "GPU cache telemetry should identify a resident animation pack");
  expect_eq(initialTextureCacheStats.capacity, std::uint64_t{128},
            "GPU cache telemetry should expose the fixed LRU capacity");
  expect_eq(initialTextureCacheStats.requests, std::uint64_t{0},
            "Preparing a pack must not synthesize GPU cache requests");
  expect_eq(initialTextureCacheStats.residentTextureNames, std::uint64_t{0},
            "Preparing raw frames must not eagerly create GPU textures");
  expect_eq(initialTextureCacheStats.residentBaseLevelBytes, std::uint64_t{0},
            "Preparing raw frames must not report eager GPU residency");
  const auto initialCacheBudgetSimulation =
      iee::area_animation_x4::cache_budget_simulation_snapshot();
  expect_true(!initialCacheBudgetSimulation.active &&
                  initialCacheBudgetSimulation.frameCapacity == 0,
              "Preparing a pack must not allocate passive cache models before a logged draw");
  iee::area_animation_x4::FrameResolution resolution{};
  expect_true(iee::area_animation_x4::resolve_frame(
                  target, iee::area_animation_x4::kAnyWorldPosition,
                  iee::area_animation_x4::kAnyWorldPosition, 0, 0, resolution) &&
                  resolution.nativeFrame.frameIndex == 0 && resolution.timeline.enabled &&
                  resolution.timeline.phaseCount == 2,
              "A v2 native slot should expose its exact fallback and timeline timing");
  iee::area_animation_x4::FrameHandle phase{};
  expect_true(iee::area_animation_x4::resolve_timeline_frame(resolution, 0, 1, phase) &&
                  phase.frameIndex == 1,
              "A v2 timeline phase should resolve its independent visual frame");
  iee::area_animation_x4::PackPreparationStats reloadStats{};
  expect_true(iee::area_animation_x4::prepare(root, &reloadStats),
              "Reloading the same valid pack should remain supported");
  expect_eq(reloadStats.outgoingRawBytes, preparationStats.residentRawBytes,
            "Reload telemetry should report the previous raw payload as outgoing");
  expect_eq(reloadStats.peakRawBytes,
            reloadStats.outgoingRawBytes + reloadStats.residentRawBytes,
            "Reload peak telemetry should include outgoing and incoming raw payloads");
  expect_true(reloadStats.outgoingTextureCache.active &&
                  reloadStats.outgoingTextureCache.capacity == 128 &&
                  reloadStats.outgoingTextureCache.requests == 0 &&
                  reloadStats.outgoingTextureCache.residentTextureNames == 0,
              "Reload telemetry should preserve the outgoing empty GPU cache snapshot");
  const auto reloadedTextureCacheStats =
      iee::area_animation_x4::texture_cache_telemetry_snapshot();
  expect_true(reloadedTextureCacheStats.active &&
                  reloadedTextureCacheStats.capacity == 128 &&
                  reloadedTextureCacheStats.requests == 0,
              "A pack swap should reset cumulative GPU cache counters for the new area");
  iee::area_animation_x4::release();

  // One native BAM frame may dispatch several synchronised cycles. The render hook must select
  // their replacement pixels by the low-level native dimensions, never reuse the root cycle.
  const std::array<std::array<std::uint32_t, 2>, 4> compositeDimensions{{
      {{1, 1}}, {{2, 1}}, {{3, 1}}, {{4, 1}},
  }};
  for (std::size_t index = 0; index < compositeDimensions.size(); ++index) {
    const auto bytes = static_cast<std::size_t>(compositeDimensions[index][0]) *
                       compositeDimensions[index][1] * 4u * 4u * 4u;
    const auto name = std::string{"AAX4-TESTA-frame00"} + std::to_string(index) + ".rgba";
    write_file(root / name,
               std::vector<std::byte>(bytes, std::byte{0x42}));
  }
  auto composite = make_header(2);
  append_raw(composite, target.data(), target.size());
  for (const auto value : std::array<std::uint32_t, 2>{{4, 2}}) append(composite, value);
  for (const auto value : std::array<std::uint32_t, 5>{{0, 0, 0, 0, 0}}) append(composite, value);
  for (const auto& dimensions : compositeDimensions) {
    append(composite, dimensions[0]);
    append(composite, dimensions[1]);
  }
  for (const auto value : std::array<std::uint32_t, 4>{{2, 0, 2, 0}}) append(composite, value);
  for (const auto value : std::array<std::uint32_t, 4>{{2, 1, 3, 0}}) append(composite, value);
  write_file(root / "AreaAnimations-X4.registry", composite);
  expect_true(iee::area_animation_x4::prepare(root),
              "A native multi-cycle registry should prepare for subframe dispatch");
  iee::area_animation_x4::FrameResolution compositeResolution{};
  expect_true(iee::area_animation_x4::resolve_frame(
                  target, iee::area_animation_x4::kAnyWorldPosition,
                  iee::area_animation_x4::kAnyWorldPosition, 0, 1, compositeResolution) &&
                  !compositeResolution.timeline.enabled &&
                  compositeResolution.nativeFrame.frameIndex == 2,
              "The root native cycle should retain its own frame slot");
  iee::area_animation_x4::FrameHandle compositeSubframe{};
  expect_true(iee::area_animation_x4::resolve_native_subframe(
                  compositeResolution, 0, 1, 4, 1, compositeSubframe) &&
                  compositeSubframe.frameIndex == 3,
              "A sibling cycle should resolve by its distinct low-level dimensions");
  expect_true(iee::area_animation_x4::resolve_native_subframe(
                  compositeResolution, 0, 1, 3, 1, compositeSubframe) &&
                  compositeSubframe.frameIndex == 2,
              "The originating cycle should remain resolvable through the same dispatch path");
  expect_true(!iee::area_animation_x4::resolve_native_subframe(
                  compositeResolution, 0, 1, 9, 1, compositeSubframe),
              "An unknown low-level dimension must fail closed to the native BAM draw");
  iee::area_animation_x4::release();

  // Independent BAM cycles may have identical geometry. The selected cycle must win before the
  // sibling-dimension fallback, otherwise static cycle 0 assets never reach the x4 texture path.
  for (std::size_t index = 0; index < 2; ++index) {
    write_file(root / (std::string{"AAX4-TESTA-frame00"} + std::to_string(index) + ".rgba"),
               std::vector<std::byte>(4 * 4 * 4, std::byte{0x42}));
  }
  auto duplicateGeometry = make_header(2);
  append_raw(duplicateGeometry, target.data(), target.size());
  for (const auto value : std::array<std::uint32_t, 2>{{2, 2}}) append(duplicateGeometry, value);
  for (const auto value : std::array<std::uint32_t, 5>{{0, 0, 0, 0, 0}}) {
    append(duplicateGeometry, value);
  }
  for (const auto value : std::array<std::uint32_t, 4>{{1, 1, 1, 1}}) {
    append(duplicateGeometry, value);
  }
  for (const auto value : std::array<std::uint32_t, 6>{{1, 0, 0, 1, 1, 0}}) {
    append(duplicateGeometry, value);
  }
  write_file(root / "AreaAnimations-X4.registry", duplicateGeometry);
  expect_true(iee::area_animation_x4::prepare(root),
              "A native duplicate-geometry multi-cycle registry should prepare");
  iee::area_animation_x4::FrameResolution duplicateGeometryResolution{};
  expect_true(iee::area_animation_x4::resolve_frame(
                  target, iee::area_animation_x4::kAnyWorldPosition,
                  iee::area_animation_x4::kAnyWorldPosition, 0, 0,
                  duplicateGeometryResolution) &&
                  iee::area_animation_x4::resolve_native_subframe(
                      duplicateGeometryResolution, 0, 0, 1, 1, compositeSubframe) &&
                  compositeSubframe.frameIndex == 0,
              "The selected native cycle must win when a sibling has identical geometry");
  iee::area_animation_x4::release();

  // TimedTimeline must preserve the same multi-cycle dispatch as native playback. Every
  // low-level draw selects its sibling cycle at the phase chosen once by the high-level clock.
  for (std::size_t index = 0; index < compositeDimensions.size(); ++index) {
    const auto bytes = static_cast<std::size_t>(compositeDimensions[index][0]) *
                       compositeDimensions[index][1] * 4u * 4u * 4u;
    write_file(root / (std::string{"AAX4-TESTA-frame00"} + std::to_string(index) + ".rgba"),
               std::vector<std::byte>(bytes, std::byte{0x42}));
    write_file(root / (std::string{"AAX4-TESTA-frame00"} +
                       std::to_string(index + compositeDimensions.size()) + ".rgba"),
               std::vector<std::byte>(bytes, std::byte{0x24}));
  }
  auto timedComposite = make_header(2);
  append_raw(timedComposite, target.data(), target.size());
  for (const auto value : std::array<std::uint32_t, 2>{{8, 4}}) append(timedComposite, value);
  for (const auto value : std::array<std::uint32_t, 5>{{1, 15, 1, 30, 1}}) {
    append(timedComposite, value);
  }
  for (const auto& dimensions : compositeDimensions) {
    append(timedComposite, dimensions[0]);
    append(timedComposite, dimensions[1]);
  }
  for (const auto& dimensions : compositeDimensions) {
    append(timedComposite, dimensions[0]);
    append(timedComposite, dimensions[1]);
  }
  for (std::uint32_t cycle = 0; cycle < compositeDimensions.size(); ++cycle) {
    for (const auto value :
         std::array<std::uint32_t, 5>{{1, cycle, 2, cycle, cycle + 4}}) {
      append(timedComposite, value);
    }
  }
  write_file(root / "AreaAnimations-X4.registry", timedComposite);
  expect_true(iee::area_animation_x4::prepare(root),
              "A timed multi-cycle registry should prepare for subframe dispatch");
  iee::area_animation_x4::FrameResolution timedCompositeResolution{};
  expect_true(iee::area_animation_x4::resolve_frame(
                  target, iee::area_animation_x4::kAnyWorldPosition,
                  iee::area_animation_x4::kAnyWorldPosition, 0, 0,
                  timedCompositeResolution) &&
                  timedCompositeResolution.timeline.enabled,
              "The timed root cycle should expose its shared timeline");
  expect_true(iee::area_animation_x4::resolve_timeline_subframe(
                  timedCompositeResolution, 0, 1, 4, 1, compositeSubframe) &&
                  compositeSubframe.frameIndex == 7,
              "A timed sibling cycle should resolve at the shared interpolated phase");
  expect_true(iee::area_animation_x4::resolve_timeline_subframe(
                  timedCompositeResolution, 0, 0, 3, 1, compositeSubframe) &&
                  compositeSubframe.frameIndex == 2,
              "A timed sibling cycle should resolve at a native anchor phase");
  expect_true(iee::area_animation_x4::resolve_native_subframe(
                  timedCompositeResolution, 0, 0, 4, 1, compositeSubframe) &&
                  compositeSubframe.frameIndex == 3,
              "A timed resource should retain exact multi-cycle native fallback dispatch");
  expect_true(!iee::area_animation_x4::resolve_timeline_subframe(
                  timedCompositeResolution, 0, 1, 9, 1, compositeSubframe),
              "An unknown timed low-level dimension must fail closed to the native draw");
  iee::area_animation_x4::release();

  // Timed independent cycles may also share their geometry. Dispatch must retain the selected
  // cycle instead of treating that legitimate duplicate as an ambiguous sibling component.
  for (std::size_t index = 0; index < 4; ++index) {
    write_file(root / (std::string{"AAX4-TESTA-frame00"} + std::to_string(index) + ".rgba"),
               std::vector<std::byte>(4 * 4 * 4, std::byte{0x42}));
  }
  auto timedDuplicateGeometry = make_header(2);
  append_raw(timedDuplicateGeometry, target.data(), target.size());
  for (const auto value : std::array<std::uint32_t, 2>{{4, 2}}) {
    append(timedDuplicateGeometry, value);
  }
  for (const auto value : std::array<std::uint32_t, 5>{{1, 15, 1, 30, 1}}) {
    append(timedDuplicateGeometry, value);
  }
  for (const auto value : std::array<std::uint32_t, 8>{{1, 1, 1, 1, 1, 1, 1, 1}}) {
    append(timedDuplicateGeometry, value);
  }
  for (const auto value : std::array<std::uint32_t, 10>{{1, 0, 2, 0, 2, 1, 1, 2, 1, 3}}) {
    append(timedDuplicateGeometry, value);
  }
  write_file(root / "AreaAnimations-X4.registry", timedDuplicateGeometry);
  expect_true(iee::area_animation_x4::prepare(root),
              "A timed duplicate-geometry multi-cycle registry should prepare");
  iee::area_animation_x4::FrameResolution timedDuplicateResolution{};
  expect_true(iee::area_animation_x4::resolve_frame(
                  target, iee::area_animation_x4::kAnyWorldPosition,
                  iee::area_animation_x4::kAnyWorldPosition, 0, 0,
                  timedDuplicateResolution) &&
                  iee::area_animation_x4::resolve_timeline_subframe(
                      timedDuplicateResolution, 0, 1, 1, 1, compositeSubframe) &&
                  compositeSubframe.frameIndex == 2,
              "The selected timed cycle must win when a sibling has identical geometry");
  expect_true(iee::area_animation_x4::resolve_frame(
                  target, iee::area_animation_x4::kAnyWorldPosition,
                  iee::area_animation_x4::kAnyWorldPosition, 1, 0,
                  timedDuplicateResolution) &&
                  iee::area_animation_x4::resolve_timeline_subframe(
                      timedDuplicateResolution, 1, 1, 1, 1, compositeSubframe) &&
                  compositeSubframe.frameIndex == 3,
              "A second selected timed cycle must retain its own identical-geometry frame");
  iee::area_animation_x4::release();
  write_file(root / "AAX4-TESTA-frame000.rgba", rgba);
  write_file(root / "AAX4-TESTA-frame001.rgba", rgba);

  // v3: two variants of one resref, told apart by the world position of the occurrence they
  // serve. This is what lets each occurrence carry its own baked occlusion.
  const std::vector<std::byte> other(4 * 4 * 4, std::byte{0x21});
  write_file(root / "AAX4-TESTA-v1-frame000.rgba", other);
  write_file(root / "AAX4-TESTA-v1-frame001.rgba", other);

  const auto append_resource = [&](std::vector<std::byte>& bytes, std::uint32_t positionMode,
                                   std::int32_t worldX, std::int32_t worldY,
                                   std::uint32_t variantIndex) {
    append_raw(bytes, target.data(), target.size());
    for (const auto value : std::array<std::uint32_t, 2>{{2, 1}}) append(bytes, value);
    for (const auto value : std::array<std::uint32_t, 5>{{1, 15, 1, 30, 1}}) append(bytes, value);
    append(bytes, positionMode);
    append(bytes, worldX);
    append(bytes, worldY);
    append(bytes, variantIndex);
    for (const auto value : std::array<std::uint32_t, 4>{{1, 1, 1, 1}}) append(bytes, value);
    for (const auto value : std::array<std::uint32_t, 5>{{1, 0, 2, 0, 1}}) append(bytes, value);
  };

  auto v3 = make_header(3);
  std::memcpy(v3.data() + 8 + sizeof(std::uint32_t) * 2, std::array<std::uint32_t, 1>{{2}}.data(),
              sizeof(std::uint32_t));
  append_resource(v3, 0, 0, 0, 0);
  append_resource(v3, 1, 1689, 2662, 1);
  write_file(root / "AreaAnimations-X4.registry", v3);

  expect_true(iee::area_animation_x4::prepare(root),
              "A v3 registry should accept two variants of one resref");
  iee::area_animation_x4::FrameResolution bound{};
  expect_true(iee::area_animation_x4::resolve_frame(target, 1689, 2662, 0, 0, bound),
              "A bound variant should resolve for the occurrence it names");
  iee::area_animation_x4::FrameResolution unbound{};
  expect_true(iee::area_animation_x4::resolve_frame(target, 2246, 2187, 0, 0, unbound),
              "Another occurrence should fall back to the unbound variant");
  expect_true(bound.nativeFrame.resourceIndex != unbound.nativeFrame.resourceIndex,
              "Bound and unbound variants must be distinct resources, not the same pixels");
  expect_true(
      iee::area_animation_x4::has_baked_occurrence_occlusion(bound.nativeFrame) &&
          !iee::area_animation_x4::has_baked_occurrence_occlusion(unbound.nativeFrame),
      "Phase1 should preserve bound v3 baked masks but structurally clip unbound packs");
  iee::area_animation_x4::FrameResolution unknown{};
  expect_true(iee::area_animation_x4::resolve_frame(
                  target, iee::area_animation_x4::kAnyWorldPosition,
                  iee::area_animation_x4::kAnyWorldPosition, 0, 0, unknown) &&
                  unknown.nativeFrame.resourceIndex == unbound.nativeFrame.resourceIndex,
              "Without a position the match must degrade to the unbound variant, never guess");
  iee::area_animation_x4::release();

  // Two bound variants are the production AR0900 shape: both occurrences keep AM0900DM, but
  // each exact ARE position selects pixels baked with its own foreground mask.
  auto boundOnly = make_header(3);
  std::memcpy(boundOnly.data() + 8 + sizeof(std::uint32_t) * 2,
              std::array<std::uint32_t, 1>{{2}}.data(), sizeof(std::uint32_t));
  append_resource(boundOnly, 1, 1689, 2662, 0);
  append_resource(boundOnly, 1, 2246, 2187, 1);
  write_file(root / "AreaAnimations-X4.registry", boundOnly);
  expect_true(iee::area_animation_x4::prepare(root),
              "A v3 registry should accept two exact positions for one resref");
  iee::area_animation_x4::FrameResolution south{};
  iee::area_animation_x4::FrameResolution north{};
  expect_true(iee::area_animation_x4::resolve_frame(target, 1689, 2662, 0, 0, south) &&
                  iee::area_animation_x4::resolve_frame(target, 2246, 2187, 0, 0, north) &&
                  south.nativeFrame.resourceIndex != north.nativeFrame.resourceIndex,
              "Each exact occurrence position must resolve a distinct variant");
  iee::area_animation_x4::FrameResolution noPositionOffsets{};
  expect_true(!iee::area_animation_x4::resolve_frame(
                  target, iee::area_animation_x4::kAnyWorldPosition,
                  iee::area_animation_x4::kAnyWorldPosition, 0, 0, noPositionOffsets),
              "A build without position offsets must not guess among bound variants");
  iee::area_animation_x4::release();

  // Two variants on the same spot would make resolution depend on load order: refuse the pack.
  auto ambiguous = make_header(3);
  std::memcpy(ambiguous.data() + 8 + sizeof(std::uint32_t) * 2,
              std::array<std::uint32_t, 1>{{2}}.data(), sizeof(std::uint32_t));
  append_resource(ambiguous, 1, 1689, 2662, 0);
  append_resource(ambiguous, 1, 1689, 2662, 1);
  write_file(root / "AreaAnimations-X4.registry", ambiguous);
  expect_true(!iee::area_animation_x4::prepare(root),
              "Two variants bound to one position must fail the pack closed");
  iee::area_animation_x4::release();

  // An unbound variant carrying a position would read as meaningful later on.
  auto smuggled = make_header(3);
  append_resource(smuggled, 0, 1689, 2662, 0);
  write_file(root / "AreaAnimations-X4.registry", smuggled);
  expect_true(!iee::area_animation_x4::prepare(root),
              "An unbound variant must not smuggle a world position");
  iee::area_animation_x4::release();

  auto invalidPositionMode = make_header(3);
  append_resource(invalidPositionMode, 2, 0, 0, 0);
  write_file(root / "AreaAnimations-X4.registry", invalidPositionMode);
  expect_true(!iee::area_animation_x4::prepare(root),
              "An unknown v3 position mode must fail the pack closed");
  iee::area_animation_x4::release();

  auto v1 = make_header(1);
  append_raw(v1, target.data(), target.size());
  for (const auto value : std::array<std::uint32_t, 2>{{1, 1}}) append(v1, value);
  for (const auto value : std::array<std::uint32_t, 2>{{1, 1}}) append(v1, value);
  for (const auto value : std::array<std::uint32_t, 2>{{1, 0}}) append(v1, value);
  write_file(root / "AreaAnimations-X4.registry", v1);
  expect_true(iee::area_animation_x4::prepare(root),
              "The registry-v2 runtime should remain backward-compatible with v1 packs");
  resolution = {};
  expect_true(iee::area_animation_x4::resolve_frame(
                  target, iee::area_animation_x4::kAnyWorldPosition,
                  iee::area_animation_x4::kAnyWorldPosition, 0, 0, resolution) &&
                  !resolution.timeline.enabled && resolution.nativeFrame.frameIndex == 0,
              "A legacy v1 resource should remain on native playback");
  expect_true(!iee::area_animation_x4::has_baked_occurrence_occlusion(
                  resolution.nativeFrame),
              "Legacy v1 packs should remain eligible for structural native occlusion");

  // Production payloads are deliberately split by area so the complete x4
  // inventory is never resident at once.  Exercise the same AR0602-shaped
  // layout used by the installer: loading an owned zone must work, while the
  // next zone without a pack must release it and leave the native BAM path.
  const auto assets = root / "assets";
  const auto areaPack = assets / "areas" / "AR0602";
  std::filesystem::create_directories(areaPack);
  write_file(areaPack / "AAX4-TESTA-frame000.rgba", rgba);
  write_file(areaPack / "AAX4-TESTA-frame001.rgba", rgba);
  write_file(areaPack / "AreaAnimations-X4.registry", v2);
  expect_true(iee::area_animation_x4::configure_area_packs(assets) &&
                  iee::area_animation_x4::per_area_packs_active(),
              "The runtime should enable per-area animation packs from iee-assets/areas");
  expect_true(iee::area_animation_x4::prepare_for_area("ar0602"),
              "A valid owned area pack should become resident on LoadArea");
  resolution = {};
  expect_true(iee::area_animation_x4::resolve_frame(
                  target, iee::area_animation_x4::kAnyWorldPosition,
                  iee::area_animation_x4::kAnyWorldPosition, 0, 0, resolution) &&
                  resolution.timeline.enabled,
              "The resident per-area v2 pack should resolve TimedTimeline frames");
  const auto departingResolution = resolution;
  expect_true(iee::area_animation_x4::prepare_for_area("AR0602") &&
                  iee::area_animation_x4::resolve_timeline_frame(
                      departingResolution, 0, 0, phase),
              "The second trigger for the same area should keep current frame handles");
  expect_true(!iee::area_animation_x4::prepare_for_area("AR0000") &&
                  !iee::area_animation_x4::ready(),
              "A zone without a pack must release the prior area and fall back to the BAM");
  const auto releasedTextureCacheStats =
      iee::area_animation_x4::texture_cache_telemetry_snapshot();
  expect_true(!releasedTextureCacheStats.active &&
                  releasedTextureCacheStats.capacity == 128 &&
                  releasedTextureCacheStats.requests == 0 &&
                  releasedTextureCacheStats.residentTextureNames == 0,
              "Releasing an area pack should reset GPU cache telemetry and residency");
  expect_true(!iee::area_animation_x4::cache_budget_simulation_snapshot().active,
              "Releasing an area pack should discard every passive cache profile");
  expect_true(iee::area_animation_x4::prepare_for_area("AR0602") &&
                  !iee::area_animation_x4::resolve_timeline_frame(
                      departingResolution, 0, 0, phase),
              "Reentering a pack should reject handles from its previous generation");
  (void)iee::area_animation_x4::prepare_for_area("AR0000");
  iee::area_animation_x4::release();

  auto malformed = make_header(2);
  write_file(root / "AreaAnimations-X4.registry", malformed);
  expect_true(!iee::area_animation_x4::prepare(root) && !iee::area_animation_x4::ready(),
              "A malformed reload should fail closed instead of retaining an older pack");
  iee::area_animation_x4::release();

  std::filesystem::remove_all(root, ec);
#endif
}

void test_config_shader_override_roundtrip() {
  const auto tempPath = std::filesystem::current_path() / "InfinityEngine-Enhancer-shader-test.ini";
  {
    iee::core::EngineConfig orig{};
    orig.dumpEngineShaders = false;
    orig.enableDebugHotkeys = true;
    orig.enableWaterEffect = false;
    orig.enableWaterOverlayRoute2 = true;
    orig.enableParallelWaterValidation = true;
    orig.waterOverlayStrength = 0.15f;
    orig.shaderSuiteEnabled = true;
    orig.creatureHdShaderProfile.enabled = true;
    orig.creatureHdShaderProfile.colorSpace =
        iee::core::shader_suite::ColorSpace::SrgbLinear;
    orig.creatureHdShaderProfile.sharpen = 0.25f;
    orig.creatureHdShaderProfile.gamma = 1.8f;
    orig.creatureHdShaderProfile.contrast = 1.2f;
    orig.creatureHdShaderProfile.brightness = -0.15f;
    orig.creatureHdShaderProfile.saturation = 0.9f;
    orig.creatureHdShaderProfile.hueDegrees = 45.0f;
    orig.creatureHdShaderProfile.outlineMode =
        iee::core::shader_suite::OutlineMode::Dshaders;
    orig.creatureHdShaderProfile.outlineSize = 1.75f;
    orig.creatureHdShaderProfile.selectedOutlineSize = 3.25f;
    orig.fpSpriteShaderProfile.enabled = true;
    orig.fpSpriteShaderProfile.filter =
        iee::core::shader_suite::Filter::CatmullRom;
    orig.fpSpriteShaderProfile.colorSpace =
        iee::core::shader_suite::ColorSpace::SrgbLinear;
    orig.fpSpriteShaderProfile.sharpen = -0.5f;
    orig.fpSpriteShaderProfile.gamma = 1.02f;
    orig.fpSpriteShaderProfile.contrast = 1.1f;
    orig.fpSpriteShaderProfile.brightness = 0.05f;
    orig.fpSpriteShaderProfile.saturation = 1.2f;
    orig.fpSpriteShaderProfile.hueDegrees = -5.0f;
    orig.fpSpriteShaderProfile.outlineMode =
        iee::core::shader_suite::OutlineMode::Dshaders;
    orig.fpSpriteShaderProfile.outlineSize = 2.0f;
    orig.fpSelectShaderProfile = orig.fpSpriteShaderProfile;
    orig.fpSelectShaderProfile.filter = iee::core::shader_suite::Filter::Native;
    orig.fpSelectShaderProfile.outlineSize = 3.5f;
    orig.enableBamUiTextureProbe = true;
    orig.enableItemIconX2 = true;
    orig.enableAreaAnimationX4 = true;
    orig.enableNativeOcclusionProbe = true;
    orig.enableNativeOcclusionBridge = true;
    orig.enableCreatureSpriteUpscaleTest = true;
    orig.enableCreatureSpriteX2Test = true;
    orig.enableCreatureSpriteLinearFiltering = true;
    orig.creatureSpriteFilter = iee::core::CreatureSpriteFilterMode::CatmullRom;
    orig.enableBigLogoX4Test = true;
    orig.enableMainMenuX4Test = true;
    orig.enableSelectorX4 = true;
    orig.enableMenuX2Test = true;
    orig.enablePerformanceLogging = true;
    orig.enableTilePageDiagnostics = true;
    orig.mapAreaZoomMaxStepMs = 32;
    orig.enableMapAreaZoomCatchUp = true;
    orig.enableMapPagePrewarm = true;
    orig.enableMapPageOffframeProbe = true;
    orig.enableMapPageOffframeConsume = true;
    orig.mapPagePrewarmPagesPerFrame = 3;
    orig.mapPagePrewarmBudgetMs = 5.5f;
    orig.mapPagePrewarmMaxPages = 72;
    orig.mapPagePrewarmDelayFrames = 12;

    expect_true(iee::core::ConfigManager::save(tempPath, orig),
                "ConfigManager::save should succeed");
  }

  {
    std::ifstream savedFile(tempPath, std::ios::binary);
    std::ostringstream savedContents;
    savedContents << savedFile.rdbuf();
    const auto saved = savedContents.str();
    const auto suiteSection = saved.find("[ShaderSuite]");
    expect_true(suiteSection != std::string::npos &&
                    saved.find("Enabled = true", suiteSection) != std::string::npos,
                "shader suite master should use the frozen D2 INI section");
    expect_true(saved.find("ShaderSuiteEnabled") == std::string::npos,
                "draft shader-suite key should not be serialized");
    const auto creatureHdSection = saved.find("[ShaderSuite.CreatureHD]");
    expect_true(creatureHdSection != std::string::npos &&
                    saved.find("ColorSpace = SRGBLinear", creatureHdSection) !=
                        std::string::npos &&
                    saved.find("OutlineMode = Dshaders", creatureHdSection) !=
                        std::string::npos,
                "CreatureHD profile should serialize its frozen D6 enums");
    const auto fpSpriteSection = saved.find("[ShaderSuite.fpSprite]");
    const auto fpSelectSection = saved.find("[ShaderSuite.fpSELECT]");
    expect_true(fpSpriteSection != std::string::npos &&
                    saved.find("Filter = CatmullRom", fpSpriteSection) !=
                        std::string::npos &&
                    fpSelectSection != std::string::npos &&
                    saved.find("Filter = Native", fpSelectSection) !=
                        std::string::npos,
                "D7 sprite profiles should serialize their independent filters");
  }

  iee::core::EngineConfig loaded{};
  expect_true(iee::core::ConfigManager::load(tempPath, loaded),
              "ConfigManager::load should parse shader config");
  expect_true(!loaded.dumpEngineShaders, "dumpEngineShaders should round-trip as false");
  expect_true(loaded.enableDebugHotkeys, "enableDebugHotkeys should round-trip as true");
  expect_true(!loaded.enableWaterEffect, "enableWaterEffect should round-trip as false");
  expect_true(loaded.enableWaterOverlayRoute2 && loaded.waterOverlayStrength == 0.15f,
              "Overlay experiment mode and dosage should round-trip independently");
  expect_true(loaded.enableParallelWaterValidation, "Parallel water validation should round-trip");
  expect_true(loaded.shaderSuiteEnabled,
              "shaderSuiteEnabled should round-trip as true");
  const auto& creatureHd = loaded.creatureHdShaderProfile;
  expect_true(creatureHd.enabled &&
                  creatureHd.colorSpace ==
                      iee::core::shader_suite::ColorSpace::SrgbLinear &&
                  creatureHd.sharpen == 0.25f && creatureHd.gamma == 1.8f &&
                  creatureHd.contrast == 1.2f && creatureHd.brightness == -0.15f &&
                  creatureHd.saturation == 0.9f && creatureHd.hueDegrees == 45.0f &&
                  creatureHd.outlineMode ==
                      iee::core::shader_suite::OutlineMode::Dshaders &&
                  creatureHd.outlineSize == 1.75f &&
                  creatureHd.selectedOutlineSize == 3.25f,
              "CreatureHD profile should round-trip independently of the suite master");
  const auto& fpSprite = loaded.fpSpriteShaderProfile;
  const auto& fpSelect = loaded.fpSelectShaderProfile;
  expect_true(fpSprite.enabled &&
                  fpSprite.filter == iee::core::shader_suite::Filter::CatmullRom &&
                  fpSprite.colorSpace ==
                      iee::core::shader_suite::ColorSpace::SrgbLinear &&
                  fpSprite.sharpen == -0.5f && fpSprite.gamma == 1.02f &&
                  fpSprite.contrast == 1.1f && fpSprite.brightness == 0.05f &&
                  fpSprite.saturation == 1.2f && fpSprite.hueDegrees == -5.0f &&
                  fpSprite.outlineMode ==
                      iee::core::shader_suite::OutlineMode::Dshaders &&
                  fpSprite.outlineSize == 2.0f,
              "fpSprite D7 profile should round-trip independently");
  expect_true(fpSelect.enabled &&
                  fpSelect.filter == iee::core::shader_suite::Filter::Native &&
                  fpSelect.outlineSize == 3.5f,
              "fpSELECT D7 profile should round-trip independently");
  expect_true(loaded.enableBamUiTextureProbe,
              "enableBamUiTextureProbe should round-trip as true");
  expect_true(loaded.enableItemIconX2, "enableItemIconX2 should round-trip as true");
  expect_true(loaded.enableAreaAnimationX4,
              "enableAreaAnimationX4 should round-trip as true");
  expect_true(loaded.enableNativeOcclusionProbe,
              "enableNativeOcclusionProbe should round-trip as true");
  expect_true(loaded.enableNativeOcclusionBridge,
              "enableNativeOcclusionBridge should round-trip as true");
  expect_true(loaded.enableCreatureSpriteUpscaleTest,
              "enableCreatureSpriteUpscaleTest should round-trip as true");
  expect_true(loaded.enableCreatureSpriteX2Test,
              "enableCreatureSpriteX2Test should round-trip as true");
  expect_true(loaded.enableCreatureSpriteLinearFiltering,
              "enableCreatureSpriteLinearFiltering should round-trip as true");
  expect_true(loaded.creatureSpriteFilter == iee::core::CreatureSpriteFilterMode::CatmullRom,
              "creatureSpriteFilter should round-trip independently of the legacy bool");
  expect_true(loaded.creature_sprite_upscale_enabled(),
              "saved xN and legacy activation keys should keep the helper enabled");
  expect_true(loaded.enableBigLogoX4Test, "enableBigLogoX4Test should round-trip as true");
  expect_true(loaded.enableMainMenuX4Test, "enableMainMenuX4Test should round-trip as true");
  expect_true(loaded.enableSelectorX4, "selector-only activation should round-trip independently");
  expect_true(loaded.enableMenuX2Test, "enableMenuX2Test should round-trip as true");
  expect_true(loaded.enablePerformanceLogging,
              "enablePerformanceLogging should round-trip as true");
  expect_true(loaded.enableTilePageDiagnostics,
              "enableTilePageDiagnostics should round-trip as true");
  expect_eq(loaded.mapAreaZoomMaxStepMs, std::uint32_t{32}, "map zoom step limit should round-trip");
  expect_true(loaded.enableMapAreaZoomCatchUp, "zoom catch-up should round-trip");
  expect_true(loaded.enableMapPagePrewarm,
              "enableMapPagePrewarm should round-trip as true");
  expect_true(loaded.enableMapPageOffframeProbe,
              "enableMapPageOffframeProbe should round-trip as true");
  expect_true(loaded.enableMapPageOffframeConsume,
              "enableMapPageOffframeConsume should round-trip as true");
  expect_eq(loaded.mapPagePrewarmPagesPerFrame, std::uint32_t{3},
            "map-page per-frame limit should round-trip");
  expect_eq(loaded.mapPagePrewarmBudgetMs, 5.5f,
            "map-page time budget should round-trip");
  expect_eq(loaded.mapPagePrewarmMaxPages, std::uint32_t{72},
            "map-page plan cap should round-trip");
  expect_eq(loaded.mapPagePrewarmDelayFrames, std::uint32_t{12},
            "map-page delay should round-trip");

  std::error_code ec;
  std::filesystem::remove(tempPath, ec);
}

void write_bytes(std::vector<std::byte>& buffer, std::size_t offset, const void* data,
                 std::size_t size) {
  if (offset + size > buffer.size()) {
    buffer.resize(offset + size);
  }
  std::memcpy(buffer.data() + offset, data, size);
}

constexpr std::uint32_t dds_four_cc(char a, char b, char c, char d) noexcept {
  return static_cast<std::uint32_t>(static_cast<unsigned char>(a)) |
         (static_cast<std::uint32_t>(static_cast<unsigned char>(b)) << 8) |
         (static_cast<std::uint32_t>(static_cast<unsigned char>(c)) << 16) |
         (static_cast<std::uint32_t>(static_cast<unsigned char>(d)) << 24);
}

void write_u32(std::vector<std::byte>& buffer, std::size_t offset, std::uint32_t value) {
  if (offset + sizeof(value) > buffer.size()) buffer.resize(offset + sizeof(value));
  for (std::size_t index = 0; index < sizeof(value); ++index) {
    buffer[offset + index] = static_cast<std::byte>((value >> (index * 8)) & 0xFF);
  }
}

void write_u16(std::vector<std::byte>& buffer, std::size_t offset, std::uint16_t value) {
  if (offset + sizeof(value) > buffer.size()) buffer.resize(offset + sizeof(value));
  for (std::size_t index = 0; index < sizeof(value); ++index) {
    buffer[offset + index] = static_cast<std::byte>((value >> (index * 8)) & 0xFF);
  }
}

void write_u64(std::vector<std::byte>& buffer, std::size_t offset, std::uint64_t value) {
  if (offset + sizeof(value) > buffer.size()) buffer.resize(offset + sizeof(value));
  for (std::size_t index = 0; index < sizeof(value); ++index) {
    buffer[offset + index] = static_cast<std::byte>((value >> (index * 8)) & 0xFF);
  }
}

void test_item_icon_x2_registry() {
#ifdef _WIN32
  namespace fs = std::filesystem;
  const auto root = fs::temp_directory_path() / "iee-item-icon-x2-registry-test";
  std::error_code ec;
  fs::remove_all(root, ec);
  fs::create_directories(root, ec);
  expect_true(!ec, "item-icon registry fixture directory should be created");

  constexpr std::size_t headerBytes = 40;
  constexpr std::size_t recordBytes = 40;
  constexpr std::size_t recordCount = 2;
  constexpr std::size_t replacementBytes = 16;
  std::vector<std::byte> pack(headerBytes + recordBytes * recordCount +
                              replacementBytes * recordCount);
  const std::array<char, 8> magic{{'I', 'E', 'E', 'I', 'C', 'X', '2', '\0'}};
  write_bytes(pack, 0, magic.data(), magic.size());
  write_u32(pack, 8, 2);
  write_u32(pack, 12, 2);
  write_u32(pack, 16, recordCount);
  write_u32(pack, 20, static_cast<std::uint32_t>(recordBytes));
  write_u64(pack, 24, headerBytes + recordBytes * recordCount);
  write_u64(pack, 32, pack.size());
  const std::array<char, 8> resref{{'T', 'E', 'S', 'T', '\0', '\0', '\0', '\0'}};
  for (std::size_t record = 0; record < recordCount; ++record) {
    const auto base = headerBytes + record * recordBytes;
    write_bytes(pack, base, resref.data(), resref.size());
    write_u16(pack, base + 8, 0);
    write_u16(pack, base + 10, static_cast<std::uint16_t>(record));
    write_u16(pack, base + 12, 1);
    write_u16(pack, base + 14, 1);
    write_u16(pack, base + 16, 2);
    write_u16(pack, base + 18, 2);
    write_u32(pack, base + 20, static_cast<std::uint32_t>(1 - record));
    write_u64(pack, base + 24,
              headerBytes + recordBytes * recordCount + record * replacementBytes);
    write_u32(pack, base + 32, replacementBytes);
    for (std::size_t index = 0; index < replacementBytes; ++index) {
      pack[headerBytes + recordBytes * recordCount + record * replacementBytes + index] =
          static_cast<std::byte>(index + record);
    }
  }
  {
    std::ofstream stream(root / "ItemIcons-X2.registry", std::ios::binary);
    stream.write(reinterpret_cast<const char*>(pack.data()),
                 static_cast<std::streamsize>(pack.size()));
  }

  expect_true(iee::item_icon_x2::prepare(root) && iee::item_icon_x2::ready(),
              "valid item-icon registry should load");
  iee::item_icon_x2::FrameHandle first{};
  iee::item_icon_x2::FrameHandle second{};
  expect_true(iee::item_icon_x2::resolve_frame(resref, 0, 0, 0, 1, 1, first),
              "cycle slot zero should resolve by CVidCell identity");
  expect_true(iee::item_icon_x2::resolve_frame(resref, 0, 1, 0, 1, 1, second) &&
                  !(second == first),
              "cycle slot one should resolve to its own mapping");
  iee::item_icon_x2::FrameHandle normalized{};
  expect_true(iee::item_icon_x2::resolve_frame(resref, 4, 3, 1, 1, 1, normalized) &&
                  normalized == second,
              "invalid sequence and looping overflow should normalize like CVidCell");
  expect_true(iee::item_icon_x2::resolve_frame(resref, 0, -1, 1, 1, 1, normalized) &&
                  normalized == second,
              "negative looping frame should normalize modulo cycle size");
  expect_true(!iee::item_icon_x2::resolve_frame(resref, 0, 0, 0, 2, 1, normalized),
              "logical dimension mismatch should fail closed");
  iee::item_icon_x2::release();
  fs::remove_all(root, ec);
#endif
}

std::vector<std::byte> make_test_pvrz(std::uint32_t format = 11,
                                     std::uint32_t width = 8,
                                     std::uint32_t height = 8) {
  const std::size_t blockBytes = format == 7 ? 8 : 16;
  const std::size_t payloadBytes = ((width + 3u) / 4u) * ((height + 3u) / 4u) * blockBytes;
  iee::game::PVRTextureHeaderV3 header{};
  header.u32Version = 0x03525650u;
  header.u64PixelFormatlo = format;
  header.u32Height = height;
  header.u32Width = width;
  header.u32Depth = 1;
  header.u32NumSurfaces = 1;
  header.u32NumFaces = 1;
  header.u32MIPMapCount = 1;

  std::vector<std::byte> decoded(sizeof(header) + payloadBytes);
  std::memcpy(decoded.data(), &header, sizeof(header));
  for (std::size_t index = sizeof(header); index < decoded.size(); ++index) {
    decoded[index] = static_cast<std::byte>(index & 0xFFu);
  }

  uLongf compressedSize = compressBound(static_cast<uLong>(decoded.size()));
  std::vector<std::byte> fileBytes(4 + compressedSize);
  write_u32(fileBytes, 0, static_cast<std::uint32_t>(decoded.size()));
  const int result = compress2(
      reinterpret_cast<Bytef*>(fileBytes.data() + 4), &compressedSize,
      reinterpret_cast<const Bytef*>(decoded.data()), static_cast<uLong>(decoded.size()),
      Z_BEST_SPEED);
  expect_eq(result, Z_OK, "zlib should build the PVRZ test fixture");
  fileBytes.resize(4 + compressedSize);
  return fileBytes;
}

void test_map_page_shadow_pvrz_validation() {
  using iee::core::PvrzPrepareLimits;
  using iee::core::PvrzPrepareStatus;
  using iee::core::prepare_pvrz_bytes;

  const auto valid = make_test_pvrz();
  const auto prepared = prepare_pvrz_bytes(valid);
  expect_true(prepared.status == PvrzPrepareStatus::Ready,
              "valid DXT5 PVRZ should prepare off-frame");
  expect_eq(prepared.width, std::uint32_t{8}, "prepared PVR width should match");
  expect_eq(prepared.height, std::uint32_t{8}, "prepared PVR height should match");
  expect_eq(prepared.pixelFormat, std::uint32_t{11}, "prepared PVR format should be DXT5");
  expect_eq(prepared.decodedBytes, std::uint64_t{116},
            "prepared PVR should retain the exact immutable byte count");
  const auto expectedCrc = static_cast<std::uint32_t>(crc32(
      crc32(0L, Z_NULL, 0), reinterpret_cast<const Bytef*>(valid.data() + 4),
      static_cast<uInt>(valid.size() - 4)));
  expect_eq(prepared.compressedCrc32, expectedCrc,
            "prepared PVR should fingerprint the exact native zlib stream");

  const auto partialInflate = [](const void*, std::size_t, void* output,
                                 std::size_t size) noexcept {
    std::memset(output, 0xA5, size);
    return false;
  };
  const auto fallback = prepare_pvrz_bytes(valid, {}, partialInflate);
  expect_true(fallback.status == PvrzPrepareStatus::Ready &&
                  fallback.decoded == prepared.decoded &&
                  fallback.compressedCrc32 == prepared.compressedCrc32,
              "Worker zlib fallback must overwrite a rejected fast decode");
  const auto dxt1 = prepare_pvrz_bytes(make_test_pvrz(7));
  expect_true(dxt1.status == PvrzPrepareStatus::Ready,
              "valid DXT1 PVRZ should prepare off-frame");

  auto unsupported = make_test_pvrz(15);
  expect_true(prepare_pvrz_bytes(unsupported).status == PvrzPrepareStatus::InvalidPvr,
              "unsupported PVR formats should fail closed");

  auto truncated = valid;
  truncated.pop_back();
  expect_true(prepare_pvrz_bytes(truncated, {}, partialInflate).status ==
                  PvrzPrepareStatus::InflateError,
              "truncated zlib streams should fail closed");

  PvrzPrepareLimits decodedLimit{};
  decodedLimit.maximumDecodedBytes = 100;
  expect_true(prepare_pvrz_bytes(valid, decodedLimit).status ==
                  PvrzPrepareStatus::InvalidEnvelope,
              "declared PVR sizes above the bound should fail before allocation");

  auto badEnvelope = valid;
  write_u32(badEnvelope, 0, 0xFFFFFFFFu);
  expect_true(prepare_pvrz_bytes(badEnvelope).status ==
                  PvrzPrepareStatus::InvalidEnvelope,
              "implausible decoded sizes should fail before inflate");
}


iee::core::PvrzPreparedPage prepare_test_private_page(const iee::core::PrivatePageEntry&) {
  return iee::core::prepare_pvrz_bytes(make_test_pvrz());
}
std::atomic<bool> g_prepareEntered{false}, g_prepareRelease{false};
iee::core::PvrzPreparedPage prepare_blocked_private_page(const iee::core::PrivatePageEntry& e) {
  g_prepareEntered.store(true);
  while (!g_prepareRelease.load()) std::this_thread::yield();
  return prepare_test_private_page(e);
}

void test_map_page_prepare_queue() {
  using namespace iee::core;
  const auto page = prepare_test_private_page({});
  const auto entry = [&](const char* name) {
    return PrivatePageEntry{name, "private/test.b1pvrz",
        static_cast<std::uint32_t>(page.compressedBytes),
        static_cast<std::uint32_t>(page.decodedBytes), page.compressedCrc32};
  };
  MapPagePrepareQueue queue;
  const auto budget = kPrepareScratchBytes + page.compressedBytes + page.decodedBytes;
  expect_true(queue.configure({entry("A090000"), entry("A090001")}, budget),
              "B1 should accept a bounded two-page plan");
  expect_true(!queue.try_claim("A090000"), "inactive B1 should not claim");
  queue.activate(true);
  const auto generation = queue.generation();
  queue.activate(true);
  expect_eq(queue.generation(), generation, "same plan must be idempotent");
  expect_true(queue.work_one(prepare_test_private_page), "worker should prepare first page");
  expect_true(!queue.work_one(prepare_test_private_page), "budget must block second allocation");
  auto claim = queue.try_claim("A090000");
  expect_true(static_cast<bool>(claim), "prepared page should be borrowed");
  if (claim) expect_true(claim.page()->decoded == page.decoded, "claim must retain exact bytes");
  expect_true(!queue.try_claim("A090000"), "nested claim cannot borrow outer slot");
  queue.activate(false);
  queue.activate(true);
  expect_true(!claim.current(), "old generation must fail consume guard");
  expect_true(!queue.work_one(prepare_test_private_page), "held claim retains memory reservation");
  if (claim) expect_true(claim.page()->decoded == page.decoded, "invalidation cannot destroy held bytes");
  claim = {};
  expect_true(queue.reserved_bytes() == page.decodedBytes,
              "render release must leave destruction and accounting to worker");
  expect_true(queue.work_one(prepare_test_private_page), "worker reclaims and prepares new generation");
  auto renewed = queue.try_claim("A090000");
  expect_true(static_cast<bool>(renewed), "same page can prepare in later generation");
  renewed = {};
  expect_true(queue.work_one(prepare_test_private_page), "next page follows recycled first slot");
  auto second = queue.try_claim("A090001");
  expect_true(static_cast<bool>(second), "second page should become available");
  second = {};
  queue.activate(false);
  (void)queue.work_one(nullptr);
  expect_eq(queue.reserved_bytes(), std::size_t{0}, "worker should retire every released buffer");
  expect_true(queue.peak_bytes() <= budget, "peak includes admitted in-flight bytes");

  auto wrong = entry("A090000");
  wrong.crc32 ^= 1;
  expect_true(queue.configure({wrong}), "test stale private index");
  queue.activate(true);
  (void)queue.work_one(prepare_test_private_page);
  expect_true(!queue.try_claim("A090000"), "stale private CRC must never publish");
  expect_eq(queue.failures(), std::uint64_t{1}, "stale private input should count failure");
  expect_eq(queue.reserved_bytes(), std::size_t{0}, "rejected buffer must return reservation");
  expect_true(!queue.configure({entry("A090000"), entry("A090000")}),
              "duplicate page identities must fail closed");

  expect_true(queue.configure({entry("A090000"), entry("A090001")}, budget),
              "set up resident-page retirement");
  queue.activate(true);
  (void)queue.work_one(prepare_test_private_page);
  queue.retire_resident("A090000");
  expect_true(queue.work_one(prepare_test_private_page),
              "resident first page must free admission for later missing page");
  auto remaining = queue.try_claim("A090001");
  expect_true(static_cast<bool>(remaining), "missing page must not starve behind resident copy");
  remaining = {};
  queue.activate(false); (void)queue.work_one(nullptr);

  expect_true(queue.configure({entry("A100079"), entry("A100029")}, budget),
              "set up CPU priority retirement");
  queue.activate(true);
  const auto expiredGeneration = queue.generation();
  (void)queue.work_one(prepare_test_private_page);
  expect_true(queue.ready_on_worker("A100079", expiredGeneration), "worker should see a ready priority page");
  queue.retire("A100079", expiredGeneration);
  expect_true(!queue.ready_on_worker("A100079", expiredGeneration), "worker must exclude expired priority pages");
  expect_true(queue.work_one(prepare_test_private_page),
              "unused priority buffer must free admission for the historical plan");
  expect_true(!queue.try_reserve_ready("A100079"), "expired priority buffer must be unavailable");
  queue.activate(false);
  queue.activate(true);
  (void)queue.work_one(prepare_test_private_page);
  queue.retire("A100079", expiredGeneration);
  expect_true(static_cast<bool>(queue.try_reserve_ready("A100079")),
              "previous timeout must not retire a freshly prepared generation");
  queue.activate(false); (void)queue.work_one(nullptr);

  expect_true(queue.configure({entry("A100010"), entry("A100001")}, budget),
              "deferred priority uses the same bounded queue");
  const std::array<std::string, 1> priorityNames{"A100001"};
  const std::array<std::string_view, 1> replaceableNames{"A100010"};
  queue.activate(true);
  (void)queue.work_one(prepare_test_private_page);
  MapPagePrepareQueue::DeferredPriority deferred{
      queue.generation(), priorityNames, replaceableNames};
  auto visible = queue.try_reserve_ready("A100010");
  expect_true(visible && !queue.work_one(prepare_test_private_page, &deferred),
              "deferred priority cannot recycle an active borrower");
  visible.defer();
  expect_true(queue.work_one(prepare_test_private_page, &deferred),
              "deferred priority can replace a ready speculative page");
  expect_eq(deferred.replacements, std::size_t{1}, "one replacement for one selected page");
  expect_true(queue.ready_on_worker("A100001", deferred.generation), "selected page should be ready");
  expect_true(!queue.ready_on_worker("A100010", deferred.generation), "replaced slot must be empty");
  expect_true(queue.peak_bytes() <= budget, "deferred preparation stays inside the same byte budget");
  queue.activate(false);
  queue.activate(true);
  expect_true(!queue.work_one(prepare_test_private_page, &deferred), "stale trigger cannot prepare in a new generation");
  expect_true(queue.work_one(prepare_test_private_page), "initial index order resumes in a new generation");
  expect_true(queue.ready_on_worker("A100010", queue.generation()), "new generation restores original speculation");
  queue.activate(false); (void)queue.work_one(nullptr);

  expect_true(queue.configure({entry("A090000")}), "set up held reader");
  queue.activate(true);
  g_prepareEntered.store(false); g_prepareRelease.store(false);
  std::thread worker([&] { (void)queue.work_one(prepare_blocked_private_page); });
  while (!g_prepareEntered.load()) std::this_thread::yield();
  // A watchdog releases the reader even if a regression incorrectly waits;
  // the assertion then fails without leaving the suite deadlocked.
  std::atomic<bool> returned{false};
  std::thread watchdog([&] {
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(1);
    while (!returned.load() && std::chrono::steady_clock::now() < deadline)
      std::this_thread::yield();
    g_prepareRelease.store(true);
  });
  auto missed = queue.try_claim("A090000");
  const bool returnedBeforeReader = !g_prepareRelease.load();
  returned.store(true);
  watchdog.join(); worker.join();
  expect_true(!missed && returnedBeforeReader, "native miss must not wait for in-flight reader");
  expect_true(!queue.try_claim("A090000"), "late publication after native fallback must be discarded");
  expect_eq(queue.reserved_bytes(), std::size_t{0}, "late result must be reclaimed off render");

  expect_true(queue.configure({entry("A090000")}), "set up in-flight generation cancellation");
  queue.activate(true);
  g_prepareEntered.store(false); g_prepareRelease.store(false);
  std::thread cancelledWorker([&] { (void)queue.work_one(prepare_blocked_private_page); });
  while (!g_prepareEntered.load()) std::this_thread::yield();
  queue.activate(false);
  queue.activate(true);
  g_prepareRelease.store(true);
  cancelledWorker.join();
  expect_eq(queue.reserved_bytes(), std::size_t{0}, "old in-flight result must not publish in new area");
  expect_true(queue.work_one(prepare_test_private_page), "new generation can prepare after cancellation");
  auto afterCancel = queue.try_claim("A090000");
  expect_true(afterCancel && afterCancel.current(), "only new-generation bytes can be claimed");
  afterCancel = {};
  queue.activate(false); (void)queue.work_one(nullptr);

  std::vector<PrivatePageEntry> many;
  for (const auto* name : {"A090000", "A090001", "A090002", "A090003", "A090004", "A090005"})
    many.push_back(entry(name));
  expect_true(queue.configure(many), "B1 should plan beyond legacy four claims");
  queue.activate(true);
  for (const auto& e : many) {
    expect_true(queue.work_one(prepare_test_private_page), "prepare sequential page");
    auto next = queue.try_claim(e.resref);
    expect_true(static_cast<bool>(next), "all six pages should consume without diagnostic quota");
  }
  queue.activate(false); (void)queue.work_one(nullptr);
  expect_eq(queue.reserved_bytes(), std::size_t{0}, "no leak after six claims");
}

iee::core::ShadowPageIdentity make_shadow_identity(std::uint64_t generation,
                                                    std::int32_t page) {
  return {
      .generation = generation,
      .areaResref = "AR0900",
      .tilesetResref = "AR0900",
      .pageResref = "A0900" + std::to_string(page),
      .pageNumber = page,
  };
}

void test_map_page_preload_contract() {
  using namespace iee::core;
  const auto page = prepare_test_private_page({});
  const auto entry = [&](const char* name) {
    return PrivatePageEntry{name, "private/test.b1pvrz",
        static_cast<std::uint32_t>(page.compressedBytes),
        static_cast<std::uint32_t>(page.decodedBytes), page.compressedCrc32};
  };
  MapPagePrepareQueue queue;
  const auto budget = kPrepareScratchBytes + page.compressedBytes + page.decodedBytes;
  expect_true(queue.configure({entry("A090000"), entry("A090001")}, budget), "preload setup");
  queue.activate(true);
  expect_true(!queue.try_reserve_ready("A090000"), "unready preload must skip");
  expect_eq(queue.misses(), std::uint64_t{0}, "preload misses are not native misses");
  expect_true(queue.work_one(prepare_test_private_page), "skip must not cancel pending preparation");
  auto claim = queue.try_reserve_ready("A090000");
  expect_true(static_cast<bool>(claim), "ready preload owns exact buffer");
  expect_true(!queue.try_reserve_ready("A090000"), "nested reservation cannot steal buffer");
  expect_true(!queue.work_one(prepare_test_private_page), "held preload remains budgeted");
  claim.defer();
  expect_eq(queue.reserved_bytes(), page.decodedBytes, "deferral keeps allocation");
  auto natural = queue.try_claim("A090000");
  expect_true(static_cast<bool>(natural), "deferred page remains available to normal Demand");
  natural = {};
  expect_true(queue.work_one(prepare_test_private_page), "consumption frees budget for next page");
  auto second = queue.try_reserve_ready("A090001");
  expect_true(static_cast<bool>(second), "second prepared page can preload");
  queue.activate(false);
  queue.activate(true);
  expect_true(!second.current(), "transition invalidates speculative reservation");
  second.defer();
  expect_true(queue.work_one(prepare_test_private_page), "worker recycles stale deferred buffer");
  auto final = queue.try_reserve_ready("A090000");
  expect_true(static_cast<bool>(final), "new generation can reserve again");
  final = {};
  (void)queue.work_one(prepare_test_private_page);
  expect_true(!queue.try_reserve_ready("A090000"), "used reservation is not retried");
  queue.activate(false);
  (void)queue.work_one(nullptr);
  expect_eq(queue.reserved_bytes(), std::size_t{0}, "cleanup releases all private bytes");
  expect_true(queue.peak_bytes() <= budget, "preloading cannot raise private memory cap");

  std::vector<MapPageBinding> bindings;
  std::istringstream good("IEE_PRELOAD_BINDINGS_V1 AR0900\nPAGE A090000 AR0900 0 0\nPAGE YU4T600 YFU4T6 0 0\n");
  expect_true(parse_map_page_bindings(good, bindings) && bindings.size() == 2, "base and overlay metadata");
  for (auto text : {"IEE_PRELOAD_BINDINGS_V1 AR0300\nPAGE A090000 AR0900 0 0",
                    "IEE_PRELOAD_BINDINGS_V1 AR1000\nPAGE A100000 AR1000 0 0",
                    "IEE_PRELOAD_BINDINGS_V2 AR1000\nPAGE YU4T600 YFU4T6 0 0",
                    "IEE_PRELOAD_BINDINGS_V1 AR0900\nPAGE A090001 AR0900 0 0",
                    "IEE_PRELOAD_BINDINGS_V1 AR0900\nPAGE A090000 AR0900 0 0\nPAGE A090000 AR0900 0 0",
                    "IEE_PRELOAD_BINDINGS_V1 AR0900\nPAGE A090000 AR0900 0",
                    "IEE_PRELOAD_BINDINGS_V1 AR0900\nPAGE A090000 AR0900 0 -1"}) {
    std::istringstream bad(text);
    expect_true(!parse_map_page_bindings(bad, bindings) && bindings.empty(), "bad metadata fails closed");
  }
  std::string trialArea;
  std::istringstream viewport("IEE_PRELOAD_BINDINGS_V2 AR1000\nPAGE A100029 AR1000 29 1421\n");
  expect_true(parse_map_page_bindings(viewport, bindings, &trialArea) && trialArea == "AR1000" &&
                  bindings.size() == 1, "viewport trial only accepts its explicit base tileset");
  MapPagePreloadPolicy sixtyHertz(1000.0 / 60.0);
  expect_true(sixtyHertz.admit(1, 16.7, 0, 4194356, 95), "60Hz steady frame may preload");
  expect_true(!sixtyHertz.admit(1, 22.0, 0, 4194356, 95), "60Hz skips after a slowdown");
  expect_true(!sixtyHertz.admit(1, 33.333, 0, 4194356, 95), "60Hz skips a 30 FPS interval");
  MapPagePreloadPolicy policy;
  expect_true(policy.admit(1, 33.333, 0, 16777268, 95), "30fps limiter must not starve preload");
  expect_true(!policy.admit(1, 35.4, 0, 4194356, 95), "30 FPS still skips after a slowdown");
  expect_true(!policy.admit(1, 50, 0, 16777268, 95), "skip after slow frame");
  expect_true(!policy.admit(1, 16, 0, 16777268, 96), "retain native cache reserve");
  expect_true(!policy.admit(1, 16, 3, 16777268, 0), "validation time counts against budget");
  expect_true(!policy.admit(1, -1, 0, 16777268, 0), "unknown interval is not safe admission");
  expect_true(!policy.admit(1, 16, 0, kShadowMaximumDecodedBytes + 1, 0), "reject oversized page");
  expect_true(!policy.admit(1, std::numeric_limits<double>::quiet_NaN(), 0, 52, 0), "reject NaN");
  policy.completed(1, 4, true);
  expect_true(!policy.admit(1, 16, 0, 52, 0), "at most one native upload per presentation");
  expect_true(policy.admit(2, 16, 0, 52, 0), "next presentation may preload");
  policy.completed(2, 8.1, true);
  expect_true(policy.stopped() && !policy.admit(3, 16, 0, 52, 0), "overrun stops generation");
  policy = {};
  policy.completed(1, 1, false);
  expect_true(policy.stopped(), "failed substitution or cache validation stops generation");
  const std::array<std::uintptr_t, 4> before{1, 2, 0, 0}, reordered{3, 2, 1, 0}, evicted{3, 1, 0, 0};
  expect_true(preserves_pvr_cache(before, reordered), "LRU reorder is not eviction");
  expect_true(!preserves_pvr_cache(before, evicted), "native eviction must stop further preload");
}

void test_map_page_shadow_queue_bounds_and_generations() {
  using iee::core::MapPageShadowQueue;
  using iee::core::PvrzPrepareStatus;
  using iee::core::ShadowObservationStatus;

  MapPageShadowQueue queue({.maximumPendingPages = 2,
                            .maximumCompletedPages = 1,
                            .maximumCompletedBytes = 256});
  queue.restart();
  const auto generation = queue.generation();
  const auto first = make_shadow_identity(generation, 0);
  expect_true(queue.submit({first, "A090000.PVRZ"}),
              "first shadow page should enter the bounded queue");
  expect_true(queue.submit({first, "A090000.PVRZ"}),
              "duplicate shadow pages should coalesce");
  expect_true(queue.inspect(first) == ShadowObservationStatus::NotReady,
              "a queued just-in-time page should report not-ready without retiring");

  iee::core::ShadowPageJob active;
  expect_true(queue.wait_take(active), "worker should receive the queued page");
  iee::core::ShadowPreparedResult ready;
  ready.identity = active.identity;
  ready.page.status = PvrzPrepareStatus::Ready;
  ready.page.compressedBytes = 64;
  ready.page.decodedBytes = 128;
  ready.page.prepareNanoseconds = 500;
  ready.page.decoded.resize(128);
  expect_true(queue.publish(std::move(ready)),
              "prepared immutable bytes should publish within the memory bound");
  expect_true(queue.inspect(first) == ShadowObservationStatus::Ready,
              "a completed just-in-time page should report ready without moving its buffer");
  const auto observation = queue.observe(first);
  expect_true(observation.status == ShadowObservationStatus::Ready,
              "native demand should observe and retire a ready shadow page");
  expect_eq(observation.decodedBytes, std::uint64_t{128},
            "ready observation should preserve preparation metrics");
  expect_true(queue.inspect(first) == ShadowObservationStatus::Unplanned,
              "retiring a ready page should remove it from readiness inspection");

  const auto claimIdentity = make_shadow_identity(generation, 10);
  expect_true(queue.submit({claimIdentity, "A090010.PVRZ"}),
              "claim fixture should enter the queue");
  iee::core::ShadowPageJob claimJob;
  expect_true(queue.wait_take(claimJob), "worker should receive the claim fixture");
  iee::core::ShadowPreparedResult claimReady;
  claimReady.identity = claimJob.identity;
  claimReady.page.status = PvrzPrepareStatus::Ready;
  claimReady.page.compressedBytes = 64;
  claimReady.page.decodedBytes = 128;
  claimReady.page.compressedCrc32 = 0x12345678u;
  claimReady.page.decoded.resize(128, std::byte{0x5A});
  expect_true(queue.publish(std::move(claimReady)),
              "ready canary bytes should publish within the bound");
  auto claim = queue.claim(claimIdentity);
  expect_true(claim.status == ShadowObservationStatus::Ready,
              "a ready canary should move out of the queue");
  expect_eq(claim.page.decoded.size(), std::size_t{128},
            "claim should retain the immutable decoded bytes without copying");
  expect_eq(claim.page.compressedCrc32, std::uint32_t{0x12345678},
            "claim should retain its compressed-stream identity");
  expect_eq(queue.snapshot().completedBytes, std::size_t{0},
            "claim should release queue memory accounting immediately");

  const auto second = make_shadow_identity(generation, 1);
  const auto third = make_shadow_identity(generation, 2);
  const auto fourth = make_shadow_identity(generation, 3);
  expect_true(queue.submit({second, "A090001.PVRZ"}) &&
                  queue.submit({third, "A090002.PVRZ"}),
              "queue should accept its exact pending capacity");
  expect_true(!queue.submit({fourth, "A090003.PVRZ"}),
              "queue should reject work above its pending capacity");
  expect_true(queue.observe(second).status == ShadowObservationStatus::NotReady,
              "native demand should cancel queued work that was not ready");
  expect_true(queue.observe(fourth).status == ShadowObservationStatus::Unplanned,
              "unplanned native demand should remain an explicit miss");

  iee::core::ShadowPageJob staleJob;
  expect_true(queue.wait_take(staleJob), "remaining queued work should become active");
  const auto nextGeneration = queue.begin_generation();
  expect_true(nextGeneration != generation, "area reset should advance the generation");
  iee::core::ShadowPreparedResult stale;
  stale.identity = staleJob.identity;
  stale.page.status = PvrzPrepareStatus::Ready;
  stale.page.decodedBytes = 64;
  stale.page.decoded.resize(64);
  expect_true(!queue.publish(std::move(stale)),
              "a result from the previous area generation should be discarded");
  expect_eq(queue.snapshot().discarded, std::uint64_t{1},
            "stale publication should be counted without retaining bytes");

  std::atomic<bool> waitReturned{false};
  std::thread waiter([&] {
    iee::core::ShadowPageJob unused;
    waitReturned.store(!queue.wait_take(unused), std::memory_order_release);
  });
  queue.request_stop();
  waiter.join();
  expect_true(waitReturned.load(std::memory_order_acquire),
              "shutdown should wake and stop an idle worker");
  expect_eq(queue.snapshot().completedBytes, std::size_t{0},
            "shutdown should release every prepared CPU buffer");
}

void test_map_page_shadow_idle_cancellation() {
  using iee::core::MapPageShadowQueue;
  using iee::core::PvrzPrepareStatus;
  using iee::core::ShadowObservationStatus;

  MapPageShadowQueue queue({.maximumPendingPages = 2,
                            .maximumCompletedPages = 1,
                            .maximumCompletedBytes = 256});
  queue.restart();
  const auto generation = queue.generation();
  const auto activeIdentity = make_shadow_identity(generation, 0);
  const auto pendingIdentity = make_shadow_identity(generation, 1);
  expect_true(queue.submit({activeIdentity, "A090000.PVRZ"}),
              "the idle-cancellation fixture should accept its active page");
  iee::core::ShadowPageJob active;
  expect_true(queue.wait_take(active),
              "the idle-cancellation worker should own one file identity");
  expect_true(queue.submit({pendingIdentity, "A090001.PVRZ"}),
              "the idle-cancellation fixture should retain one queued page");

  const auto cancelled = queue.cancel_remaining();
  expect_true(cancelled.inFlight && cancelled.pendingPages == 1 &&
                  cancelled.completedPages == 0,
              "wide-view cancellation should drop queued work but expose the active reader");
  expect_true(queue.inspect(activeIdentity) == ShadowObservationStatus::NotReady,
              "the active identity must remain known until its file handle is retired");
  expect_true(queue.inspect(pendingIdentity) == ShadowObservationStatus::Unplanned,
              "queued work should disappear immediately at the wide-view boundary");
  expect_true(!queue.submit({pendingIdentity, "A090001.PVRZ"}),
              "the cancelled area generation must reject new background work");

  iee::core::ShadowPreparedResult retired;
  retired.identity = active.identity;
  retired.page.status = PvrzPrepareStatus::Ready;
  retired.page.decodedBytes = 64;
  retired.page.decoded.resize(64);
  expect_true(!queue.publish(std::move(retired)),
              "the active result should be discarded after wide-view cancellation");
  expect_true(queue.inspect(activeIdentity) == ShadowObservationStatus::Unplanned,
              "worker acknowledgement should retire the last cancelled identity");
  const auto stats = queue.snapshot();
  expect_eq(stats.cancelledPendingPages, std::uint64_t{1},
            "wide-view cancellation should count its queued page");
  expect_eq(stats.discarded, std::uint64_t{1},
            "the post-cancellation active result should be counted as discarded");
  expect_eq(stats.inFlightPages, std::size_t{0},
            "worker acknowledgement should leave no active file reader");
  queue.request_stop();
}

void test_map_page_shadow_inflight_fallback_handshake() {
  using iee::core::MapPageShadowQueue;
  using iee::core::PvrzPrepareStatus;
  using iee::core::ShadowObservation;
  using iee::core::ShadowObservationStatus;

  MapPageShadowQueue queue;
  queue.restart();
  const auto identity = make_shadow_identity(queue.generation(), 10);
  expect_true(queue.submit({identity, "A090010.PVRZ"}),
              "the fallback-race fixture should enter the shadow queue");

  iee::core::ShadowPageJob active;
  expect_true(queue.wait_take(active),
              "the worker should own the fallback-race fixture");
  expect_eq(queue.snapshot().inFlightPages, std::size_t{1},
            "a taken job should expose one explicit in-flight identity");

  std::atomic<bool> nativeReturned{false};
  ShadowObservation observation;
  std::thread nativeFallback([&] {
    observation = queue.observe(identity);
    nativeReturned.store(true, std::memory_order_release);
  });

  bool waiterObserved = false;
  for (int retry = 0; retry < 1'000; ++retry) {
    if (queue.snapshot().nativeFallbackWaiters == 1) {
      waiterObserved = true;
      break;
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(1));
  }
  expect_true(waiterObserved,
              "native fallback should wait while its shadow reader owns the file");
  expect_true(!nativeReturned.load(std::memory_order_acquire),
              "native fallback must not return before worker retirement");

  iee::core::ShadowPreparedResult cancelled;
  cancelled.identity = active.identity;
  cancelled.page.status = PvrzPrepareStatus::Ready;
  cancelled.page.decodedBytes = 64;
  cancelled.page.decoded.resize(64);
  expect_true(!queue.publish(std::move(cancelled)),
              "a fallback-retired in-flight result should be discarded");
  nativeFallback.join();

  expect_true(observation.status == ShadowObservationStatus::NotReady,
              "the acknowledged reader should retain native fallback");
  expect_true(observation.nativeFallbackWaitNanoseconds > 0,
              "the fallback observation should report its retirement wait");
  const auto stats = queue.snapshot();
  expect_eq(stats.nativeFallbackWaits, std::uint64_t{1},
            "the in-flight collision should be counted exactly once");
  expect_eq(stats.inFlightPages, std::size_t{0},
            "worker publication should relinquish the in-flight identity");
  expect_eq(stats.nativeFallbackWaiters, std::size_t{0},
            "the render-side waiter should leave no residual wait state");
  expect_eq(stats.discarded, std::uint64_t{1},
            "the cancelled worker result should be retired without publication");
  queue.request_stop();
}

void test_map_page_consume_gate_contract() {
  using iee::core::kMapPageConsumeMaximumClaimsPerGeneration;
  using iee::core::kShadowMaximumCompletedBytes;
  using iee::core::kShadowMaximumCompletedPages;
  using iee::core::MapPageConsumeGate;
  using iee::core::PvrConsumeEvidence;
  using iee::core::PvrConsumeValidationStatus;
  using iee::core::validate_pvr_consume;

  expect_eq(kMapPageConsumeMaximumClaimsPerGeneration, std::uint32_t{4},
            "Phase 3e-B2f should retain exactly four sequential claims");
  expect_eq(kShadowMaximumCompletedPages, std::size_t{1},
            "Phase 3e-B2f should retain at most one ready page");
  expect_eq(kShadowMaximumCompletedBytes, std::size_t{20u * 1024u * 1024u},
            "the single ready slot should retain one maximum decoded page");
  MapPageConsumeGate gate;
  gate.reset(7);
  expect_true(!gate.exhausted(7), "a reset generation should begin below the consume limit");
  for (std::uint32_t claim = 1; claim <= kMapPageConsumeMaximumClaimsPerGeneration; ++claim) {
    expect_true(gate.try_claim(7), "each claim through the fixed limit should succeed");
    expect_eq(gate.claims(7), claim, "the consume gate should expose its current ordinal");
  }
  expect_true(gate.exhausted(7), "the fixed claim count should exhaust the diagnostic gate");
  expect_true(!gate.try_claim(7), "a generation should never exceed its fixed claim limit");
  expect_true(!gate.try_claim(8), "an unannounced generation should fail closed");
  expect_eq(gate.claims(8), std::uint32_t{0},
            "an unannounced generation should not inherit a claim count");
  gate.reset(8);
  expect_true(gate.try_claim(8), "an explicit area reset should rearm the bounded gate");

  PvrConsumeEvidence evidence{
      .scopeActive = true,
      .expectedReturnAddress = 0x1005,
      .actualReturnAddress = 0x1005,
      .expectedResource = 0x2000,
      .activeResource = 0x2000,
      .nativeData = 0x3000,
      .source = 0x3004,
      .nativeResourceBytes = 104,
      .sourceBytes = 100,
      .preparedCompressedBytes = 104,
      .declaredDecodedBytes = 256,
      .destinationCapacity = 256,
      .preparedDecodedBytes = 256,
      .expectedCompressedCrc32 = 0xAABBCCDD,
      .actualCompressedCrc32 = 0xAABBCCDD,
  };
  expect_true(validate_pvr_consume(evidence) == PvrConsumeValidationStatus::Ready,
              "exact source, size, owner, callsite and CRC evidence should permit a copy");

  auto rejected = evidence;
  rejected.scopeActive = false;
  expect_true(validate_pvr_consume(rejected) ==
                  PvrConsumeValidationStatus::InactiveScope,
              "the global zlib hook should reject calls outside an active Demand scope");
  rejected = evidence;
  rejected.actualReturnAddress += 1;
  expect_true(validate_pvr_consume(rejected) ==
                  PvrConsumeValidationStatus::UnexpectedReturnAddress,
              "any other zlib caller should retain the original wrapper");
  rejected = evidence;
  rejected.activeResource += 1;
  expect_true(validate_pvr_consume(rejected) ==
                  PvrConsumeValidationStatus::ResourceMismatch,
              "a different CResPVR scope should retain native inflate");
  rejected = evidence;
  rejected.source += 1;
  expect_true(validate_pvr_consume(rejected) ==
                  PvrConsumeValidationStatus::SourceMismatch,
              "source must be exactly native pData plus the PVRZ prefix");
  rejected = evidence;
  rejected.destinationCapacity -= 1;
  expect_true(validate_pvr_consume(rejected) ==
                  PvrConsumeValidationStatus::SizeMismatch,
              "native destination capacity must equal the prepared decoded size");
  rejected = evidence;
  rejected.actualCompressedCrc32 ^= 1u;
  expect_true(validate_pvr_consume(rejected) ==
                  PvrConsumeValidationStatus::CrcMismatch,
              "a different native compressed stream must retain native inflate");
}

std::vector<std::byte> make_legacy_dds(std::uint32_t formatCode, std::uint32_t width,
                                       std::uint32_t height, std::uint32_t mipCount,
                                       std::size_t payloadBytes,
                                       std::uint32_t additionalPixelFormatFlags = 0) {
  constexpr std::size_t headerBytes = 128;
  std::vector<std::byte> bytes(headerBytes + payloadBytes);
  constexpr char magic[] = "DDS ";
  write_bytes(bytes, 0, magic, 4);
  write_u32(bytes, 4, 124);  // DDS_HEADER::dwSize
  write_u32(bytes, 12, height);
  write_u32(bytes, 16, width);
  write_u32(bytes, 28, mipCount);
  write_u32(bytes, 76, 32);                                // DDS_PIXELFORMAT::dwSize
  write_u32(bytes, 80, 0x4 | additionalPixelFormatFlags);  // DDPF_FOURCC
  write_u32(bytes, 84, formatCode);
  for (std::size_t index = 0; index < payloadBytes; ++index) {
    bytes[headerBytes + index] = static_cast<std::byte>(index & 0xFF);
  }
  return bytes;
}

std::vector<std::byte> make_dx10_dds(std::uint32_t dxgiFormat, std::uint32_t width,
                                     std::uint32_t height, std::uint32_t mipCount,
                                     std::size_t payloadBytes) {
  constexpr std::size_t headerBytes = 148;
  auto bytes =
      make_legacy_dds(dds_four_cc('D', 'X', '1', '0'), width, height, mipCount, payloadBytes + 20);
  bytes.resize(headerBytes + payloadBytes);
  write_u32(bytes, 128, dxgiFormat);
  write_u32(bytes, 132, 3);  // D3D10_RESOURCE_DIMENSION_TEXTURE2D
  write_u32(bytes, 136, 0);  // miscFlag
  write_u32(bytes, 140, 1);  // arraySize
  write_u32(bytes, 144, 0);  // miscFlags2
  for (std::size_t index = 0; index < payloadBytes; ++index) {
    bytes[headerBytes + index] = static_cast<std::byte>((index + 17) & 0xFF);
  }
  return bytes;
}

void test_parse_dds_legacy_formats_and_mips() {
  using namespace iee::game;

  auto bytes = make_legacy_dds(dds_four_cc('D', 'X', 'T', '1'), 8, 8, 4, 56);
  DdsTexture texture;
  std::string error;
  expect_true(parse_dds_texture(bytes, texture, error),
              "Legacy BC1 DDS with a full mip chain should parse");
  if (texture.empty()) return;

  expect_true(error.empty(), "Successful DDS parsing should clear the error string");
  expect_true(texture.format == DdsBlockFormat::Bc1RgbUnorm,
              "Legacy DXT1 without alpha pixels should map to BC1 RGB");
  expect_eq(texture.width, std::uint32_t{8}, "DDS width should be preserved");
  expect_eq(texture.height, std::uint32_t{8}, "DDS height should be preserved");
  expect_eq(texture.mipLevels.size(), std::size_t{4}, "All declared DDS mips should be exposed");
  expect_eq(texture.payload.size(), std::size_t{56}, "Only the required mip payload should remain");
  const std::array<std::uint32_t, 4> dimensions{8, 4, 2, 1};
  const std::array<std::size_t, 4> offsets{0, 32, 40, 48};
  for (std::size_t index = 0; index < texture.mipLevels.size(); ++index) {
    expect_eq(texture.mipLevels[index].width, dimensions[index],
              "DDS mip width should halve to one");
    expect_eq(texture.mipLevels[index].height, dimensions[index],
              "DDS mip height should halve to one");
    expect_eq(texture.mipLevels[index].dataOffset, offsets[index],
              "DDS mip offsets should follow block-compressed sizes");
    expect_eq(texture.mipLevels[index].dataSize, index == 0 ? std::size_t{32} : std::size_t{8},
              "BC1 mip sizes should use 8-byte 4x4 blocks");
  }

  bytes = make_legacy_dds(dds_four_cc('D', 'X', 'T', '1'), 4, 4, 1, 8, 0x1);
  expect_true(parse_dds_texture(bytes, texture, error), "Legacy BC1 alpha DDS should parse");
  expect_true(texture.format == DdsBlockFormat::Bc1RgbaUnorm,
              "Legacy DXT1 with alpha pixels should map to BC1 RGBA");

  bytes = make_legacy_dds(dds_four_cc('D', 'X', 'T', '5'), 4, 4, 1, 16);
  expect_true(parse_dds_texture(bytes, texture, error), "Legacy BC3 DDS should parse");
  expect_true(texture.format == DdsBlockFormat::Bc3RgbaUnorm, "Legacy DXT5 should map to BC3 RGBA");

  bytes = make_legacy_dds(dds_four_cc('A', 'T', 'I', '2'), 4, 4, 1, 16);
  expect_true(parse_dds_texture(bytes, texture, error), "Legacy BC5 DDS should parse");
  expect_true(texture.format == DdsBlockFormat::Bc5RgUnorm, "Legacy ATI2 should map to BC5 RG");

  bytes = make_legacy_dds(dds_four_cc('B', 'C', '5', 'U'), 4, 4, 1, 16);
  expect_true(parse_dds_texture(bytes, texture, error), "Legacy BC5U DDS should parse");
  expect_true(texture.format == DdsBlockFormat::Bc5RgUnorm, "Legacy BC5U should map to BC5 RG");
}

void test_parse_dds_dx10_formats() {
  using namespace iee::game;

  struct FormatCase {
    std::uint32_t dxgiFormat;
    DdsBlockFormat expected;
    std::size_t blockBytes;
  };
  constexpr std::array<FormatCase, 7> cases{{
      {71, DdsBlockFormat::Bc1RgbaUnorm, 8},
      {72, DdsBlockFormat::Bc1RgbaSrgb, 8},
      {77, DdsBlockFormat::Bc3RgbaUnorm, 16},
      {78, DdsBlockFormat::Bc3RgbaSrgb, 16},
      {83, DdsBlockFormat::Bc5RgUnorm, 16},
      {98, DdsBlockFormat::Bc7RgbaUnorm, 16},
      {99, DdsBlockFormat::Bc7RgbaSrgb, 16},
  }};

  for (const auto& formatCase : cases) {
    auto bytes = make_dx10_dds(formatCase.dxgiFormat, 4, 4, 1, formatCase.blockBytes);
    DdsTexture texture;
    std::string error;
    expect_true(parse_dds_texture(bytes, texture, error),
                "Supported DX10 block-compressed DDS should parse");
    expect_true(texture.format == formatCase.expected,
                "DXGI compression format should map to the expected runtime format");
    expect_eq(texture.payload.size(), formatCase.blockBytes,
              "DX10 DDS should expose exactly one compressed block");
  }
}

void test_parse_dds_rejects_unsupported_or_malformed_input() {
  using namespace iee::game;

  DdsTexture texture;
  std::string error;
  auto bytes = make_legacy_dds(dds_four_cc('D', 'X', 'T', '1'), 8, 8, 1, 31);
  expect_true(!parse_dds_texture(bytes, texture, error),
              "Truncated BC1 payload should fail closed");
  expect_true(texture.empty() && !error.empty(),
              "Rejected DDS input should clear output and explain the failure");

  bytes = make_legacy_dds(dds_four_cc('D', 'X', 'T', '3'), 4, 4, 1, 16);
  expect_true(!parse_dds_texture(bytes, texture, error), "Unsupported BC2/DXT3 should be rejected");

  bytes = make_legacy_dds(dds_four_cc('D', 'X', 'T', '1'), 4, 4, 1, 8);
  write_u32(bytes, 112, 0x200);  // DDSCAPS2_CUBEMAP
  expect_true(!parse_dds_texture(bytes, texture, error), "Legacy cubemap DDS should be rejected");

  bytes = make_dx10_dds(98, 4, 4, 1, 16);
  write_u32(bytes, 140, 2);
  expect_true(!parse_dds_texture(bytes, texture, error), "DX10 texture arrays should be rejected");

  bytes = make_legacy_dds(dds_four_cc('D', 'X', 'T', '1'), 4, 4, 4, 32);
  expect_true(!parse_dds_texture(bytes, texture, error),
              "A DDS with more mips than its dimensions allow should be rejected");

  bytes = make_dx10_dds(95, 4, 4, 1, 16);  // BC6H_UF16
  expect_true(!parse_dds_texture(bytes, texture, error),
              "Unsupported DXGI compression formats should be rejected");
}

void test_load_dds_texture_file_wrapper() {
  const auto tempPath = std::filesystem::current_path() / "InfinityEngine-Enhancer-dds-test.dds";
  const auto bytes = make_dx10_dds(98, 4, 4, 1, 16);
  {
    std::ofstream file(tempPath, std::ios::binary | std::ios::trunc);
    file.write(reinterpret_cast<const char*>(bytes.data()),
               static_cast<std::streamsize>(bytes.size()));
    expect_true(static_cast<bool>(file), "Synthetic DDS fixture should be written completely");
  }

  iee::game::DdsTexture texture;
  std::string error;
  expect_true(iee::game::load_dds_texture(tempPath, texture, error),
              "DDS file wrapper should load a valid bounded file");
  expect_true(texture.format == iee::game::DdsBlockFormat::Bc7RgbaUnorm,
              "DDS file wrapper should preserve the parsed format");

  std::error_code removeError;
  std::filesystem::remove(tempPath, removeError);
  expect_true(!removeError, "Synthetic DDS fixture should be removed after the test");

  expect_true(!iee::game::load_dds_texture(tempPath, texture, error),
              "DDS file wrapper should reject a missing file");
  expect_true(texture.empty() && !error.empty(),
              "Missing DDS files should clear output and report an error");
}

void test_parse_loaded_wed() {
  using namespace iee::game;

  constexpr std::size_t headerOffset = 0x0;
  constexpr std::size_t layerOffset = sizeof(WED_WedHeader_st);
  constexpr std::size_t tilemapOffset = layerOffset + 2 * sizeof(WED_LayerHeader_st);
  constexpr std::size_t liquidTilemapOffset = tilemapOffset + 4 * sizeof(WED_TileData_st);
  constexpr std::size_t liquidLookupOffset = liquidTilemapOffset + 4 * sizeof(WED_TileData_st);

  std::vector<std::byte> bytes(liquidLookupOffset + 4 * sizeof(std::uint16_t));

  WED_WedHeader_st header{};
  header.nFileType = 0x20444557;
  header.nFileVersion = 0x332E3156;
  header.nLayers = 2;
  header.nOffsetToLayerHeaders = static_cast<std::uint32_t>(layerOffset);
  write_bytes(bytes, headerOffset, &header, sizeof(header));

  WED_LayerHeader_st baseLayer{};
  baseLayer.nTilesAcross = 2;
  baseLayer.nTilesDown = 2;
  baseLayer.rrTileSet = {'A', 'R', '0', '0', '0', '1', '0', '0'};
  baseLayer.nNumUniqueTiles = 4;
  baseLayer.nOffsetToTileData = static_cast<std::uint32_t>(tilemapOffset);
  write_bytes(bytes, layerOffset, &baseLayer, sizeof(baseLayer));

  WED_LayerHeader_st liquidLayer{};
  liquidLayer.nTilesAcross = 2;
  liquidLayer.nTilesDown = 2;
  liquidLayer.rrTileSet = {'W', 'T', 'L', 'A', 'K', 'E', '\0', '\0'};
  liquidLayer.nNumUniqueTiles = 4;
  liquidLayer.nOffsetToTileData = static_cast<std::uint32_t>(liquidTilemapOffset);
  liquidLayer.nOffsetToTileList = static_cast<std::uint32_t>(liquidLookupOffset);
  write_bytes(bytes, layerOffset + sizeof(WED_LayerHeader_st), &liquidLayer, sizeof(liquidLayer));

  std::array<WED_TileData_st, 4> tileData{};
  tileData[0].bFlags = 0x02;
  tileData[2].bFlags = 0x02;
  write_bytes(bytes, tilemapOffset, tileData.data(), sizeof(tileData));

  std::array<WED_TileData_st, 4> liquidTileData{};
  liquidTileData[0].nStartingTile = 3;
  liquidTileData[1].nStartingTile = 0;
  liquidTileData[2].nStartingTile = 2;
  liquidTileData[3].nStartingTile = 500;  // lookup entry out of bounds
  write_bytes(bytes, liquidTilemapOffset, liquidTileData.data(), sizeof(liquidTileData));

  const std::array<std::uint16_t, 4> liquidTileLookup{21, 22, 23, 24};
  write_bytes(bytes, liquidLookupOffset, liquidTileLookup.data(), sizeof(liquidTileLookup));

  CRes resource{};
  resource.pData = bytes.data();
  resource.nSize = static_cast<std::uint32_t>(bytes.size());
  resource.bLoaded = true;

  char areaResref[8] = {'A', 'R', '0', '0', '0', '1', '\0', '\0'};
  resource.resref = areaResref;

  WedAreaInfo wed{};
  expect_true(parse_loaded_wed(resource, wed), "Loaded WED blob should parse");
  expect_eq(wed.overlayCount, std::uint32_t{2}, "WED parser should expose overlay count");
  expect_eq(wed.baseWidth, std::uint16_t{2}, "WED parser should expose base width");
  expect_eq(wed.baseHeight, std::uint16_t{2}, "WED parser should expose base height");
  expect_true(wed.overlays.size() == 2, "WED parser should keep both overlays");
  expect_true(wed.overlays[1].liquidMode == TileLiquidMode::Water,
              "Liquid tileset classifier should mark water overlays");
  expect_true(liquid_tileset_fallback_tint(wed.overlays[1].tilesetResrefView()).has_value(),
              "Parsed WTLAKE WED metadata should provide its fallback before PVRZ is ready");
  expect_eq(wed.overlays[1].coverageCells, std::uint32_t{2},
            "Liquid overlay coverage should count flagged base cells");
  expect_eq(liquid_overlay_mask(wed), std::uint8_t{0x02},
            "Liquid overlay mask should expose overlay bit");

  expect_true(wed.overlays[0].tintTileCandidates.empty(),
              "Base overlay should not carry tint tile candidates");
  expect_eq(wed.overlays[1].tintTileCandidates.size(), std::size_t{3},
            "Liquid overlay should carry bounded unique tint candidates");
  expect_eq(wed.overlays[1].tintTileCandidates[0], std::uint16_t{24},
            "Cell 0 tile index should resolve through the tile-index lookup");
  expect_eq(wed.overlays[1].tintTileCandidates[1], std::uint16_t{21},
            "Cell 1 tile index should resolve through the tile-index lookup");
  expect_eq(wed.overlays[1].tintTileCandidates[2], std::uint16_t{23},
            "Cell 2 tile index should resolve through the tile-index lookup");

  auto aliased = bytes;
  auto aliasLayer = liquidLayer;
  aliasLayer.rrTileSet = {'Y', 'F', 'R', '3', 'Z', 'G', '\0', '\0'};
  write_bytes(aliased, layerOffset + sizeof(WED_LayerHeader_st), &aliasLayer, sizeof(aliasLayer));
  resource.pData = aliased.data();
  expect_true(parse_loaded_wed(resource, wed) &&
                  wed.overlays[1].liquidMode == TileLiquidMode::None &&
                  wed.overlays[1].tintTileCandidates.empty(),
              "An isolated alias has no liquid mode from its resref");
  const LiquidModeResolver resolver = [](const WedAreaInfo& info,
                                         std::size_t overlay) noexcept {
    return info.areaResrefView() == "AR0001" && overlay == 1 ? TileLiquidMode::Water
                                                              : TileLiquidMode::None;
  };
  expect_true(parse_loaded_wed(resource, wed, resolver) &&
                  wed.overlays[1].liquidMode == TileLiquidMode::Water &&
                  wed.overlays[1].tintTileCandidates.size() == 3 &&
                  liquid_overlay_mask(wed) == 0x02,
              "A resolved alias gets coverage, tint candidates and its mask bit");
  resource.pData = bytes.data();

  auto tooManyLayers = bytes;
  auto invalidHeader = header;
  invalidHeader.nLayers = 9;
  write_bytes(tooManyLayers, headerOffset, &invalidHeader, sizeof(invalidHeader));
  resource.pData = tooManyLayers.data();
  resource.nSize = static_cast<std::uint32_t>(tooManyLayers.size());
  expect_true(!parse_loaded_wed(resource, wed),
              "WED files with more than eight layers should fail closed");
  expect_true(wed.empty(), "A rejected WED should not leave partially parsed state");

  auto excessiveDimensions = bytes;
  auto invalidBaseLayer = baseLayer;
  invalidBaseLayer.nTilesAcross = 0xFFFF;
  invalidBaseLayer.nTilesDown = 0xFFFF;
  write_bytes(excessiveDimensions, layerOffset, &invalidBaseLayer, sizeof(invalidBaseLayer));
  resource.pData = excessiveDimensions.data();
  resource.nSize = static_cast<std::uint32_t>(excessiveDimensions.size());
  expect_true(!parse_loaded_wed(resource, wed),
              "Excessive WED dimensions should be rejected before allocation");

  resource.pData = bytes.data();
  resource.nSize = static_cast<std::uint32_t>(tilemapOffset + 3 * sizeof(WED_TileData_st));
  expect_true(!parse_loaded_wed(resource, wed),
              "A truncated base tilemap should fail instead of returning partial data");
}

void test_wed_tint_candidates_are_bounded() {
  using namespace iee::game;

  constexpr std::size_t cellCount = kMaxTintTileCandidatesPerOverlay + 1;
  constexpr std::size_t layerOffset = sizeof(WED_WedHeader_st);
  constexpr std::size_t baseTilemapOffset = layerOffset + 2 * sizeof(WED_LayerHeader_st);
  constexpr std::size_t overlayTilemapOffset =
      baseTilemapOffset + cellCount * sizeof(WED_TileData_st);
  constexpr std::size_t lookupOffset = overlayTilemapOffset + cellCount * sizeof(WED_TileData_st);
  std::vector<std::byte> bytes(lookupOffset + cellCount * sizeof(std::uint16_t));

  WED_WedHeader_st header{};
  header.nFileType = 0x20444557;
  header.nFileVersion = 0x332E3156;
  header.nLayers = 2;
  header.nOffsetToLayerHeaders = static_cast<std::uint32_t>(layerOffset);
  write_bytes(bytes, 0, &header, sizeof(header));

  WED_LayerHeader_st baseLayer{};
  baseLayer.nTilesAcross = static_cast<std::uint16_t>(cellCount);
  baseLayer.nTilesDown = 1;
  baseLayer.nOffsetToTileData = static_cast<std::uint32_t>(baseTilemapOffset);
  write_bytes(bytes, layerOffset, &baseLayer, sizeof(baseLayer));

  WED_LayerHeader_st overlayLayer{};
  overlayLayer.nTilesAcross = static_cast<std::uint16_t>(cellCount);
  overlayLayer.nTilesDown = 1;
  overlayLayer.rrTileSet = {'W', 'T', 'W', 'A', 'V', 'E', '0', '1'};
  overlayLayer.nOffsetToTileData = static_cast<std::uint32_t>(overlayTilemapOffset);
  overlayLayer.nOffsetToTileList = static_cast<std::uint32_t>(lookupOffset);
  write_bytes(bytes, layerOffset + sizeof(WED_LayerHeader_st), &overlayLayer, sizeof(overlayLayer));

  std::vector<WED_TileData_st> baseTiles(cellCount);
  std::vector<WED_TileData_st> overlayTiles(cellCount);
  std::vector<std::uint16_t> lookup(cellCount);
  for (std::size_t index = 0; index < cellCount; ++index) {
    baseTiles[index].bFlags = 0x02;
    overlayTiles[index].nStartingTile = static_cast<std::uint16_t>(index);
    lookup[index] = static_cast<std::uint16_t>(index);
  }
  write_bytes(bytes, baseTilemapOffset, baseTiles.data(), baseTiles.size() * sizeof(baseTiles[0]));
  write_bytes(bytes, overlayTilemapOffset, overlayTiles.data(),
              overlayTiles.size() * sizeof(overlayTiles[0]));
  write_bytes(bytes, lookupOffset, lookup.data(), lookup.size() * sizeof(lookup[0]));

  CRes resource{};
  resource.pData = bytes.data();
  resource.nSize = static_cast<std::uint32_t>(bytes.size());
  resource.bLoaded = true;
  WedAreaInfo wed{};
  expect_true(parse_loaded_wed(resource, wed), "Bounded-candidate WED fixture should parse");
  if (wed.overlays.size() > 1) {
    expect_eq(wed.overlays[1].tintTileCandidates.size(), kMaxTintTileCandidatesPerOverlay,
              "Liquid tint candidates must stop at the fixed memory bound");
  }
}

void test_decode_palette_tile_alpha() {
  using namespace iee::game;

  std::vector<std::uint8_t> tile(kPaletteTileBytes, 0);

  // BGRA palette entries. Entry 0 is transparent by index regardless of
  // color; entry 1 is the green key; entries 2 and 3 are opaque colors,
  // with entry 3 deliberately near-green.
  const auto setEntry = [&](std::size_t i, std::uint8_t b, std::uint8_t g, std::uint8_t r) {
    tile[i * 4 + 0] = b;
    tile[i * 4 + 1] = g;
    tile[i * 4 + 2] = r;
    tile[i * 4 + 3] = 255;
  };
  setEntry(0, 255, 0, 0);
  setEntry(1, 0, 255, 0);
  setEntry(2, 255, 255, 255);
  setEntry(3, 0, 255, 1);

  std::uint8_t* indices = tile.data() + 1024;
  std::fill(indices, indices + kTilePixels * kTilePixels, std::uint8_t{2});
  indices[0] = 0;
  indices[1] = 1;
  indices[2] = 3;

  const auto alpha = decode_palette_tile_alpha(tile.data(), tile.size());
  expect_true(alpha.has_value(), "Full-size palette tile should decode");
  expect_eq(alpha->opaque[0], std::uint8_t{0}, "Palette index 0 should be transparent");
  expect_eq(alpha->opaque[1], std::uint8_t{0}, "Green-key palette entries should be transparent");
  expect_eq(alpha->opaque[2], std::uint8_t{1}, "Near-green palette entries should stay opaque");
  expect_eq(alpha->opaque[3], std::uint8_t{1}, "Ordinary palette entries should be opaque");
  expect_eq(alpha->opaque[kTilePixels * kTilePixels - 1], std::uint8_t{1},
            "Last pixel should decode like any other");

  expect_true(!decode_palette_tile_alpha(tile.data(), kPaletteTileBytes - 1).has_value(),
              "Undersized buffers should not decode as palette tiles");
  expect_true(!decode_palette_tile_alpha(nullptr, kPaletteTileBytes).has_value(),
              "Null buffers should not decode");

  // Average opaque color in linear light: half pure red, half pure blue ->
  // (0.5, 0, 0.5).
  std::vector<std::uint8_t> colorTile(kPaletteTileBytes, 0);
  colorTile[2 * 4 + 2] = 255;  // entry 2: red (BGRA)
  colorTile[3 * 4 + 0] = 255;  // entry 3: blue
  std::uint8_t* colorIndices = colorTile.data() + 1024;
  for (int i = 0; i < kTilePixels * kTilePixels; ++i) {
    colorIndices[i] = (i < kTilePixels * kTilePixels / 2) ? 2 : 3;
  }
  const auto avg = palette_tile_average_color(colorTile.data(), colorTile.size());
  expect_true(avg.has_value(), "Opaque tile should yield an average color");
  if (avg) {
    expect_true(avg->linearRgb[0] == 0.5f && avg->linearRgb[1] == 0.0f && avg->linearRgb[2] == 0.5f,
                "Average color should be the exact opaque-pixel mean");
    expect_eq(avg->opaquePixelCount, std::size_t{kTilePixels * kTilePixels},
              "Average should report its opaque-pixel weight");
  }
  // Mid-grey is encoded sRGB. A linear-light average must decode it before
  // feeding shader math rather than returning 128/255 (~0.502).
  std::vector<std::uint8_t> greyTile(kPaletteTileBytes, 0);
  greyTile[4] = 128;
  greyTile[5] = 128;
  greyTile[6] = 128;
  std::fill(greyTile.begin() + 1024, greyTile.end(), std::uint8_t{1});
  const auto grey = palette_tile_average_color(greyTile.data(), greyTile.size());
  expect_true(grey.has_value(), "Opaque grey tile should yield an average color");
  if (grey) {
    expect_true(std::abs(grey->linearRgb[0] - 0.215861f) < 0.00001f &&
                    std::abs(grey->linearRgb[1] - 0.215861f) < 0.00001f &&
                    std::abs(grey->linearRgb[2] - 0.215861f) < 0.00001f,
                "Palette averages should be decoded into linear light");
  }

  // Fully transparent tile (all indices 0) -> no average color.
  std::vector<std::uint8_t> emptyTile(kPaletteTileBytes, 0);
  emptyTile[1] = 255;  // entry 0 green just to vary the palette
  expect_true(!palette_tile_average_color(emptyTile.data(), emptyTile.size()).has_value(),
              "Fully transparent tiles should yield no average color");

  // GPU-decompressed PVRZ pages are RGBA. Transparent atlas padding must not
  // dilute the authored tint; only the two visible pixels contribute here.
  const std::array<std::uint8_t, 16> rgba{{
      255, 0, 0, 255,
      0, 0, 255, 255,
      255, 255, 255, 0,
      0, 255, 0, 0,
  }};
  const auto rgbaAverage = rgba_image_average_color(rgba.data(), 2, 2);
  expect_true(rgbaAverage.has_value(), "Visible RGBA pixels should yield an average color");
  if (rgbaAverage) {
    expect_true(rgbaAverage->linearRgb[0] == 0.5f && rgbaAverage->linearRgb[1] == 0.0f &&
                    rgbaAverage->linearRgb[2] == 0.5f,
                "RGBA averages should ignore fully transparent atlas padding");
    expect_eq(rgbaAverage->opaquePixelCount, std::size_t{2},
              "RGBA average should report visible-pixel weight");
  }
  expect_true(!rgba_image_average_color(rgba.data(), 0, 2).has_value(),
              "Zero-width RGBA images should fail closed");
  expect_true(!rgba_image_average_color(nullptr, 2, 2).has_value(),
              "Null RGBA images should fail closed");
}

void test_tile_table_detection_ignores_garbage_steps() {
  using namespace iee::game;

  TileInfo tileInfo{};
  std::array<PVRZTileEntry, 3> table{{
      {17, 2384508, 1854076},
      {17, 799324, 1333884},
      {17, 3420796, 805484},
  }};
  tileInfo.table = table.data();
  tileInfo.tileCount = static_cast<std::uint32_t>(table.size());

  const auto detection = infer_scale_from_tile_table(tileInfo);
  expect_true(!detection.has_value(),
              "Tile-table detection should ignore garbage UV steps instead of treating them as "
              "deterministic scale");
}

void test_tis_tile_identity_matching() {
  using iee::game::matches_pvrz_page_identity;
  using iee::game::matches_tis_tile_identity;
  expect_true(matches_tis_tile_identity(5, "WTLAKE", 5, "WTLAKE"),
              "A settled liquid wrapper should retain its requested tile and tileset identity");
  expect_true(!matches_tis_tile_identity(4873, "AR0900", 5, "WTLAKE"),
              "The observed AR0900 transition wrapper must not tint WTLAKE brown");
  expect_true(!matches_tis_tile_identity(5, "AR0900", 5, "WTLAKE") &&
                  !matches_tis_tile_identity(5, "WTLAKE", 4, "WTLAKE") &&
                  !matches_tis_tile_identity(-1, "WTLAKE", 5, "WTLAKE"),
              "Either a tileset, tile-index, or validity mismatch must fail closed");
  expect_true(matches_pvrz_page_identity("WLAKE00", "WTLAKE", 0),
              "WTLAKE page zero should map to WLAKE00");
  expect_true(matches_pvrz_page_identity("A090021", "AR0900", 21) &&
                  matches_pvrz_page_identity("A0900117", "AR0900", 117),
              "PVRZ page matching should support two- and three-digit page numbers");
  expect_true(!matches_pvrz_page_identity("A090021", "WTLAKE", 0),
              "The observed recycled AR0900 page must not masquerade as WLAKE00");
  expect_true(!matches_pvrz_page_identity("A0900N100", "AR0900N", 100) &&
                  !matches_pvrz_page_identity("WLAKE00", "WTLAKE", -1),
              "Unrepresentable or negative PVRZ pages must fail closed");
}

void test_tile_table_detection_uses_coordinate_deltas() {
  using namespace iee::game;

  TileInfo upscaledInfo{};
  std::array<PVRZTileEntry, 4> upscaledTable{{
      {7, 128, 64},
      {7, 384, 64},
      {7, 128, 320},
      {8, 129, 65},  // A different page must not affect the grid step.
  }};
  upscaledInfo.table = upscaledTable.data();
  upscaledInfo.tileCount = static_cast<std::uint32_t>(upscaledTable.size());
  const auto upscaled = infer_scale_from_tile_table(upscaledInfo);
  expect_true(upscaled.has_value(), "Translated 4x atlas coordinates should resolve");
  if (upscaled) {
    expect_eq(upscaled->scaleFactor, 4, "A 256px coordinate grid should resolve to 4x");
  }

  TileInfo standardInfo{};
  std::array<PVRZTileEntry, 3> standardTable{{
      {2, 192, 128},
      {2, 256, 128},
      {2, 192, 192},
  }};
  standardInfo.table = standardTable.data();
  standardInfo.tileCount = static_cast<std::uint32_t>(standardTable.size());
  const auto standard = infer_scale_from_tile_table(standardInfo);
  expect_true(standard.has_value(), "Translated standard atlas coordinates should resolve");
  if (standard) {
    expect_eq(standard->scaleFactor, 1, "A 64px coordinate grid should resolve to standard");
  }
}

void test_manifest_infgame_offsets() {
  const auto& m = iee::game::current_manifest();
  expect_eq(m.offsets.infGameVisibleArea, std::uintptr_t{0x6590}, "visible area offset");
  expect_eq(m.offsets.infGameAreas, std::uintptr_t{0x6598}, "areas array offset");
  expect_eq(m.offsets.infGameAreaMaster, std::uintptr_t{0x65F8}, "master area offset");
  expect_true(m.validate(), "manifest still validates");
}

iee::game::TileInfo make_tile_info(std::uint32_t tileDimension, int texId, int u, int v,
                                   bool includeHeader = true, bool* outLinearFlag = nullptr) {
  const auto& manifest = iee::game::current_manifest();

  static std::vector<std::byte> vidTileStorage;
  static std::vector<std::byte> tilesetStorage;
  static iee::game::TisFileHeader header;
  static std::array<iee::game::PVRZTileEntry, 2> table;
  static iee::game::CResTile resource;

  vidTileStorage.assign(manifest.offsets.vidTileResource + sizeof(iee::game::CResTile*),
                        std::byte{0});
  tilesetStorage.assign(manifest.offsets.tisLinearTilesFlag + sizeof(std::int32_t), std::byte{0});

  auto* tileset = reinterpret_cast<iee::game::CResTileSet*>(tilesetStorage.data());
  header = {};
  header.tileDimension = tileDimension;

  table[0] = iee::game::PVRZTileEntry{texId, 0, 0};
  table[1] = iee::game::PVRZTileEntry{texId, u, v};
  resource = {};
  resource.tis = tileset;
  resource.tileIndex = 0;

  tileset->baseclass_0.pData = table.data();
  tileset->baseclass_0.nSize = static_cast<std::uint32_t>(sizeof(iee::game::PVRZTileEntry));
  tileset->baseclass_0.nCount = static_cast<std::uint32_t>(table.size());
  tileset->h = includeHeader ? &header : nullptr;

  if (outLinearFlag) {
    const auto linearValue = *outLinearFlag ? 1 : 0;
    std::memcpy(tilesetStorage.data() + manifest.offsets.tisLinearTilesFlag, &linearValue,
                sizeof(linearValue));
  }

  auto* resourcePtr = &resource;
  std::memcpy(vidTileStorage.data() + manifest.offsets.vidTileResource, &resourcePtr,
              sizeof(resourcePtr));

  iee::game::TileInfo info{};
  const auto demand_passthrough = +[](void* p) -> void* { return p; };
  expect_true(iee::game::get_tile_info(vidTileStorage.data(), manifest, info, demand_passthrough),
              "get_tile_info should decode the synthetic CVidTile payload");
  return info;
}

void test_tis_header_dimension_decoding() {
  const auto& manifest = iee::game::current_manifest();
  auto tileInfo = make_tile_info(iee::game::TisTileDimensions::Upscaled4x, 15000,
                                 static_cast<int>(iee::game::TisTileDimensions::Upscaled4x), 0);

  const auto tileDimension = iee::game::get_tis_header_tile_dimension(tileInfo, manifest);
  expect_true(tileDimension.has_value(), "TIS header tile dimension should be readable");
  if (tileDimension) {
    expect_eq(*tileDimension, std::uint32_t{0x100},
              "4x tile dimension should decode from the header");
  }

  const auto detection = iee::game::detect_scale_from_tis_header(tileInfo, manifest);
  expect_true(detection.has_value(), "Known tile dimensions should resolve from the header");
  if (detection) {
    expect_eq(detection->scaleFactor, 4, "Header-based detection should map 0x100 to 4x scale");
    expect_true(detection->source == iee::game::ScaleDetectionSource::TisHeader,
                "Header-based detection should report the correct source");
  }
}

void test_supported_tile_dimensions_are_inferred_dynamically() {
  using namespace iee::game;

  for (const auto& [dimension, expectedScale] : std::array<std::pair<std::uint32_t, int>, 4>{{
           {TisTileDimensions::Standard, 1},
           {TisTileDimensions::Upscaled2x, 2},
           {TisTileDimensions::Upscaled4x, 4},
           {TisTileDimensions::Upscaled8x, 8},
       }}) {
    const auto scale = scale_factor_from_tile_dimension(dimension);
    expect_true(scale.has_value(), "supported power-of-two tile dimension should resolve");
    if (scale) expect_eq(*scale, expectedScale, "tile dimension should map to its scale factor");

    auto headerInfo = make_tile_info(dimension, 100, static_cast<int>(dimension), 0);
    const auto headerDetection = detect_scale_from_tis_header(headerInfo, current_manifest());
    expect_true(headerDetection.has_value(), "every supported header dimension should resolve");
    if (headerDetection) {
      expect_eq(headerDetection->scaleFactor, expectedScale,
                "header dimension should drive the same dynamic scale mapping");
    }
  }

  for (const auto dimension :
       {std::uint32_t{0}, std::uint32_t{96}, std::uint32_t{192}, std::uint32_t{1024}}) {
    expect_true(!scale_factor_from_tile_dimension(dimension).has_value(),
                "unsupported tile dimensions must fail closed");
  }

  TileInfo tableInfo{};
  std::array<PVRZTileEntry, 3> table{{
      {2, 64, 64},
      {2, 576, 64},
      {2, 64, 576},
  }};
  tableInfo.table = table.data();
  tableInfo.tileCount = static_cast<std::uint32_t>(table.size());
  const auto tableDetection = infer_scale_from_tile_table(tableInfo);
  expect_true(tableDetection.has_value(), "512px table grid should resolve dynamically");
  if (tableDetection) expect_eq(tableDetection->scaleFactor, 8, "512px grid should map to 8x");
}

void test_tis_table_entry_bounds() {
  using namespace iee::game;

  std::array<PVRZTileEntry, 1> table{{{3, 64, 128}}};
  TileInfo info{};
  info.table = table.data();
  info.tileCount = static_cast<std::uint32_t>(table.size());

  PVRZTileEntry entry{};
  expect_true(read_tis_tile_entry(info, 0, entry), "In-range TIS entries should be readable");
  expect_eq(entry.page, 3, "The requested TIS entry should be returned");
  expect_true(!read_tis_tile_entry(info, 1, entry),
              "TIS entry reads must reject indices at the count boundary");

  info.table = reinterpret_cast<const PVRZTileEntry*>((std::numeric_limits<std::uintptr_t>::max)() -
                                                      sizeof(PVRZTileEntry) + 1);
  info.tileCount = 2;
  expect_true(!read_tis_tile_entry(info, 1, entry),
              "TIS entry address arithmetic must reject integer overflow");

  auto overflowManifest = current_manifest();
  constexpr auto nearAddress = (std::numeric_limits<std::uintptr_t>::max)() - 3;
  overflowManifest.offsets.vidTileResource = 8;
  expect_true(!get_tile_info(reinterpret_cast<void*>(nearAddress), overflowManifest, info, nullptr),
              "CVidTile field address arithmetic must reject integer overflow");

  info.header = reinterpret_cast<const TisFileHeader*>(nearAddress);
  overflowManifest.offsets.tisHeaderTileDimension = 8;
  expect_true(!get_tis_header_tile_dimension(info, overflowManifest).has_value(),
              "TIS header field address arithmetic must reject integer overflow");

  overflowManifest.offsets.tisLinearTilesFlag = 8;
  expect_true(!get_tis_linear_tiles_flag(reinterpret_cast<const CResTileSet*>(nearAddress),
                                         overflowManifest),
              "TIS linear-flag address arithmetic must reject integer overflow");
}

void test_tileset_runtime_cache_is_bounded_and_resettable() {
  iee::features::TileRenderState state{};
  for (std::size_t i = 0; i < iee::features::TileRenderState::kMaxTilesetsPerArea; ++i) {
    const auto* tileset = reinterpret_cast<const iee::game::CResTileSet*>(i + 1);
    expect_true(state.find_or_add(tileset) != nullptr,
                "The bounded cache should accept its documented tileset capacity");
  }
  const auto* overflow = reinterpret_cast<const iee::game::CResTileSet*>(
      iee::features::TileRenderState::kMaxTilesetsPerArea + 1);
  expect_true(state.find_or_add(overflow) == nullptr,
              "The tileset cache must fail closed instead of growing without a bound");

  state.reset();
  expect_eq(state.tilesetCount, std::size_t{0}, "Area reset should release all cached tilesets");
  expect_true(state.find_or_add(overflow) != nullptr,
              "A reset cache should accept tilesets from the next area");
}

void test_map_texture_telemetry_is_bounded_and_resettable() {
  iee::features::TileRenderState state{};
  const auto* firstTileset = reinterpret_cast<const iee::game::CResTileSet*>(1);
  const auto* secondTileset = reinterpret_cast<const iee::game::CResTileSet*>(2);
  auto* first = state.find_or_add(firstTileset);
  auto* second = state.find_or_add(secondTileset);
  expect_true(first != nullptr && second != nullptr,
              "Telemetry fixtures should fit in the bounded tileset cache");
  if (first && second) {
    state.observe_performance_sample(*first, 7, 101);
    state.observe_performance_sample(*first, 7, 101);
    state.observe_performance_sample(*second, 7, 102);
    state.observe_performance_sample(*first, 128, -1);
    state.observe_performance_sample(*first, -1, -1);
  }
  expect_eq(state.performance.decodedTileDraws, std::uint64_t{5},
            "Every decoded tile sample should be counted");
  expect_eq(state.performance.distinctTablePagesObserved, std::uint64_t{2},
            "Table pages should deduplicate within, but not across, tilesets");
  expect_eq(state.performance.negativeTablePageSamples, std::uint64_t{1},
            "Negative table-page samples should remain explicit");
  expect_eq(state.performance.tablePageAboveCapacitySamples, std::uint64_t{1},
            "High table pages should remain visible without unbounded storage");
  expect_eq(state.performance.sourceTextureIdsObserved, std::uint64_t{2},
            "Positive source texture names should be deduplicated");

  state.reset();
  auto* resetTileset = state.find_or_add(firstTileset);
  expect_true(resetTileset != nullptr, "Area reset should accept telemetry samples again");
  if (resetTileset) {
    for (std::size_t index = 0;
         index < iee::features::TileRenderState::kMaxObservedTextureIds; ++index) {
      state.observe_performance_sample(*resetTileset, 0, static_cast<int>(index + 1));
    }
    state.observe_performance_sample(*resetTileset, 0, 1000);
  }
  expect_eq(state.performance.sourceTextureIdsObserved,
            static_cast<std::uint64_t>(
                iee::features::TileRenderState::kMaxObservedTextureIds),
            "Observed texture names should stop at the fixed capacity");
  expect_eq(state.performance.sourceTextureCapacityMisses, std::uint64_t{1},
            "A full texture-name set should report overflow and fail closed");

  iee::core::reset_gl_texture_telemetry();
  iee::core::record_gl_texture_generation(2, 125);
  iee::core::record_gl_uncompressed_upload(4096);
  iee::core::record_gl_uncompressed_upload(0);
  iee::core::record_gl_compressed_upload(0, 0x83F3, 2048, 2048,
                                         4 * 1024 * 1024, 750);
  iee::core::record_gl_compressed_upload(1, 0x83F3, 1024, 1024,
                                         1024 * 1024, 250);
  iee::core::record_gl_texture_delete(3);
  const auto glStats = iee::core::gl_texture_telemetry_snapshot();
  expect_eq(glStats.textureGenerationCalls, std::uint64_t{1},
            "Texture-name generation calls should be counted");
  expect_eq(glStats.generatedTextureNames, std::uint64_t{2},
            "Generated GL texture names should use the exact count argument");
  expect_eq(glStats.textureGenerationNanoseconds, std::uint64_t{125},
            "Texture-name generation duration should accumulate");
  expect_eq(glStats.uncompressedUploadCalls, std::uint64_t{2},
            "Uncompressed GL calls should be counted");
  expect_eq(glStats.uncompressedKnownBytes, std::uint64_t{4096},
            "Known uncompressed pixel bytes should accumulate");
  expect_eq(glStats.uncompressedUnknownByteCalls, std::uint64_t{1},
            "Unknown uncompressed byte sizes should remain explicit");
  expect_eq(glStats.compressedUploadCalls, std::uint64_t{2},
            "Compressed GL calls should include base and mip levels");
  expect_eq(glStats.compressedUploadBytes, std::uint64_t{5 * 1024 * 1024},
            "Compressed byte counts should use the exact imageSize argument");
  expect_eq(glStats.compressedUploadNanoseconds, std::uint64_t{1000},
            "Compressed upload duration should accumulate across mip levels");
  expect_eq(glStats.maximumCompressedUploadNanoseconds, std::uint64_t{750},
            "The slowest compressed upload call should remain visible");
  expect_eq(glStats.largeS3tcBaseLevelCalls, std::uint64_t{1},
            "Only large base-level S3TC calls should enter the correlation bucket");
  expect_eq(glStats.deletedTextureNames, std::uint64_t{3},
            "Deleted GL texture names should be accumulated");

  iee::core::reset_gl_texture_telemetry();
  expect_eq(iee::core::gl_texture_telemetry_snapshot().compressedUploadCalls,
            std::uint64_t{0}, "An area reset should clear GL telemetry");

  constexpr std::int64_t frequency = 10'000'000;
  expect_true(iee::core::is_meaningful_load_area_call(true, true, 0, frequency),
              "A changed area should always create a telemetry generation");
  expect_true(!iee::core::is_meaningful_load_area_call(false, true, 0, frequency),
              "A measured same-area zero-cost LoadArea call should be ignored");
  expect_true(iee::core::is_meaningful_load_area_call(false, true, frequency / 1000,
                                                       frequency),
              "A measured same-area call lasting at least one millisecond should be retained");
  expect_true(iee::core::is_meaningful_load_area_call(false, false, -1, 0),
              "Missing timing should fail open instead of hiding a real load");
}

void test_preload_residual_accounting() {
  using namespace iee::core;
  PvrPreloadTrace trace;
  expect_true(!preload_residual(trace).valid, "Unmeasured preload must not report zero-cost success");
  trace.measured = true;
  trace.demandNs = 100;
  trace.resourceNs = 50;
  trace.fileOpenNs = 40;
  trace.crcNs = 5;
  trace.copyNs = 10;
  trace.gl.textureGenerationNanoseconds = 2;
  trace.gl.compressedUploadNanoseconds = 3;
  auto remainder = preload_residual(trace);
  expect_true(remainder.valid && remainder.nanoseconds == 30,
              "File-open belongs inside resource time, not a second subtraction");
  trace.fileOpenNs = 51;
  expect_true(!preload_residual(trace).valid, "Impossible nested open time must be flagged");
  trace.fileOpenNs = 40;
  trace.copyNs = 100;
  expect_true(!preload_residual(trace).valid, "Overlapping phases cannot underflow to huge duration");
  trace.copyNs = std::numeric_limits<std::uint64_t>::max();
  expect_true(!preload_residual(trace).valid, "Overflow-sized measurements fail closed");
  trace.copyNs = 10;
  trace.phaseTimersValid = false;
  expect_true(!preload_residual(trace).valid, "Failed native timer invalidates the phase breakdown");
}

void test_pvr_demand_loading_phases() {
  using namespace iee::core;
  reset_pvr_demand_telemetry();
  const PvrPreloadTrace trace{
      .consumed = true, .measured = true, .demandNs = 100, .resourceNs = 30, .fileOpenNs = 10,
      .crcNs = 5, .copyNs = 10,
      .gl = {.compressedUploadNanoseconds = 10},
      .fileReadNs = 12, .fileReadCalls = 1, .fileReadBytes = 500,
      .nativeInflateNs = 5, .fastInflateNs = 30, .priorityCopy = true,
  };
  auto invalid = trace;
  invalid.fileReadNs = 21;
  for (const auto* phase : {&trace, static_cast<const PvrPreloadTrace*>(&invalid), &trace}) {
    record_pvr_demand(1, "A100029", true, true, true, 2048, 2048, 100, 1, 500,
                       phase->gl, phase);
  }
  for (std::uint64_t frame = 2; frame <= kMapViewBurstCaptureFrameCount; ++frame) {
    record_pvr_demand(frame, "A100029", true, true, true, 2048, 2048, 100, 1, 500,
                       trace.gl, &trace);
  }
  const auto phases = pvr_demand_frame_phases_snapshot(1);
  expect_true(phases.measured == 2 && phases.invalid == 1 && phases.demandNs == 200,
              "Loading phases retain the entire 24-frame burst and reject invalid demands");
  expect_true(phases.fileOpenNs == 20 && phases.fileReadNs == 24 &&
                  phases.fileReadBytes == 1000 && phases.resourceOtherNs == 16 &&
                  phases.fastInflateNs == 60 && phases.nativeInflateNs == 10 &&
                  phases.crcNs == 10 && phases.copyNs == 20 && phases.glNs == 20 &&
                  phases.otherNs == 20 && phases.preparedCopies == 2 && phases.priorityCopies == 2,
              "Loading phases add to Demand without counting file work twice");
  const auto pages = pvr_demand_frame_pages_snapshot(1);
  expect_true(pages.count == 3 && pages.dropped == 0 && pages.pages[0].path == 'H' &&
                  std::string_view(pages.pages[0].resref.data()) == "A100029" &&
                  pages.pages[0].copyNs == 10 && pages.pages[1].path == 'X',
              "Full-window page detail keeps the resource and its actual loading path");
  for (std::size_t i = 0; i <= kPvrDemandPagesPerFrame; ++i) {
    record_pvr_demand(kMapViewBurstCaptureFrameCount + 1, "A100029", true, true, true,
                       2048, 2048, 100, 1, 500, trace.gl, &trace);
  }
  const auto full = pvr_demand_frame_pages_snapshot(kMapViewBurstCaptureFrameCount + 1);
  expect_true(full.count == kPvrDemandPagesPerFrame && full.dropped == 1,
              "A frame exceeding the diagnostic capacity reports dropped pages");
  reset_pvr_demand_telemetry();
  expect_true(pvr_demand_frame_phases_snapshot(1).frame == 0 &&
                  pvr_demand_frame_pages_snapshot(1).count == 0,
              "Loading phases cannot survive an area counter reset");
}

void test_pvr_demand_telemetry_splits_nested_gl_phases() {
  iee::core::reset_pvr_demand_telemetry();
  iee::core::begin_pvr_demand_scope();
  iee::core::record_pvr_scope_texture_generation(1, 100);
  iee::core::record_pvr_scope_compressed_upload(300);
  const auto nested = iee::core::end_pvr_demand_scope();
  expect_eq(nested.textureGenerationCalls, std::uint64_t{1},
            "A PVR scope should retain nested texture generation");
  expect_eq(nested.compressedUploadCalls, std::uint64_t{1},
            "A PVR scope should retain nested compressed uploads");

  iee::core::record_pvr_demand(77, "AR090001", true, true, true,
                               4096, 4096, 1000, 2, 4 * 1024 * 1024,
                               nested);
  iee::core::record_pvr_demand(78, "AR090001", false, false, false,
                               4096, 4096, 50, 0, 0, {});
  const auto stats = iee::core::pvr_demand_telemetry_snapshot();
  expect_eq(stats.calls, std::uint64_t{2},
            "Warm and materializing PVR demand calls should both be counted");
  expect_eq(stats.materializations, std::uint64_t{1},
            "Only a demand with creation/upload evidence should materialize");
  expect_eq(stats.ioMeasuredMaterializations, std::uint64_t{1},
            "I/O availability should remain explicit per materialization");
  expect_eq(stats.textureCreations, std::uint64_t{1},
            "A changed engine texture name should count as a creation");
  expect_eq(stats.readOperations, std::uint64_t{2},
            "Process read operations should accumulate exactly");
  expect_eq(stats.readBytes, std::uint64_t{4 * 1024 * 1024},
            "Process read bytes should accumulate exactly");
  expect_eq(stats.demandNanoseconds, std::uint64_t{1000},
            "Only materializing PVR demand duration should accumulate");
  expect_eq(stats.textureGenerationNanoseconds, std::uint64_t{100},
            "Nested GL generation time should remain separate");
  expect_eq(stats.compressedUploadNanoseconds, std::uint64_t{300},
            "Nested GL upload time should remain separate");
  expect_eq(stats.residualNanoseconds, std::uint64_t{600},
            "Demand residual should subtract measured nested GL phases");

  const auto detail = iee::core::pvr_demand_frame_detail_snapshot(77);
  expect_true(detail.valid(),
              "The slowest materialization detail should be retained by frame");
  expect_true(std::string_view(detail.resref.data()) == "AR090001",
              "The retained frame detail should preserve the PVR resref");
  expect_eq(detail.width, std::int32_t{4096},
            "The retained frame detail should preserve texture dimensions");
  expect_eq(detail.residualNanoseconds, std::uint64_t{600},
            "The retained frame detail should expose its residual phase");

  iee::core::reset_pvr_demand_telemetry();
  expect_eq(iee::core::pvr_demand_telemetry_snapshot().calls,
            std::uint64_t{0}, "An area reset should clear PVR demand totals");
  expect_true(!iee::core::pvr_demand_frame_detail_snapshot(77).valid(),
              "An area reset should clear buffered per-frame PVR detail");
}

void test_map_view_burst_telemetry_is_buffered_and_resettable() {
  using iee::core::MapViewBurstTelemetry;
  using iee::core::MapViewCumulativeCounters;

  MapViewBurstTelemetry telemetry;
  MapViewCumulativeCounters counters{
      .tileDraws = 10,
      .tablePagesObserved = 1,
      .sourceTextureIdsObserved = 1,
      .compressedUploadCalls = 1,
      .compressedUploadBytes = 100,
      .compressedUploadNanoseconds = 1000,
      .largeS3tcBaseLevelCalls = 1,
      .largeS3tcBaseLevelBytes = 100,
      .pvrDemandCalls = 1,
      .pvrMaterializations = 1,
      .pvrDemandNanoseconds = 1000,
      .pvrResidualNanoseconds = 600,
  };
  telemetry.observe_view(1, 1000.0f, 600.0f);
  expect_true(!telemetry.finish_frame(1, counters, 16.0).has_value(),
              "The first observed view should establish a baseline only");

  counters = {
      .tileDraws = 20,
      .tablePagesObserved = 2,
      .sourceTextureIdsObserved = 2,
      .compressedUploadCalls = 2,
      .compressedUploadBytes = 200,
      .compressedUploadNanoseconds = 2000,
      .largeS3tcBaseLevelCalls = 1,
      .largeS3tcBaseLevelBytes = 100,
      .pvrDemandCalls = 2,
      .pvrMaterializations = 2,
      .pvrDemandNanoseconds = 2000,
      .pvrResidualNanoseconds = 1200,
  };
  telemetry.observe_view(2, 1100.0f, 650.0f);
  expect_true(!telemetry.finish_frame(2, counters, 17.0).has_value(),
              "A sub-threshold view change should not start a capture");

  counters = {
      .tileDraws = 45,
      .tablePagesObserved = 5,
      .sourceTextureIdsObserved = 4,
      .compressedUploadCalls = 6,
      .compressedUploadBytes = 600,
      .compressedUploadNanoseconds = 7000,
      .largeS3tcBaseLevelCalls = 4,
      .largeS3tcBaseLevelBytes = 400,
      .deleteCalls = 1,
      .deletedTextureNames = 2,
      .pvrDemandCalls = 7,
      .pvrMaterializations = 6,
      .pvrIoMeasuredMaterializations = 4,
      .pvrTextureCreations = 4,
      .pvrReadOperations = 8,
      .pvrReadBytes = 400,
      .pvrDemandNanoseconds = 9000,
      .pvrTextureGenerationCalls = 4,
      .pvrTextureGenerationNanoseconds = 1000,
      .pvrCompressedUploadCalls = 4,
      .pvrCompressedUploadNanoseconds = 3000,
      .pvrResidualNanoseconds = 5000,
  };
  telemetry.observe_view(3, 1500.0f, 900.0f);
  telemetry.record_render_texture_cpu(3, 0.25);
  telemetry.record_render_texture_cpu(3, 0.75);
  expect_true(!telemetry.finish_frame(3, counters, 42.5).has_value(),
              "The trigger frame should be buffered instead of logged immediately");
  expect_true(telemetry.capture_active(),
              "the expansion trigger should be observable before the buffered capture ends");

  std::optional<iee::core::MapViewBurstCapture> capture;
  const auto captureFrames = iee::core::kMapViewBurstCaptureFrameCount;
  const auto lastFrame = 3 + captureFrames - 1;
  for (std::uint64_t frame = 4; frame <= lastFrame; ++frame) {
    ++counters.tileDraws;
    telemetry.observe_view(frame, 1500.0f, 900.0f);
    capture = telemetry.finish_frame(frame, counters, 16.0);
    if (frame < lastFrame) {
      expect_true(!capture.has_value(),
                  "A partial wide-view capture should remain buffered");
    }
  }

  expect_true(capture.has_value(),
              "The presentation-boundary window should complete one capture");
  expect_true(!telemetry.capture_active(),
              "the expansion signal should clear when its buffered capture completes");
  if (capture) {
    expect_eq(capture->eventId, std::uint64_t{1},
              "The first completed capture should use event id one");
    expect_eq(capture->previousViewWorldWidth, 1100.0f,
              "The capture should retain the pre-expansion world-view width");
    expect_eq(capture->previousViewWorldHeight, 650.0f,
              "The capture should retain the pre-expansion world-view height");
    expect_eq(capture->triggerViewWorldWidth, 1500.0f,
              "The capture should retain the trigger world-view width");
    expect_eq(capture->triggerViewWorldHeight, 900.0f,
              "The capture should retain the trigger world-view height");
    expect_eq(capture->frameCount, iee::core::kMapViewBurstCaptureFrameCount,
              "A completed capture should have the fixed documented size");

    const auto& trigger = capture->frames.front();
    expect_eq(trigger.frame, std::uint64_t{3},
              "The first sample should be the expansion trigger frame");
    expect_true(trigger.viewObserved,
                "The trigger sample should identify a fresh world-view observation");
    expect_eq(trigger.presentationIntervalMilliseconds, 42.5,
              "The trigger sample should retain its presentation interval");
    expect_eq(trigger.renderTextureCpuMilliseconds, 1.0,
              "RenderTexture CPU time should accumulate within the trigger frame");
    expect_eq(trigger.delta.tileDraws, std::uint64_t{25},
              "Tile-draw deltas should be computed at the frame boundary");
    expect_eq(trigger.delta.tablePagesObserved, std::uint64_t{3},
              "New table-page observations should be attributed to the trigger frame");
    expect_eq(trigger.delta.sourceTextureIdsObserved, std::uint64_t{2},
              "New source texture names should be attributed to the trigger frame");
    expect_eq(trigger.delta.compressedUploadCalls, std::uint64_t{4},
              "Compressed upload calls should be attributed to the trigger frame");
    expect_eq(trigger.delta.compressedUploadBytes, std::uint64_t{400},
              "Compressed upload bytes should be attributed to the trigger frame");
    expect_eq(trigger.delta.compressedUploadNanoseconds, std::uint64_t{5000},
              "GL upload duration should be attributed to the trigger frame");
    expect_eq(trigger.delta.largeS3tcBaseLevelCalls, std::uint64_t{3},
              "Large S3TC calls should be attributed to the trigger frame");
    expect_eq(trigger.delta.deletedTextureNames, std::uint64_t{2},
              "Texture deletions should be attributed to the trigger frame");
    expect_eq(trigger.delta.pvrMaterializations, std::uint64_t{4},
              "PVR materializations should be attributed to the trigger frame");
    expect_eq(trigger.delta.pvrReadBytes, std::uint64_t{400},
              "PVR process-read bytes should be attributed to the trigger frame");
    expect_eq(trigger.delta.pvrDemandNanoseconds, std::uint64_t{7000},
              "PVR total demand time should be attributed to the trigger frame");
    expect_eq(trigger.delta.pvrTextureGenerationNanoseconds, std::uint64_t{1000},
              "PVR texture generation should remain a separate phase");
    expect_eq(trigger.delta.pvrCompressedUploadNanoseconds, std::uint64_t{3000},
              "PVR compressed upload should remain a separate phase");
    expect_eq(trigger.delta.pvrResidualNanoseconds, std::uint64_t{3800},
              "PVR resource/read/decode residual should be attributed by frame");
    expect_eq(capture->frames.back().frame, static_cast<std::uint64_t>(lastFrame),
              "The final sample should close the full expansion window");
  }

  for (std::uint64_t frame = lastFrame + 1; frame <= lastFrame + 8; ++frame) {
    telemetry.observe_view(frame, 1500.0f, 900.0f);
    expect_true(!telemetry.finish_frame(frame, counters, 16.0).has_value(),
                "An expanded map view should not retrigger from its discarded baseline");
  }

  MapViewBurstTelemetry continuousTelemetry;
  MapViewCumulativeCounters continuousCounters{};
  continuousTelemetry.observe_view(100, 1000.0f, 600.0f);
  expect_true(
      !continuousTelemetry.finish_frame(100, continuousCounters, 16.0)
           .has_value(),
      "A continuous-expansion fixture should establish its initial baseline");

  std::size_t continuousCaptureCount = 0;
  std::optional<iee::core::MapViewBurstCapture> continuousCapture;
  for (std::uint64_t frame = 101; frame <= 132; ++frame) {
    const auto step = static_cast<float>(frame - 100);
    continuousTelemetry.observe_view(frame, 1000.0f + step * 100.0f,
                                     600.0f + step * 60.0f);
    auto completed =
        continuousTelemetry.finish_frame(frame, continuousCounters, 16.0);
    if (completed) {
      ++continuousCaptureCount;
      continuousCapture = completed;
    }
  }
  expect_eq(continuousCaptureCount, std::size_t{1},
            "One continuous dezoom must produce exactly one capture even when it outlasts the output window");
  if (continuousCapture) {
    expect_eq(continuousCapture->eventId, std::uint64_t{1},
              "The continuous dezoom should retain one diagnostic event id");
  }

  continuousTelemetry.observe_view(133, 1000.0f, 600.0f);
  expect_true(
      !continuousTelemetry.finish_frame(133, continuousCounters, 16.0)
           .has_value(),
      "Contracting to the pre-dezoom view should rearm without capturing");
  continuousTelemetry.observe_view(134, 1500.0f, 900.0f);
  expect_true(
      !continuousTelemetry.finish_frame(134, continuousCounters, 16.0)
           .has_value(),
      "A second opening should trigger a newly buffered capture");
  for (std::uint64_t frame = 135; frame < 134 + captureFrames; ++frame) {
    continuousTelemetry.observe_view(frame, 1500.0f, 900.0f);
    continuousCapture =
        continuousTelemetry.finish_frame(frame, continuousCounters, 16.0);
  }
  expect_true(continuousCapture.has_value(),
              "Closing and reopening the map should produce a second capture");
  if (continuousCapture) {
    expect_eq(continuousCapture->eventId, std::uint64_t{2},
              "The rearmed opening should advance the diagnostic event id once");
  }

  telemetry.reset();
  counters.tileDraws = 1000;
  telemetry.observe_view(20, 800.0f, 500.0f);
  expect_true(!telemetry.finish_frame(20, counters, 16.0).has_value(),
              "Reset telemetry should establish a fresh counter baseline");

  telemetry.observe_view(21, 860.0f, 540.0f);
  expect_true(!telemetry.finish_frame(21, counters, 16.0).has_value(),
              "The first gradual expansion step should remain below the threshold");
  telemetry.observe_view(22, 920.0f, 575.0f);
  expect_true(!telemetry.finish_frame(22, counters, 16.0).has_value(),
              "The second gradual expansion step should remain below the threshold");

  counters.tileDraws = 3;
  telemetry.observe_view(23, 1000.0f, 625.0f);
  expect_true(!telemetry.finish_frame(23, counters, 16.0).has_value(),
              "A cumulative trigger should still wait for its full capture");
  for (std::uint64_t frame = 24; frame < 23 + captureFrames; ++frame) {
    telemetry.observe_view(frame, 1000.0f, 625.0f);
    capture = telemetry.finish_frame(frame, counters, 16.0);
  }
  expect_true(capture.has_value(),
              "A multi-frame cumulative expansion should produce a fresh capture");
  if (capture) {
    expect_eq(capture->eventId, std::uint64_t{1},
              "Reset should restart the local diagnostic event sequence");
    expect_eq(capture->previousViewWorldWidth, 800.0f,
              "A gradual capture should retain the qualifying window baseline");
    expect_eq(capture->previousViewWorldHeight, 500.0f,
              "A gradual capture should retain both baseline dimensions");
    expect_eq(capture->triggerViewWorldWidth, 1000.0f,
              "A gradual capture should retain the cumulative trigger width");
    expect_eq(capture->frames.front().frame, std::uint64_t{23},
              "The cumulative threshold crossing should be the trigger sample");
    expect_eq(capture->frames.front().delta.tileDraws, std::uint64_t{3},
              "A cumulative-counter reset should not underflow frame deltas");
  }

  telemetry.reset();
  counters = {};
  telemetry.observe_view(40, 800.0f, 500.0f);
  expect_true(!telemetry.finish_frame(40, counters, 16.0).has_value(),
              "A stale-window fixture should establish its initial baseline");
  for (std::uint64_t frame = 41; frame <= 57; ++frame) {
    telemetry.observe_view(frame, 960.0f, 600.0f);
    expect_true(!telemetry.finish_frame(frame, counters, 16.0).has_value(),
                "A stable sub-threshold view should not start a capture");
  }
  telemetry.observe_view(58, 1000.0f, 625.0f);
  expect_true(!telemetry.finish_frame(58, counters, 16.0).has_value(),
              "A baseline older than the fixed window must not trigger a capture");
}

void test_scale_selection_precedence() {
  const auto& manifest = iee::game::current_manifest();

  auto standardInfo = make_tile_info(iee::game::TisTileDimensions::Standard, 20000,
                                     static_cast<int>(iee::game::TisTileDimensions::Standard), 0);
  const auto standardDetection = iee::game::detect_scale(standardInfo, 20000, manifest);
  expect_true(standardDetection.has_value(), "Header-first detection should produce a scale hint");
  if (standardDetection) {
    expect_eq(standardDetection->scaleFactor, 1,
              "Standard header values should win over heuristics");
    expect_true(standardDetection->source == iee::game::ScaleDetectionSource::TisHeader,
                "Standard header values should report TIS-header provenance");
  }

  auto tableOnlyInfo = make_tile_info(
      0x80, 20000, static_cast<int>(iee::game::TisTileDimensions::Upscaled4x), 0, false);
  const auto tableDetection = iee::game::detect_scale(tableOnlyInfo, 20000, manifest);
  expect_true(tableDetection.has_value(),
              "Table-derived detection should be used when the header is missing");
  if (tableDetection) {
    expect_eq(tableDetection->scaleFactor, 4, "Table-derived detection should detect 4x tiles");
    expect_true(tableDetection->source == iee::game::ScaleDetectionSource::TileTable,
                "Fallback should prefer deterministic table provenance over heuristics");
  }

  auto heuristicInfo = make_tile_info(0x80, 20000, 4096, 4096);
  heuristicInfo.header = nullptr;
  heuristicInfo.tileCount = 1;
  const auto heuristicDetection = iee::game::detect_scale(heuristicInfo, 20000, manifest);
  expect_true(heuristicDetection.has_value(), "Heuristics should still exist as a final fallback");
  if (heuristicDetection) {
    expect_eq(heuristicDetection->scaleFactor, 4,
              "Heuristic fallback should still detect upscaled tiles");
    expect_true(heuristicDetection->source == iee::game::ScaleDetectionSource::Heuristic,
                "Final fallback should report heuristic provenance");
  }

  bool linearFlag = true;
  auto linearInfo = make_tile_info(iee::game::TisTileDimensions::Upscaled4x, 12000,
                                   static_cast<int>(iee::game::TisTileDimensions::Upscaled4x), 0,
                                   true, &linearFlag);
  expect_true(iee::game::get_tis_linear_tiles_flag(linearInfo.tileset, manifest),
              "The manifest linear-tiles offset should be readable from synthetic data");
}

void test_shader_name_extraction() {
  using iee::game::extract_shader_name;
  expect_eq(extract_shader_name("// fpSEAM.glsl\nuniform float uTcScale;", "fp"),
            std::string("fpSEAM"), "extracts fp name");
  expect_eq(extract_shader_name("// vpDraw.glsl\nvoid main(){}", "vp"), std::string("vpDraw"),
            "extracts vp name");
  expect_true(extract_shader_name("// vpDraw.glsl\n", "fp").empty(), "prefix filter rejects vp");
  expect_true(extract_shader_name("no comment here", "fp").empty(), "no name -> empty");
}

void test_interface_contract() {
  const std::string_view original =
      "// fpSEAM.glsl\nuniform sampler2D sTex;\nuniform float uTcScale;\nvarying vec2 vTc;\nvoid "
      "main(){}";
  const std::string_view good =
      "#version 460 compatibility\nuniform sampler2D sTex;\nuniform float uTcScale;\nvarying vec2 "
      "vTc;\nvoid main(){}";
  const std::string_view bad = "#version 460 compatibility\nuniform sampler2D sTex;\nvoid main(){}";
  expect_true(iee::game::check_interface_contract(original, good).ok, "matching interface passes");
  const auto failed = iee::game::check_interface_contract(original, bad);
  expect_true(!failed.ok, "missing identifiers fail");
  expect_eq(failed.missingIdentifiers.size(), std::size_t{2}, "uTcScale and vTc reported");
}

// Regression: sTex is a substring of sTex1; a replacement declaring only sTex1 must NOT
// satisfy the sTex contract check (multi-texture blend shaders use both samplers).
void test_interface_contract_token_boundary() {
  const std::string_view original =
      "// fpBLEND.glsl\nuniform sampler2D sTex;\nuniform sampler2D sTex1;\nvoid main(){}";
  // Replacement that correctly declares both:
  const std::string_view good = "uniform sampler2D sTex;\nuniform sampler2D sTex1;\nvoid main(){}";
  // Replacement that omits sTex (only has sTex1 â€” which contains "sTex" as substring):
  const std::string_view bad_stex_only1 = "uniform sampler2D sTex1;\nvoid main(){}";
  expect_true(iee::game::check_interface_contract(original, good).ok,
              "both sTex and sTex1 present -> passes");
  const auto failed = iee::game::check_interface_contract(original, bad_stex_only1);
  expect_true(!failed.ok, "sTex1 must not satisfy sTex contract (token-boundary check)");
  expect_eq(failed.missingIdentifiers.size(), std::size_t{1}, "only sTex missing");
  expect_eq(failed.missingIdentifiers[0], std::string("sTex"), "missing identifier is sTex");
}
}  // namespace

void test_area_liquid_texture_packing() {
  iee::game::WedAreaInfo wed{};
  wed.baseWidth = 2;
  wed.baseHeight = 2;
  wed.overlays.resize(3);
  wed.overlays[1].liquidMode = iee::game::TileLiquidMode::Water;
  wed.overlays[2].liquidMode = iee::game::TileLiquidMode::Lava;
  // cell flags: bit N set = overlay N covers the cell
  wed.baseOverlayFlags = {
      0x00,  // no overlays -> mode 0
      0x02,  // overlay 1 (water) -> mode 1
      0x04,  // overlay 2 (lava) -> mode 2
      0x06,  // overlays 1+2 -> lowest overlay index wins -> mode 1
  };
  const auto packed = iee::game::pack_area_liquid_texture(wed);
  expect_true(packed.has_value(), "packs valid wed");
  if (packed) {
    expect_eq(packed->width, 2, "liquid width");
    expect_eq(packed->height, 2, "liquid height");
    expect_eq(packed->texels[0], std::uint8_t{0}, "no overlay -> 0");
    expect_eq(packed->texels[1], std::uint8_t{1}, "water overlay -> 1");
    expect_eq(packed->texels[2], std::uint8_t{2}, "lava overlay -> 2");
    expect_eq(packed->texels[3], std::uint8_t{1}, "first liquid overlay wins");
  }
}

void test_oil_liquid_classification() {
  using iee::game::TileLiquidMode;
  using iee::game::classify_liquid_tileset;
  using iee::game::tile_liquid_mode_name;

  expect_true(classify_liquid_tileset("WTOIL") == TileLiquidMode::Oil,
              "WTOIL should use the liquid shader path");
  expect_true(classify_liquid_tileset("wtoil06") == TileLiquidMode::Oil,
              "WTOIL classification should be case-insensitive");
  expect_true(tile_liquid_mode_name(TileLiquidMode::Oil) == "oil",
              "Oil liquid mode should have a stable diagnostic name");
  expect_true(classify_liquid_tileset("WTUNKNOWN") == TileLiquidMode::None,
              "Unknown WT overlays must remain unclassified");
}

void test_lava_variant_liquid_classification() {
  using iee::game::TileLiquidMode;
  using iee::game::classify_liquid_tileset;

  for (const std::string_view resref : {"WTLAVA", "WTLAVB", "WTLAVC", "WTLAVD"}) {
    expect_true(classify_liquid_tileset(resref) == TileLiquidMode::Lava,
                "Every AR2903 lava overlay must use the lava shader path");
  }
}

void test_liquid_tileset_fallback_tint() {
  using iee::game::liquid_tileset_fallback_tint;

  struct ExpectedTint {
    std::string_view resref;
    std::array<float, 3> linearRgb;
  };
  constexpr std::array expected{
      ExpectedTint{"WTLAKA", {0.067051f, 0.368126f, 0.406010f}},
      ExpectedTint{"WTLAKB", {0.067983f, 0.372867f, 0.409764f}},
      ExpectedTint{"WTLAKC", {0.066039f, 0.363237f, 0.403121f}},
      ExpectedTint{"WTLAKD", {0.067860f, 0.371557f, 0.409053f}},
      ExpectedTint{"WTLAKE", {0.062000f, 0.089000f, 0.117000f}},
      ExpectedTint{"WTPOOL", {0.089065f, 0.149378f, 0.234645f}},
      ExpectedTint{"WTSWAM", {0.036129f, 0.099635f, 0.094358f}},
      ExpectedTint{"WTSEW", {0.044581f, 0.059381f, 0.041765f}},
      ExpectedTint{"WTOIL", {0.019028f, 0.015909f, 0.020098f}},
  };
  for (const auto& expectedTint : expected) {
    const auto actual = liquid_tileset_fallback_tint(expectedTint.resref);
    expect_true(actual.has_value(),
                "Every processed liquid should have an authored fallback tint");
    if (!actual) continue;
    expect_true(std::abs((*actual)[0] - expectedTint.linearRgb[0]) < 0.000001f &&
                    std::abs((*actual)[1] - expectedTint.linearRgb[1]) < 0.000001f &&
                    std::abs((*actual)[2] - expectedTint.linearRgb[2]) < 0.000001f,
                "Processed-liquid fallback should preserve its measured linear tint");
  }
  expect_true(liquid_tileset_fallback_tint("wtlake") ==
                  liquid_tileset_fallback_tint("WTLAKE"),
              "Liquid fallback lookup should be case-insensitive");
  expect_true(!liquid_tileset_fallback_tint("WTUNKNOWN").has_value(),
              "Uncalibrated water overlays must not inherit another liquid's tint");
  expect_true(!liquid_tileset_fallback_tint("WTLAVA").has_value(),
              "Lava keeps its dedicated shader palette rather than a water fallback");
}

void test_engine_texture_descriptor_resolution() {
  using iee::game::gl::ENGINE_TEXTURE_DESCRIPTOR_COUNT;
  using iee::game::gl::ENGINE_TEXTURE_DESCRIPTOR_STRIDE;
  using iee::game::gl::EngineTextureDescriptor;
  using iee::game::gl::read_engine_texture_descriptor;

  std::vector<std::byte> table(ENGINE_TEXTURE_DESCRIPTOR_COUNT *
                               ENGINE_TEXTURE_DESCRIPTOR_STRIDE);
  constexpr unsigned slot = 44;
  const auto offset = static_cast<std::size_t>(slot) * ENGINE_TEXTURE_DESCRIPTOR_STRIDE;
  const unsigned glName = 48;
  const int width = 2048;
  const int height = 2048;
  std::memcpy(table.data() + offset, &glName, sizeof(glName));
  std::memcpy(table.data() + offset + 0x04, &width, sizeof(width));
  std::memcpy(table.data() + offset + 0x08, &height, sizeof(height));

  EngineTextureDescriptor descriptor{};
  expect_true(read_engine_texture_descriptor(table.data(), slot, descriptor) &&
                  descriptor.glName == glName && descriptor.width == width &&
                  descriptor.height == height,
              "PVRZ tint readback should resolve an engine slot to its live GL name");
  expect_true(descriptor.glName != slot,
              "engine texture slot must not be treated as an OpenGL name");

  table[offset + 0x0D] = std::byte{1};
  expect_true(!read_engine_texture_descriptor(table.data(), slot, descriptor),
              "pending-delete engine textures should be rejected");
  expect_true(!read_engine_texture_descriptor(table.data(), 0, descriptor) &&
                  !read_engine_texture_descriptor(table.data(),
                                                  ENGINE_TEXTURE_DESCRIPTOR_COUNT, descriptor),
              "out-of-range engine texture slots should be rejected");
}

void test_area_liquid_texture_packing_rejects_mismatch() {
  iee::game::WedAreaInfo wed{};
  wed.baseWidth = 3;
  wed.baseHeight = 1;
  wed.baseOverlayFlags = {0x00};  // wrong size
  expect_true(!iee::game::pack_area_liquid_texture(wed).has_value(),
              "flag/dimension mismatch -> nullopt");
  iee::game::WedAreaInfo empty{};
  expect_true(!iee::game::pack_area_liquid_texture(empty).has_value(), "empty -> nullopt");
}

void test_fpseam_override_asset_contract() {
  namespace fs = std::filesystem;
  const fs::path assetPath = fs::path("assets") / "override" / "fpSEAM.glsl";
  std::ifstream file(assetPath, std::ios::binary);
  expect_true(static_cast<bool>(file), "fpSEAM override asset exists (run tests from repo root)");
  if (!file) return;
  std::ostringstream contents;
  contents << file.rdbuf();
  const std::string source = contents.str();

  // Engine interface (from the live vanilla dump) must be fully preserved.
  constexpr std::string_view vanillaInterface =
      "uniform sampler2D uTex;\n"
      "uniform vec2 uTcScale;\n"
      "uniform vec4 uColorTone;\n"
      "varying vec2 vTc;\n"
      "varying vec2 vRef;\n"
      "varying vec4 vColor;\n";
  const auto contract = iee::game::check_interface_contract(vanillaInterface, source);
  expect_true(contract.ok, "fpSEAM override preserves the engine interface");
  for (const auto& missing : contract.missingIdentifiers) {
    std::cerr << "  missing identifier: " << missing << '\n';
  }

  // Our feed contract.
  for (const std::string_view name :
       {"uIeeShaderSuiteEnabled", "uIeeEnabled", "uIeeTime", "uIeeScroll", "uIeeZoom", "uIeeViewport", "uIeeWorldSizeInv",
        "uIeeWaterTint", "uIeeAreaMask", "uIeeNormalMap", "uIeeDudvMap", "uIeeFoamMap"}) {
    expect_true(source.find(name) != std::string::npos, "fpSEAM override declares feed uniform");
  }
  expect_true(source.find("#version") == std::string::npos,
              "no #version line (engine sources are ARB-era GLSL)");
  expect_true(
      source.find("ieeCoverageWithCenter") != std::string::npos &&
          source.find("ieeShoreFactor(vec2 worldPos, float centerCoverage)") != std::string::npos,
      "water shader should reuse center coverage instead of resampling it");
  expect_true(source.find("ieeSrgbToLinear") != std::string::npos &&
                  source.find("ieeLinearToSrgb") != std::string::npos,
              "water grading should explicitly cross the encoded/linear color boundary");
  expect_true(source.find("min(edgeDistance.x, edgeDistance.y) > 8.0") != std::string::npos,
              "interior land fragments should skip provably redundant coverage fetches");
  expect_true(source.find("if (ieeIsInteriorWater(worldPos, centerCoverage))") !=
                      std::string::npos &&
                  source.find("vec2(-cell, -cell)") != std::string::npos,
              "confirmed interior water should skip the shoreline filter");
  expect_true(source.find("cellMode > 3.5 && cellMode < 4.5") != std::string::npos &&
                  source.find("foamStrength = 0.18") != std::string::npos &&
                  source.find("specularStrength = 0.08") != std::string::npos,
              "sewage should keep its dedicated dirty low-reflection grade");
}

void test_shader_suite_neutral_override_assets() {
  namespace fs = std::filesystem;
  struct ShaderContract {
    std::string_view filename;
    std::string_view nativeInterface;
  };
  constexpr std::array contracts{
      ShaderContract{"fpSprite.glsl",
                     "uniform sampler2D uTex;\nuniform float uSpriteBlurAmount;\n"
                     "varying vec2 vTc;\nvarying vec4 vColor;\n"},
      ShaderContract{"fpSELECT.glsl",
                     "uniform sampler2D uTex;\nuniform float uSpriteBlurAmount;\n"
                     "uniform vec2 uTcScale;\nvarying vec2 vTc;\nvarying vec4 vColor;\n"},
      ShaderContract{"fpDraw.glsl",
                     "uniform sampler2D uTex;\nuniform vec4 uColorTone;\n"
                     "varying vec2 vTc;\nvarying vec4 vColor;\n"},
      ShaderContract{"fpTone.glsl",
                     "uniform sampler2D uTex;\nuniform vec4 uColorTone;\n"
                     "varying vec2 vTc;\nvarying vec4 vColor;\n"},
      ShaderContract{"fpFONT.glsl",
                     "uniform sampler2D uTex;\nvarying vec2 vTc;\n"
                     "varying vec4 vColor;\nvarying float depth;\n"},
      ShaderContract{"fpSEAM.glsl",
                     "uniform sampler2D uTex;\nuniform vec2 uTcScale;\n"
                     "uniform vec4 uColorTone;\nvarying vec2 vTc;\n"
                     "varying vec2 vRef;\nvarying vec4 vColor;\n"},
      ShaderContract{"fpYUV.glsl",
                     "uniform sampler2D uTex;\nvarying vec2 vTc;\n"
                     "varying vec2 vTcU;\nvarying vec2 vTcV;\nvarying vec4 vColor;\n"},
      ShaderContract{"fpYUVGRY.glsl",
                     "uniform sampler2D uTex;\nuniform sampler2D uTex2;\n"
                     "uniform vec4 uColorTone;\nvarying vec2 vTc;\n"
                     "varying vec2 vTcU;\nvarying vec2 vTcV;\nvarying vec4 vColor;\n"},
  };

  for (const auto& expected : contracts) {
    const auto assetPath = fs::path("assets") / "override" / expected.filename;
    std::ifstream file(assetPath, std::ios::binary);
    expect_true(static_cast<bool>(file), "every D3 shader override asset should exist");
    if (!file) continue;
    std::ostringstream contents;
    contents << file.rdbuf();
    const auto source = contents.str();
    expect_true(
        iee::game::check_interface_contract(expected.nativeInterface, source).ok,
        "every D3 shader override should preserve its native interface");
    expect_true(source.find("uIeeShaderSuiteEnabled") != std::string::npos,
                "every D3 shader override should expose the inactive suite master");
    if (expected.filename == "fpDraw.glsl" || expected.filename == "fpSprite.glsl" ||
        expected.filename == "fpSELECT.glsl") {
      const auto countOccurrences = [&](std::string_view needle) {
        std::size_t count = 0;
        std::size_t offset = 0;
        while ((offset = source.find(needle, offset)) != std::string::npos) {
          ++count;
          offset += needle.size();
        }
        return count;
      };
      expect_true(source.find("uIeeCreatureFilterMode") != std::string::npos &&
                      source.find("uIeeCreatureTexelSize") != std::string::npos &&
                      source.find("IEE_CREATURE_ROUTING_CONTRACT_V1") !=
                          std::string::npos,
                  "D4 creature draw shaders should expose active dynamic routing uniforms");
      expect_true(source.find("IEE_CREATURE_FILTER_CONTRACT_V1") != std::string::npos &&
                      source.find("uIeeCreatureFilterMode > 1.5") != std::string::npos &&
                      source.find("q = texCoord / texelSize - vec2(0.5)") !=
                          std::string::npos &&
                      source.find("baseTexel = floor(q)") != std::string::npos,
                  "D5 creature draw shaders should gate physical Catmull-Rom coordinates");
      expect_eq(countOccurrences("ieePremultipliedCreatureTap("), std::size_t{17},
                "D5 shader should define one tap helper and invoke exactly 16 taps");
      expect_eq(countOccurrences("ieeFetchCreatureCatmullRom("), std::size_t{2},
                "D5 shader should replace only its single central texture read");
      expect_true(source.find("sampleColor.rgb * sampleColor.a") != std::string::npos &&
                      source.find("alpha <= 0.000001") != std::string::npos &&
                      source.find("clamp(catmull.rgb, vec3(0.0), vec3(alpha))") !=
                          std::string::npos,
                  "D5 shader should reconstruct and clamp premultiplied RGBA");
      expect_true(source.find("fract(") == std::string::npos,
                  "D5 shader should preserve negative neighbor coordinates for edge clamping");
      expect_true(source.find("IEE_CREATURE_STYLE_CONTRACT_V1") !=
                          std::string::npos &&
                      source.find("ieeCreatureGaussianWeights") != std::string::npos &&
                      source.find("ieeApplyCreatureOutline") != std::string::npos &&
                      source.find("ieeCreatureHueSaturation") != std::string::npos &&
                      source.find("pow(max(color, vec3(0.0))") != std::string::npos,
                  "D6 creature draw shaders should expose the frozen style pipeline");
      for (const std::string_view uniform : {
               "uIeeCreatureStyleEnabled", "uIeeCreatureColorSpace",
               "uIeeCreatureSharpen", "uIeeCreatureGamma",
               "uIeeCreatureContrast", "uIeeCreatureBrightness",
               "uIeeCreatureSaturation", "uIeeCreatureHueDegrees",
               "uIeeCreatureOutlineMode", "uIeeCreatureOutlineSize",
               "uIeeCreatureTextureScale"}) {
        expect_true(source.find(uniform) != std::string::npos,
                    "D6 creature draw shader should declare every style uniform");
      }
      if (expected.filename == "fpSprite.glsl" ||
          expected.filename == "fpSELECT.glsl") {
        expect_true(source.find("IEE_SPRITE_SCOPE_CONTRACT_V1") !=
                        std::string::npos,
                    "D7 sprite shaders should expose the versioned x1 scope contract");
      }
    }
    expect_true(source.find("#version") == std::string::npos,
                "D3 shader overrides should accept the engine GLSL preamble");
    expect_true(source.find("void main") != std::string::npos,
                "every D3 shader override should define main");
  }
}

int verify_area_animation_archive(const std::filesystem::path& trial,
                                  const std::filesystem::path& originalAssets,
                                  const std::filesystem::path& catalog) {
  using iee::area_animation_x4::configure_area_packs;
  using iee::area_animation_x4::prepare_for_area;
  iee::core::init_logger((trial.parent_path() / "archive-stream.log").generic_string());
  if (!configure_area_packs(trial)) throw std::runtime_error("Missing trial areas");
  std::ifstream frames(catalog);
  if (!frames) throw std::runtime_error("Missing frame catalog");
  const auto overlay = trial / "area-animation-pack";
  std::string area, previous, frame;
  unsigned width, height;
  std::uint64_t totalBytes{}, count{}, areas{}, maxZoneBytes{}, zoneBytes{}, maxBitmap{};
  std::unique_ptr<iee::core::AreaAnimationArchive> archive;
  std::vector<std::byte> received, reference;
  struct CatalogFrame {
    std::string name;
    unsigned width, height;
  };
  std::vector<CatalogFrame> areaFrames;
  const auto verify_indexed_frames = [&] {
    if (!archive->finished() || archive->frame_count() != areaFrames.size())
      throw std::runtime_error("Unexpected extra frame records");
    for (auto i = areaFrames.size(); i > 0; --i) {
      const auto& [name, w, h] = areaFrames[i - 1];
      const auto bytes = std::size_t{w} * h * 4;
      received.resize(bytes);
      reference.resize(bytes);
      std::ifstream original(originalAssets / "areas" / previous / name, std::ios::binary);
      if (!original.read(reinterpret_cast<char*>(reference.data()), bytes) ||
          !archive->read_frame(static_cast<std::uint32_t>(i - 1), w, h, received) ||
          reference != received)
        throw std::runtime_error("Indexed frame differs: " + previous + "/" + name);
    }
    areaFrames.clear();
  };
  while (frames >> area >> frame >> width >> height) {
    if (area != previous) {
      if (archive) verify_indexed_frames();
      maxZoneBytes = std::max(maxZoneBytes, zoneBytes);
      zoneBytes = 0;
      if (!prepare_for_area(area, true)) throw std::runtime_error("Loader refused area " + area);
      std::ifstream registryFile(trial / "areas" / area / "AreaAnimations-X4.registry",
                                 std::ios::binary | std::ios::ate);
      const auto length = registryFile.tellg();
      if (length <= 0) throw std::runtime_error("Missing area registry");
      std::vector<std::byte> registry(static_cast<std::size_t>(length));
      if (!registryFile.seekg(0).read(reinterpret_cast<char*>(registry.data()), length))
        throw std::runtime_error("Truncated area registry");
      archive = std::make_unique<iee::core::AreaAnimationArchive>(overlay, overlay / (area + ".index"),
                                                                registry);
      previous = area;
      ++areas;
    }
    if (!width || !height || width > 32768 || height > 32768 ||
        std::uint64_t{width} * height * 4 > 512ull * 1024 * 1024)
      throw std::runtime_error("Invalid catalog frame dimensions");
    const auto bytes = static_cast<std::size_t>(width) * height * 4;
    received.resize(bytes);
    reference.resize(bytes);
    std::ifstream original(originalAssets / "areas" / area / frame, std::ios::binary);
    if (!original.read(reinterpret_cast<char*>(reference.data()), bytes) ||
        original.peek() != std::char_traits<char>::eof() ||
        !archive->read(width, height, received) || reference != received)
      throw std::runtime_error("Frame differs: " + area + "/" + frame);
    areaFrames.push_back({frame, width, height});
    totalBytes += bytes;
    zoneBytes += bytes;
    maxBitmap = std::max<std::uint64_t>(maxBitmap, archive->bitmap_capacity());
    ++count;
  }
  if (!frames.eof() || !archive)
    throw std::runtime_error("Invalid frame catalog end");
  verify_indexed_frames();
  maxZoneBytes = std::max(maxZoneBytes, zoneBytes);
  if (prepare_for_area("AR0000", true) || iee::area_animation_x4::ready())
    throw std::runtime_error("Area without a registry kept a loaded pack");
  std::cout << "Areas=" << areas << " frames=" << count << " fullBytes=" << totalBytes
            << " largestResidentAreaBytes=" << maxZoneBytes << " maxBitmapCapacity=" << maxBitmap
            << '\n';
  return 0;
}

int main(int argc, char** argv) {
  if (argc == 5 && std::string_view(argv[1]) == "--verify-area-animation-archive") {
    try {
      return verify_area_animation_archive(argv[2], argv[3], argv[4]);
    } catch (const std::exception& error) {
      std::cerr << error.what() << '\n';
      return 1;
    }
  }
  test_creature_sprite_xn_native_border_geometry();
  test_creature_sprite_native_pixel_encodings();
  test_creature_sprite_transient_texture_lifecycle();
  test_creature_sprite_registry_formats();
  test_parse_ida_pattern();
  test_unique_pattern_matching();
  test_indirect_call_slot();
  test_eeex_frame_pacing_signatures();
  test_detour_tolerant_matching();
  test_rel32_target_checked();
  test_writable_non_executable_guards();
  test_manifest_loading();
  test_rendered_area_owner_recovery();
  test_initial_map_redraw();
  test_runtime_type_layouts();
  test_file_format_layouts();
  test_eeex_doc_layout_maps();
  test_config_parsing();
  test_config_numeric_bounds();
  test_config_reports_malformed_values();
  test_logger_rotation_is_bounded();
  test_config_shader_override_defaults();
  test_water_overlay_route2_policy();
  test_config_creature_sprite_filter_precedence();
  test_config_creature_hd_shader_profile();
  test_config_sprite_shader_profiles();
  test_config_shader_override_roundtrip();
  test_catmull_rom_reference_weights();
  test_catmull_rom_premultiplied_reference();
  test_catmull_rom_shader_formula_matches_cpu_reference();
  test_shader_suite_creature_hd_math();
  test_shader_suite_creature_hd_routing();
  test_shader_suite_sprite_scope_routing();
  test_creature_sprite_filter_texture_registry();
  test_item_icon_x2_registry();
  test_map_page_shadow_pvrz_validation();
  test_map_page_prepare_queue();
  test_map_page_preload_contract();
  test_map_page_shadow_queue_bounds_and_generations();
  test_map_page_shadow_idle_cancellation();
  test_map_page_shadow_inflight_fallback_handshake();
  test_map_page_consume_gate_contract();
  test_native_occlusion_probe_correlation();
  test_native_occlusion_mask_capture();
  test_hierarchical_cache_budget_simulator();
  test_process_resource_telemetry();
  test_performance_sample_summary();
  test_area_animation_clock_probe();
  test_creature_interpolation_clock();
  test_area_animation_timeline_clock();
  test_area_animation_registry_formats();
  test_parse_dds_legacy_formats_and_mips();
  test_parse_dds_dx10_formats();
  test_parse_dds_rejects_unsupported_or_malformed_input();
  test_load_dds_texture_file_wrapper();
  test_parse_loaded_wed();
  test_wed_tint_candidates_are_bounded();
  test_decode_palette_tile_alpha();
  test_tis_header_dimension_decoding();
  test_supported_tile_dimensions_are_inferred_dynamically();
  test_tis_table_entry_bounds();
  test_tileset_runtime_cache_is_bounded_and_resettable();
  test_map_texture_telemetry_is_bounded_and_resettable();
  test_pvr_demand_telemetry_splits_nested_gl_phases();
  test_preload_residual_accounting();
  test_pvr_demand_loading_phases();
  test_map_view_burst_telemetry_is_buffered_and_resettable();
  test_scale_selection_precedence();
  test_tile_table_detection_ignores_garbage_steps();
  test_tis_tile_identity_matching();
  test_tile_table_detection_uses_coordinate_deltas();
  test_manifest_infgame_offsets();
  test_shader_name_extraction();
  test_interface_contract();
  test_interface_contract_token_boundary();
  test_area_liquid_texture_packing();
  test_oil_liquid_classification();
  test_lava_variant_liquid_classification();
  test_liquid_tileset_fallback_tint();
  test_engine_texture_descriptor_resolution();
  test_area_liquid_texture_packing_rejects_mismatch();
  test_fpseam_override_asset_contract();
  test_shader_suite_neutral_override_assets();

  if (g_failures != 0) {
    std::cerr << g_failures << " test(s) failed\n";
    return 1;
  }

  std::cout << "All InfinityEngine-Enhancer native tests passed\n";
  return 0;
}
