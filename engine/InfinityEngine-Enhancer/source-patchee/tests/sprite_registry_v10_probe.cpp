// Exercise the real private shard parser and lazy renderer cache without
// exposing test hooks in the DLL or generating a catalog for the prototype.
#include "../src/iee/creature_sprite_x2.cpp"

#include <iomanip>
#include <iostream>
#include <GL/gl.h>

namespace iee::probe {
void record_creature_texture_trace(unsigned, int, int, int, int, int,
                                   std::string_view) noexcept {}
}

namespace iee::creature_sprite_x2 {
namespace {
using Clock = std::chrono::steady_clock;

struct PlanePair {
  std::vector<std::uint8_t> indices, fractions;
};

struct Measurements {
  std::uint64_t bytes{}, logicalBytes{}, frames{}, planes{};
  double parseMs{};
  std::vector<double> decodeUs, lazyUs;
};

void require(bool condition, const char* message) {
  if (!condition) throw std::runtime_error(message);
}

ParsedRegistry open_shard(const std::filesystem::path& path, Measurements& measures) {
  const auto start = Clock::now();
  auto shard = parse_registry(path, RegistryFormat::Xn, true, 0, true, true);
  measures.parseMs += std::chrono::duration<double, std::milli>(Clock::now() - start).count();
  measures.bytes += shard.registryBytes;
  return shard;
}

void compare_metadata(const ParsedRegistry& old, const ParsedRegistry& compact) {
  require(std::tie(old.version, old.scale, old.animationId, old.fractionProfile, old.fractionRule,
                   old.resourceCount, old.frameCount, old.indexBytes) ==
          std::tie(compact.version, compact.scale, compact.animationId, compact.fractionProfile,
                   compact.fractionRule, compact.resourceCount, compact.frameCount, compact.indexBytes),
          "shard metadata differs");
  for (std::size_t n = 0; n < old.resources.size(); ++n) {
    const auto& a = old.resources[n];
    const auto& b = compact.resources[n];
    require(a.resref == b.resref && a.sourceSha256 == b.sourceSha256 && a.cycles == b.cycles &&
            a.frames.size() == b.frames.size(), "resource identity, native cycles or frame count differs");
    require(bool(a.partnerProfile) == bool(b.partnerProfile), "partner profile presence differs");
    if (a.partnerProfile) {
      require(a.partnerProfile->nativeKind == b.partnerProfile->nativeKind &&
              a.partnerProfile->sourcePalette == b.partnerProfile->sourcePalette &&
              a.partnerProfile->partners == b.partnerProfile->partners, "native palette/partners differ");
    }
    for (std::size_t f = 0; f < a.frames.size(); ++f) {
      const auto& x = a.frames[f];
      const auto& y = b.frames[f];
      require(std::tie(x.logicalWidth, x.logicalHeight, x.centerX, x.centerY,
                       x.transparent, x.nativeEmptyQuadrant, x.representatives, x.dependencies,
                       x.coverage, x.sdf, x.sdfMaterial) ==
              std::tie(y.logicalWidth, y.logicalHeight, y.centerX, y.centerY,
                       y.transparent, y.nativeEmptyQuadrant, y.representatives, y.dependencies,
                       y.coverage, y.sdf, y.sdfMaterial), "frame metadata or retained plane differs");
    }
  }
}

double measure_decode(const LazyShard& shard, std::uint64_t offset, std::uint32_t storedSize,
                      std::uint8_t codec, const std::vector<std::uint8_t>& expected) {
  if (expected.empty()) return 0;
  std::vector<std::uint8_t> stored(storedSize), logical(expected.size());
  require(read_lazy_shard_range_locked(shard, offset, stored), "cannot read plane for benchmark");
  auto best = (std::numeric_limits<double>::max)();
  for (int repeat = 0; repeat < 3; ++repeat) {
    const auto start = Clock::now();
    if (codec == kRegistryFrameCodecRaw) {
      std::memcpy(logical.data(), stored.data(), logical.size());
    } else {
      require(decode_stored_sprite_plane_locked(codec, stored, logical), "plane decode failed");
    }
    best = (std::min)(best, std::chrono::duration<double, std::micro>(Clock::now() - start).count());
    require(logical == expected, "isolated decoder differs from lazy cache");
  }
  return best;
}

void verify_lazy(ParsedRegistry&& parsed, const std::filesystem::path& path,
                 Measurements& measures, std::vector<PlanePair>& baseline, bool compare) {
  LoadedPack pack{.scale = parsed.scale, .animationId = parsed.animationId,
                  .frameCount = parsed.frameCount, .indexBytes = parsed.indexBytes,
                  .lazyPayloads = true, .resources = std::move(parsed.resources)};
  pack.lazyShards.push_back({.path = path, .identity = parsed.identity, .lease = std::move(parsed.lease)});
  activate_loaded_pack(std::move(pack));
  std::size_t ordinal = 0;
  for (std::size_t r = 0; r < g_resources.size(); ++r) {
    const auto& resource = g_resources[r];
    for (std::size_t f = 0; f < resource.frames.size(); ++f, ++ordinal) {
      const auto& frame = resource.frames[f];
      const FrameHandle handle{.resourceIndex = r, .frameIndex = f};
      const auto start = Clock::now();
      const auto* indices = frame_indices_locked(handle);
      const auto* fractions = frame_fractions_locked(handle);
      measures.lazyUs.push_back(std::chrono::duration<double, std::micro>(Clock::now() - start).count());
      require(indices && fractions, "renderer lazy read failed");
      if (compare) {
        require(*indices == baseline.at(ordinal).indices && *fractions == baseline.at(ordinal).fractions,
                "decoded I/F planes differ from legacy");
      } else {
        baseline.push_back({*indices, *fractions});
      }
      measures.logicalBytes += indices->size() + fractions->size() + frame.coverage.size() +
                               frame.sdf.size() + frame.sdfMaterial.size() * sizeof(std::uint32_t);
      measures.planes += 1 + !fractions->empty() + !frame.coverage.empty() + 2 * !frame.sdf.empty();
      ++measures.frames;
    }
  }
  // Time the isolated codec after the lazy pass, with a warm decoder and file cache.
  for (std::size_t r = 0; r < g_resources.size(); ++r) {
    for (std::size_t f = 0; f < g_resources[r].frames.size(); ++f) {
      const auto& frame = g_resources[r].frames[f];
      const FrameHandle handle{.resourceIndex = r, .frameIndex = f};
      const auto* indices = frame_indices_locked(handle);
      const auto* fractions = frame_fractions_locked(handle);
      require(indices && fractions, "renderer lazy reread failed");
      const auto& shard = g_lazyShards.front();
      measures.decodeUs.push_back(
          measure_decode(shard, frame.lazyIndexOffset, frame.lazyStoredBytes, frame.lazyCompressionCodec, *indices) +
          measure_decode(shard, frame.lazyFractionOffset, frame.lazyFractionStoredBytes, frame.lazyFractionCodec, *fractions));
    }
  }
  release();
}

void print_measurements(const char* label, Measurements& measures) {
  const auto percentiles = [](std::vector<double>& values) {
    std::sort(values.begin(), values.end());
    return std::array<double, 2>{values[values.size() / 2], values[(values.size() * 95 - 1) / 100]};
  };
  const auto decode = percentiles(measures.decodeUs);
  const auto lazy = percentiles(measures.lazyUs);
  std::cout << std::fixed << std::setprecision(2) << label << ": bytes=" << measures.bytes
            << " frames=" << measures.frames << " planes=" << measures.planes
            << " decodedBytes=" << measures.logicalBytes << " parseTotalMs=" << measures.parseMs
            << " decodeIF_p50/p95_us=" << decode[0] << '/' << decode[1]
            << " lazyIF_p50/p95_us=" << lazy[0] << '/' << lazy[1] << '\n';
}

int verify_catalog(const std::filesystem::path& assets, const std::filesystem::path& staging) {
  require(prepare(assets), "development catalog rejected");
  std::size_t leaves = 0, routes = 0;
  for (const auto& entry : std::filesystem::directory_iterator(staging)) {
    if (entry.path().extension() != ".registry") continue;
    const auto parsed = parse_registry(entry.path(), RegistryFormat::Xn, true, 0, false, true);
    require(parsed.resources.size() == 1, "expected one resource per V10 shard");
    const auto& resource = parsed.resources.front();
    const std::string_view resref(resource.resref.data(), resource.resref.size());
    std::vector<std::uint16_t> animations;
    if (resref.starts_with("CHFB1")) animations = {0x5010, 0x5110, 0x6010, 0x6015, 0x6110, 0x6115};
    if (resref.starts_with("MOGH")) animations = {0x7000};
    if (resref.starts_with("MAKH")) animations = {0x3000};
    require(!animations.empty(), "unexpected resource in development staging");
    // Choose a native cycle slot with an actual HD frame.
    int cycle = 0, slot = 0;
    for (const auto& slots : resource.cycles) {
      const auto it = std::find_if(slots.begin(), slots.end(), [&](auto f) {
        return f < resource.frames.size() && !resource.frames[f].nativeEmptyQuadrant;
      });
      if (it != slots.end()) { slot = static_cast<int>(it - slots.begin()); break; }
      ++cycle;
    }
    require(cycle < static_cast<int>(resource.cycles.size()), "no HD cycle slot to test");
    for (const auto animation : animations) {
      FrameHandle handle{};
      const auto deadline = Clock::now() + std::chrono::seconds(5);
      bool resolved = false;
      do {
        resolved = resolve_frame(animation, resource.resref, cycle, slot, handle);
        if (resolved) break;
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
      } while (Clock::now() < deadline);
      require(resolved && handle.frameIndex == resource.cycles[cycle][slot], "V10 catalog route did not resolve");
      std::lock_guard lock(g_mutex);
      const auto* live = resource_for_handle_locked(handle);
      require(live != nullptr, "V10 catalog resource missing");
      const auto& frame = live->frames[handle.frameIndex];
      require(g_lazyShards.at(frame.lazyShardIndex).path.filename() == entry.path().filename(),
              "catalog bound the wrong shard");
      const auto* indices = frame_indices_locked(handle);
      require(indices && indices->size() == frame.lazyIndexBytes, "V10 catalog lazy decode failed");
      ++routes;
    }
    ++leaves;
  }
  release();
  require(leaves == 39 && routes == 154, "incomplete three-family catalog check");
  std::cout << "Development catalog: " << routes << " routes, " << leaves << " V10 shards decoded\n";
  return 0;
}

int verify_ankheg_upload(const std::filesystem::path& assets) {
  require(prepare(assets), "development catalog rejected");
  FrameHandle handle{};
  constexpr std::array<char, 8> resref{'M','A','K','H','G','1'};
  bool resolved = false;
  for (int cycle = 0; cycle < 64 && !resolved; ++cycle) {
    resolved = resolve_frame(0x3000, resref, cycle, 0, handle, FrameResolveMode::WaitForAnkhegMetadata);
  }
  require(resolved, "cannot resolve Ankheg body");

  const HWND window = CreateWindowExW(WS_EX_NOACTIVATE, L"STATIC", L"IEE Ankheg test",
                                     WS_POPUP, 0, 0, 16, 16, nullptr, nullptr, nullptr, nullptr);
  require(window != nullptr, "cannot create OpenGL test window");
  const HDC dc = GetDC(window);
  PIXELFORMATDESCRIPTOR descriptor{};
  descriptor.nSize = sizeof(descriptor);
  descriptor.nVersion = 1;
  descriptor.dwFlags = PFD_DRAW_TO_WINDOW | PFD_SUPPORT_OPENGL;
  descriptor.iPixelType = PFD_TYPE_RGBA;
  descriptor.cColorBits = 32;
  const int format = ChoosePixelFormat(dc, &descriptor);
  require(format && SetPixelFormat(dc, format, &descriptor), "cannot select OpenGL pixel format");
  const HGLRC context = wglCreateContext(dc);
  require(context && wglMakeCurrent(dc, context), "cannot activate OpenGL test context");
  GLuint texture = 0;
  glGenTextures(1, &texture);
  const EngineTextureApi api{
      .DrawBindTexture = [](int name) { glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(name)); },
      .TexImage = [](int, int, const void*, unsigned char) {},
  };
  using iee::core::CreatureSpriteFilterMode;
  {
    std::lock_guard lock(g_mutex);
    const auto* resource = resource_for_handle_locked(handle);
    require(resource != nullptr, "Ankheg resource not resident");
    const auto& frame = resource->frames.at(handle.frameIndex);
    const auto* indices = frame_indices_locked(handle);
    const auto* fractions = frame_fractions_locked(handle);
    require(indices && fractions && !frame.sdf.empty() && frame.partnerProfile,
            "Ankheg SDF fixture incomplete");
    auto palette = frame.partnerProfile->sourcePalette;
    for (auto& color : palette) color |= 0xff000000;
    enforce_transparent_entry(frame, palette);
    constexpr NativePixelEncoding rgba{0x1908, 0x1401};
    const int width = logical_texture_extent(frame.logicalWidth);
    const int height = logical_texture_extent(frame.logicalHeight);
    for (const auto mode : {CreatureSpriteFilterMode::Nearest, CreatureSpriteFilterMode::CatmullRom}) {
      configure_filter_mode(mode, 0x3000);
      require(upload_frame_locked(frame, *indices, *fractions, palette, rgba, 2,
                                  static_cast<int>(texture), 0, api, width, height,
                                  FrameTextureLayout::Bordered, 0x3000), "Ankheg HD OpenGL upload failed");
      const auto metadata = creature_sprite_filter::registry().find(reinterpret_cast<std::uintptr_t>(context), texture);
      const auto expectedSdf = mode == CreatureSpriteFilterMode::Nearest ? 0 : 1;
      require(metadata && metadata->sdfEncoded == expectedSdf, "unexpected Ankheg SDF draw mode");
      if (mode == CreatureSpriteFilterMode::Nearest) {
        glBindTexture(GL_TEXTURE_2D, texture);
        GLint min = 0, mag = 0;
        glGetTexParameteriv(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, &min);
        glGetTexParameteriv(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, &mag);
        require(min == GL_NEAREST && mag == GL_NEAREST, "Ankheg sampler is not Nearest");
      }
    }
  }
  glDeleteTextures(1, &texture);
  wglMakeCurrent(nullptr, nullptr);
  wglDeleteContext(context);
  ReleaseDC(window, dc);
  DestroyWindow(window);
  release();
  std::cout << "MAKHG1 HD uploads: GL_NEAREST without SDF, CatmullRom with SDF\n";
  return 0;
}

int probe(int argc, char** argv) {
  if (argc == 3 && std::string_view(argv[1]) == "--ankheg-nearest") return verify_ankheg_upload(argv[2]);
  if (argc == 4 && std::string_view(argv[1]) == "--catalog") return verify_catalog(argv[2], argv[3]);
  if (argc >= 3 && std::string_view(argv[1]) == "--legacy") {
    Measurements old;
    for (int i = 2; i < argc; ++i) {
      auto source = open_shard(argv[i], old);
      std::cout << "Read legacy IEECSXN V" << source.version << '\n';
      std::vector<PlanePair> baseline;
      verify_lazy(std::move(source), argv[i], old, baseline, false);
    }
    print_measurements("legacy", old);
    return 0;
  }
  require(argc >= 3 && argc % 2 == 1, "usage: sprite_registry_v10_probe LEGACY COMPACT [LEGACY COMPACT ...]");
  Measurements old, compact;
  for (int i = 1; i < argc; i += 2) {
    try {
      auto source = open_shard(argv[i], old);
      auto candidate = open_shard(argv[i+1], compact);
      compare_metadata(source, candidate);
      std::vector<PlanePair> baseline;
      verify_lazy(std::move(source), argv[i], old, baseline, false);
      verify_lazy(std::move(candidate), argv[i+1], compact, baseline, true);
    } catch (const std::exception& error) {
      throw std::runtime_error(std::string(argv[i+1]) + ": " + error.what());
    }
  }
  print_measurements("legacy", old);
  print_measurements("compact V10", compact);
  return 0;
}
} // namespace
} // namespace iee::creature_sprite_x2

int main(int argc, char** argv) {
  try {
    return iee::creature_sprite_x2::probe(argc, argv);
  } catch (const std::exception& error) {
    iee::creature_sprite_x2::release();
    std::cerr << error.what() << '\n';
    return 1;
  }
}
