// 30 fps creature interpolation probe: loads a catalog whose V7 leaves carry the
// annex table (N native cycles, N tables, marker {0xFFFF, 0xF30F, N}) and checks
// every native slot against an oracle written by the asset builder:
//   <animation-hex> <resref> <cycle> <slot> <native-frame> <intermediate-frame|-1>
// Usage: creature_interpolation_probe <assets-dir> <oracle.txt>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <thread>
#include "iee/creature_sprite_x2.h"

namespace iee::probe {
void record_creature_texture_trace(unsigned, int, int, int, int, int, std::string_view) noexcept {}
}  // namespace iee::probe
namespace cs = iee::creature_sprite_x2;

namespace {
void require(bool ok, const std::string& message) {
  if (!ok) throw std::runtime_error(message);
}

bool resolve(std::uint16_t animation, const std::array<char, 8>& resref, int cycle, int slot,
             bool interpolated, cs::FrameHandle& out) {
  const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(10);
  bool ok = false;
  do {
    ok = cs::resolve_frame(animation, resref, cycle, slot, out, cs::FrameResolveMode::NonBlocking,
                           cs::FramePlaybackMode::Strict, interpolated);
    if (ok || !cs::pending_catalog_loads()) break;
    std::this_thread::sleep_for(std::chrono::milliseconds(1));
  } while (std::chrono::steady_clock::now() < deadline);
  return ok;
}
}  // namespace

int main(int argc, char** argv) {
  try {
    require(argc == 3, "usage: creature_interpolation_probe assets oracle.txt");
    require(cs::prepare(std::filesystem::path(argv[1])), "catalog rejected");
    std::ifstream oracle(argv[2]);
    require(static_cast<bool>(oracle), "oracle missing");
    std::string line;
    std::size_t slots = 0, intermediates = 0;
    while (std::getline(oracle, line)) {
      if (line.empty()) continue;
      std::istringstream row(line);
      std::string animationText, name;
      int cycle = 0, slot = 0;
      long native = 0, intermediate = 0;
      require(static_cast<bool>(row >> animationText >> name >> cycle >> slot >> native >> intermediate),
              "oracle row: " + line);
      const auto animation = static_cast<std::uint16_t>(std::stoul(animationText, nullptr, 16));
      std::array<char, 8> resref{};
      require(name.size() <= resref.size(), "resref length");
      std::copy(name.begin(), name.end(), resref.begin());
      cs::FrameHandle plain{}, shown{};
      require(resolve(animation, resref, cycle, slot, false, plain), "native unresolved: " + line);
      require(plain.frameIndex == static_cast<std::uint32_t>(native) && !cs::frame_is_interpolated(plain),
              "native frame differs: " + line);
      require(resolve(animation, resref, cycle, slot, true, shown), "interpolated unresolved: " + line);
      const auto expected = intermediate < 0 ? native : intermediate;
      require(shown.frameIndex == static_cast<std::uint32_t>(expected), "intermediate differs: " + line);
      require(cs::frame_is_interpolated(shown) == (intermediate >= 0), "interpolated flag differs: " + line);
      ++slots;
      intermediates += intermediate >= 0;
    }
    require(slots > 0, "empty oracle");
    std::cout << "creature interpolation probe: " << slots << " native slots, " << intermediates
              << " intermediates verified\n";
    return 0;
  } catch (const std::exception& error) {
    std::cerr << "creature interpolation probe failed: " << error.what() << '\n';
    return 1;
  }
}
