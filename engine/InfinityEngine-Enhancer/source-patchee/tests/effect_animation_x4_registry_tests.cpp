#include <array>
#include <cstdio>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
#include <chrono>
#include <thread>

#include "iee/effect_animation_x4_registry.h"
#include "iee/core/effect_playback_profile.h"
#include "iee/core/effect_storage_index.h"
#include "iee/core/effect_crop_index.h"
#include "iee/core/effect_tile_index.h"
#include "iee/core/effect_shared_tile_index.h"
#include "iee/core/process_resource_telemetry.h"
#include <bcrypt.h>

namespace {
constexpr std::array<char, 8> kMagic{{'I', 'E', 'E', 'E', 'F', 'X', '4', '\0'}};
constexpr std::array<char, 8> kResref{{'S', 'P', 'M', 'A', 'G', 'M', 'I', 'S'}};

void append_u32(std::vector<std::byte>& bytes, std::uint32_t value) {
  for (int shift = 0; shift < 32; shift += 8) {
    bytes.push_back(static_cast<std::byte>((value >> shift) & 0xFFu));
  }
}

bool write_fixture(const std::filesystem::path& directory, bool timeline = false, bool profiles = false,
                   const std::array<char, 8>& resref = kResref) {
  std::error_code error;
  std::filesystem::create_directories(directory, error);
  if (error) return false;

  std::vector<std::byte> registry;
  registry.insert(registry.end(), reinterpret_cast<const std::byte*>(kMagic.data()),
                  reinterpret_cast<const std::byte*>(kMagic.data()) + kMagic.size());
  append_u32(registry, profiles ? 3 : (timeline ? 2 : 1));  // version
  append_u32(registry, 4);  // scale
  append_u32(registry, 1);  // resource count
  append_u32(registry, 0);  // reserved
  registry.insert(registry.end(), reinterpret_cast<const std::byte*>(resref.data()),
                  reinterpret_cast<const std::byte*>(resref.data()) + resref.size());
  const auto frameCount = timeline ? 12 : 6;
  append_u32(registry, frameCount);
  append_u32(registry, 1);  // cycle count
  for (int frame = 0; frame < frameCount; ++frame) {
    append_u32(registry, 64);
    append_u32(registry, 64);
  }
  append_u32(registry, 6);
  for (std::uint32_t slot = 0; slot < 6; ++slot) {
    append_u32(registry, timeline ? slot * 2 : slot);
  }
  if (timeline) {
    append_u32(registry, 15);  // native FPS numerator
    append_u32(registry, 1);   // native FPS denominator
    append_u32(registry, 30);  // target FPS numerator
    append_u32(registry, 1);   // target FPS denominator
    append_u32(registry, 12);  // phase count
    for (std::uint32_t phase = 0; phase < 12; ++phase) append_u32(registry, phase);
  }

  if (profiles) {
    append_u32(registry, 1); // one alternate cycle
    append_u32(registry, 0); // cycle zero
    append_u32(registry, 12);
    for (std::uint32_t phase = 0; phase < 12; ++phase) append_u32(registry, 11 - phase);
  }
  std::ofstream registryStream(directory / "EffectAnimations-X4.registry", std::ios::binary);
  registryStream.write(reinterpret_cast<const char*>(registry.data()),
                       static_cast<std::streamsize>(registry.size()));
  if (!registryStream) return false;
  const std::vector<std::byte> pixels(64 * 4 * 64 * 4 * 4, std::byte{0x7F});
  for (int frame = 0; frame < frameCount; ++frame) {
    char name[64]{};
    std::snprintf(name, sizeof(name), "EFX4-%.8s-frame%03d.rgba", resref.data(), frame);
    std::ofstream frameStream(directory / name, std::ios::binary);
    frameStream.write(reinterpret_cast<const char*>(pixels.data()),
                      static_cast<std::streamsize>(pixels.size()));
    if (!frameStream) return false;
  }
  return true;
}
bool streaming_contracts(const std::filesystem::path& root) {
  using namespace iee::effect_animation_x4;
  if (!write_fixture(root, true, true)) return false;
  Options options; options.streaming = true;
  if (!prepare(root, options)) return false;
  auto stats = cpu_cache_stats();
  FrameHandle loop{}, once{};
  const bool profiles = resolve_timeline_frame(kResref, 0, 0, 64, 64, loop) &&
      resolve_timeline_frame(kResref, 0, 0, 64, 64, once, true) &&
      loop.frameIndex == 0 && once.frameIndex == 11 && loop.generation &&
      loop.generation == once.generation;
  if (!profiles || stats.reads != 4 || stats.readyBytes != 4 * 64 * 64 * 64) return false;
  const auto oldSerial = occurrence_serial(0x1234);
  if (!oldSerial || end_occurrence(0x1234) != oldSerial || occurrence_serial(0x1234) == oldSerial)
    return false;
  release();
  // A table padded to 12 phases but only 2 native slots: window must wrap at 4.
  if (!write_fixture(root, true)) return false;
  auto path = root / "EffectAnimations-X4.registry";
  std::ifstream input(path, std::ios::binary | std::ios::ate);
  std::vector<std::byte> raw(static_cast<std::size_t>(input.tellg()));
  input.seekg(0); input.read(reinterpret_cast<char*>(raw.data()), raw.size()); input.close();
  constexpr std::size_t countOffset = 24 + 16 + 12 * 8;
  raw[countOffset] = std::byte{2};
  raw.erase(raw.begin() + countOffset + 4 + 2 * 4, raw.begin() + countOffset + 4 + 6 * 4);
  { std::ofstream out(path, std::ios::binary); out.write(reinterpret_cast<const char*>(raw.data()), raw.size()); }
  options.cpu.headBytes = 0;
  if (!prepare(root, options)) return false;
  prefetch_window(0x5678, kResref, 0, 3, false, false);
  const auto end = std::chrono::steady_clock::now() + std::chrono::seconds(3);
  while (cpu_cache_stats().reads < 4 && std::chrono::steady_clock::now() < end)
    std::this_thread::sleep_for(std::chrono::milliseconds(1));
  stats = cpu_cache_stats();
  release();
  if (stats.reads != 4 || stats.pinnedBytes != 4 * 64 * 64 * 64) return false;
  constexpr std::array<char, 8> groundWeb{'Y','3','1','N','0','9','6'};
  options.preloadImpactFrames = true;
  if (!write_fixture(root, true, true, groundWeb) || !prepare(root, options)) return false;
  begin_session();
  FrameHandle impact{};
  const auto warmed = cpu_cache_stats();
  const bool readyAtImpact = resolve_timeline_frame(groundWeb, 0, 3, 64, 64, impact) &&
      cpu_frame_state(impact) == iee::core::EffectFrameCache::State::Ready &&
      warmed.reads == 12 && warmed.pinnedBytes == 12 * 64 * 64 * 64;
  release();
  if (!readyAtImpact) return false;
  constexpr std::array<char, 8> skullFragment{'S','K','L','H'};
  if (!write_fixture(root, true, false, skullFragment) || !prepare(root, options)) return false;
  FrameHandle opening{}, later{};
  using FrameState = iee::core::EffectFrameCache::State;
  const bool boundedOpening = cpu_cache_stats().reads == 6 &&
      resolve_timeline_frame(skullFragment, 0, 5, 64, 64, opening) &&
      resolve_timeline_frame(skullFragment, 0, 6, 64, 64, later) &&
      cpu_frame_state(opening) == FrameState::Ready && cpu_frame_state(later) == FrameState::Absent;
  release();
  options.preloadImpactFrames = false;
  if (!boundedOpening) return false;
  // >512 resources and >8GiB declared payload, without creating or reading RGBA.
  std::vector<std::byte> registry;
  registry.insert(registry.end(), reinterpret_cast<const std::byte*>(kMagic.data()),
                   reinterpret_cast<const std::byte*>(kMagic.data()) + 8);
  append_u32(registry, 1); append_u32(registry, 4);
  append_u32(registry, 1000); append_u32(registry, 0);
  for (unsigned i = 0; i < 1000; ++i) {
    char ref[9]{}; std::snprintf(ref, sizeof(ref), "F%07u", i);
    registry.insert(registry.end(), reinterpret_cast<const std::byte*>(ref),
                     reinterpret_cast<const std::byte*>(ref) + 8);
    for (auto value : {1u, 1u, 512u, 512u, 1u, 0u}) append_u32(registry, value);
  }
  { std::ofstream out(path, std::ios::binary); out.write(reinterpret_cast<const char*>(registry.data()), registry.size()); }
  const bool scalable = prepare(root, options) && cpu_cache_stats().reads == 0 &&
      contains_resource({'F','0','0','0','0','9','9','9'});
  release();
  return scalable && !prepare(root); // eager capacity remains its historical contract
}
}  // namespace

bool storage_contracts(const std::filesystem::path& root) {
  using namespace iee::effect_animation_x4;
  if (!write_fixture(root, true, true)) return false;
  std::ifstream in(root/"EffectAnimations-X4.registry",std::ios::binary|std::ios::ate);
  std::vector<std::byte> registry(static_cast<std::size_t>(in.tellg()));
  in.seekg(0);in.read(reinterpret_cast<char*>(registry.data()),registry.size());in.close();
  const std::array<char,8> magic{'I','E','E','F','X','S','1',0};
  std::vector<std::byte> index(reinterpret_cast<const std::byte*>(magic.data()),reinterpret_cast<const std::byte*>(magic.data())+8);
  for(auto n:{1u,12u,static_cast<unsigned>(registry.size()),0u}) append_u32(index,n);
  index.insert(index.end(),registry.begin(),registry.end());
  for(unsigned i=0;i<12;++i) append_u32(index,0);
  const auto write=[&](const auto& bytes) {
    std::ofstream out(root/"EffectStorage-X4.index",std::ios::binary);
    out.write(reinterpret_cast<const char*>(bytes.data()),bytes.size());
  };
  write(index);
  for(unsigned i=1;i<12;++i) {
    char name[64]{};std::snprintf(name,sizeof(name),"EFX4-SPMAGMIS-frame%03u.rgba",i);
    std::filesystem::remove(root/name);
  }
  FrameHandle a{},b{};
  bool ok=prepare(root) && resolve_timeline_frame(kResref,0,0,64,64,a) &&
      resolve_timeline_frame(kResref,0,0,64,64,b,true) && a.frameIndex!=b.frameIndex;
  release();
  Options options;options.streaming=true;
  ok=ok && prepare(root,options) && cpu_cache_stats().readyBytes==4*64*64*64;
  release();
  const auto reject=[&](std::vector<std::byte> bad) {write(bad);const bool rejected=!prepare(root,options)&&!ready();release();return rejected;};
  auto bad=index;bad[0]=std::byte{0};ok=ok&&reject(bad);
  bad=index;bad[8]=std::byte{2};ok=ok&&reject(bad);
  bad=index;bad[12]=std::byte{11};ok=ok&&reject(bad);
  bad=index;bad[20]=std::byte{1};ok=ok&&reject(bad);
  bad=index;bad[24]=std::byte{0};ok=ok&&reject(bad); // exact registry mismatch
  bad=index;bad.pop_back();ok=ok&&reject(bad);
  bad=index;bad.push_back(std::byte{0});ok=ok&&reject(bad);
  const auto base=24+registry.size();
  bad=index;bad[base+4]=std::byte{12};ok=ok&&reject(bad); // out of range
  bad=index;bad[base]=std::byte{1};ok=ok&&reject(bad); // 0 -> 1 -> 0 cycle
  std::vector<std::uint64_t> sizes(12,64*64*64);sizes[1]=1;
  bool wrongSize=false;
  try { (void)iee::core::effect_storage_index(index,registry,sizes); }
  catch(const std::exception&) {wrongSize=true;}
  ok=ok&&wrongSize;
  write(index);std::filesystem::remove(root/"EFX4-SPMAGMIS-frame000.rgba");
  ok=ok&&!prepare(root);release();
  std::filesystem::remove(root/"EffectStorage-X4.index");
  return ok;
}

bool crop_rectangles(const std::filesystem::path& root) {
  using iee::core::EffectCropIndex;
  std::filesystem::create_directories(root);
  const auto pixels = root / "crop-fixture.rgba";
  // Two rows at x=1 in a 3x2 canvas. The first pixel has RGB under zero alpha.
  constexpr std::array<char, 8> content{8, 0, 0, 0, 7, 6, 5, 4};
  { std::ofstream out(pixels, std::ios::binary); out.write(content.data(), content.size()); }
  std::vector<std::byte> index(80);
  constexpr char magic[] = "IEECROP2";
  for (std::size_t i = 0; i < 8; ++i) index[i] = static_cast<std::byte>(magic[i]);
  index[8] = std::byte{2};
  index[12] = std::byte{3};
  const auto append_rect = [&](std::uint32_t id, unsigned x, unsigned w, unsigned h, unsigned offset) {
    append_u32(index, id);
    append_u32(index, 3u | (2u << 16));
    append_u32(index, x);
    append_u32(index, w | (h << 16));
    append_u32(index, offset);
    append_u32(index, 0);
  };
  append_rect(0, 1, 1, 2, 0);
  append_rect(2, 0, 0, 0, 8);
  const std::array<std::uint32_t, 3> shared{0, 0, 2};
  const EffectCropIndex::Digest empty{};
  const auto dimensions = [](std::size_t) { return std::pair{3u, 2u}; };
  EffectCropIndex pack(index, 3, shared, empty, empty, pixels, content.size(), dimensions);
  std::array<std::byte, 24> frame;
  frame.fill(std::byte{255});
  if (!pack.read(0, frame)) return false;
  std::array<std::byte, 24> expected{};
  for (std::size_t i = 0; i < 4; ++i) {
    expected[4 + i] = static_cast<std::byte>(content[i]);
    expected[16 + i] = static_cast<std::byte>(content[4 + i]);
  }
  if (frame != expected || pack.read(1, frame) || !pack.read(2, frame) ||
      frame != std::array<std::byte, 24>{}) return false;
  const auto rejected = [&](std::size_t byte) {
    auto invalid = index;
    invalid[byte] ^= std::byte{0x80};
    try { EffectCropIndex bad(invalid, 3, shared, empty, empty, pixels, content.size(), dimensions); }
    catch (const std::runtime_error&) { return true; }
    return false;
  };
  return rejected(16) && rejected(88) && rejected(96);
}

bool tile_rectangles(const std::filesystem::path& root) {
  using iee::core::EffectCropIndex;
  using iee::core::EffectTileIndex;
  const EffectCropIndex::Digest empty{};
  std::vector<std::byte> cropBytes(80), index(48);
  for (std::size_t i = 0; i < 8; ++i) {
    cropBytes[i] = static_cast<std::byte>("IEECROP2"[i]);
    index[i] = static_cast<std::byte>("IEETILE1"[i]);
  }
  cropBytes[8] = cropBytes[12] = index[8] = index[12] = std::byte{3};
  const auto crop_rect = [&](unsigned id, unsigned x, unsigned y, unsigned w, unsigned h, unsigned offset) {
    for (const auto word : {id, 13u | (11u << 16), x | (y << 16), w | (h << 16), offset, 0u})
      append_u32(cropBytes, word);
  };
  crop_rect(0, 1, 2, 9, 5, 0);
  crop_rect(1, 2, 3, 5, 1, 180);
  crop_rect(2, 0, 0, 0, 0, 200);
  auto crop = std::make_shared<EffectCropIndex>(cropBytes, 3, std::span<const std::uint32_t>{}, empty,
      empty, std::filesystem::path{}, std::nullopt, [](std::size_t) { return std::pair{13u, 11u}; });
  const auto tile_record = [&](unsigned offset, unsigned bitmap, unsigned edge) {
    for (const auto word : {offset, 0u, bitmap, edge}) append_u32(index, word);
  };
  tile_record(0, 0, 4);
  tile_record(84, 1, 0);
  tile_record(104, 1, 0);
  index.push_back(std::byte{0b100101});
  const auto indexPath = root / "tile-fixture.index";
  const auto pixelPath = root / "tile-fixture.rgba";
  const auto write_index = [&] {
    std::ofstream out(indexPath, std::ios::binary);
    out.write(reinterpret_cast<const char*>(index.data()), index.size());
  };
  write_index();
  std::array<std::byte, 13 * 11 * 4> expected{}, output{};
  {
    std::ofstream out(pixelPath, std::ios::binary);
    unsigned char color = 0x11;
    for (unsigned y = 0; y < 5; ++y) {
      for (unsigned x = 0; x < 9; ++x) {
        if (x != 8 && (x >= 4 || y >= 4)) continue;
        const char pixel[4] = {static_cast<char>(color), 0, 0, 0};
        out.write(pixel, 4);
        expected[((y + 2) * 13 + x + 1) * 4] = static_cast<std::byte>(color++);
      }
    }
    for (int i = 0; i < 20; ++i) out.put(static_cast<char>(0x37 + i));
  }
  const EffectTileIndex reader(crop, indexPath, pixelPath, empty, 3, 104);
  if (reader.max_bitmap_bytes() != 1 || !reader.read(0, output) || output != expected) return false;
  expected.fill(std::byte{});
  for (int i = 0; i < 20; ++i) expected[(3 * 13 + 2) * 4 + i] = static_cast<std::byte>(0x37 + i);
  if (!reader.read(1, output) || output != expected || !reader.read(2, output) ||
      output != decltype(output){} || reader.read(3, output)) return false;
  index.back() |= std::byte{0x80};
  write_index();
  if (reader.read(0, output)) return false;
  index[16] = std::byte{1};
  write_index();
  try { EffectTileIndex wrongBinding(crop, indexPath, pixelPath, empty, 3, 104); }
  catch (const std::runtime_error&) { return true; }
  return false;
}

int compare_shared_tiles(const std::filesystem::path& tiled, const std::filesystem::path& shared) {
  using namespace iee::core;
  const auto sha256 = [](std::span<const std::byte> bytes) {
    EffectCropIndex::Digest result{};
    BCRYPT_ALG_HANDLE alg{};
    if (BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, nullptr, 0) < 0)
      throw std::runtime_error("cannot open SHA256");
    const auto status = BCryptHash(alg, nullptr, 0,
        reinterpret_cast<PUCHAR>(const_cast<std::byte*>(bytes.data())),
        static_cast<ULONG>(bytes.size()), reinterpret_cast<PUCHAR>(result.data()),
        static_cast<ULONG>(result.size()));
    BCryptCloseAlgorithmProvider(alg, 0);
    if (status < 0) throw std::runtime_error("cannot hash index");
    return result;
  };
  constexpr std::uint64_t limit = 512ull << 30;
  const EffectTileFile cropFile(shared / "EffectCrops-X4.index", limit);
  const auto data = cropFile.bytes();
  const auto number = [](std::span<const std::byte> bytes, std::size_t offset, unsigned size) {
    std::uint64_t value{};
    for (unsigned i = 0; i < size; ++i)
      value |= std::uint64_t{std::to_integer<unsigned char>(bytes[offset+i])} << (8*i);
    return value;
  };
  const auto field = [&](std::size_t offset, unsigned size) {
    return static_cast<unsigned>(number(data, offset, size));
  };
  if (data.size() < 80 || data.size() != 80 + std::uint64_t{field(8, 4)} * 24)
    throw std::runtime_error("invalid fixture crop size");
  const auto logical = field(12, 4);
  std::vector<std::uint32_t> canonical(logical, 0);
  std::vector<std::pair<unsigned, unsigned>> dimensions(logical);
  for (std::size_t offset = 80; offset < data.size(); offset += 24) {
    const auto id = field(offset, 4);
    if (id >= logical) throw std::runtime_error("invalid fixture crop id");
    canonical[id] = id;
    dimensions[id] = {field(offset+4, 2), field(offset+6, 2)};
  }
  EffectCropIndex::Digest registry{}, storage{};
  std::copy_n(data.begin()+16, 32, registry.begin());
  std::copy_n(data.begin()+48, 32, storage.begin());
  auto crop = std::make_shared<EffectCropIndex>(
      std::vector<std::byte>(data.begin(), data.end()), logical, canonical, registry, storage,
      std::filesystem::path{}, std::nullopt, [&](std::size_t id) { return dimensions[id]; });
  const auto start = capture_process_resource_snapshot();
  const auto hash = sha256(data);
  const auto oldPayload = tiled / "EffectTiles-X4.rgba";
  EffectTileIndex old(crop, tiled / "EffectTiles-X4.index", oldPayload, hash, logical,
                      std::filesystem::file_size(oldPayload));
  EffectSharedTileIndex packed(crop, shared, hash, logical, limit, sha256);
  const EffectTileFile oldIndex(tiled / "EffectTiles-X4.index", limit), oldPixels(oldPayload, limit);
  const auto records = oldIndex.bytes();
  const auto maskStart = 48 + 16 * crop->count();
  std::vector<std::byte> expected, decoded, sample;
  std::uint64_t totalBytes{}, standaloneNs{}, sharedNs{};
  for (std::size_t i = 0; i < crop->count(); ++i) {
    const auto rect = crop->record(i);
    const auto bytes = std::size_t{rect.width} * rect.height * 4;
    expected.resize(bytes);
    decoded.resize(bytes);
    using Clock = std::chrono::steady_clock;
    const auto before = Clock::now();
    const auto offset = 48 + 16*i;
    const auto pixelStart = number(records, offset, 8);
    const auto pixelEnd = i+1 == crop->count() ? oldPixels.bytes().size() :
                          number(records, offset+16, 8);
    const auto maskOffset = number(records, offset+8, 4);
    const auto maskEnd = i+1 == crop->count() ? records.size()-maskStart :
                         number(records, offset+24, 4);
    const auto bitmap = records.subspan(maskStart+maskOffset, maskEnd-maskOffset);
    const auto pixels = oldPixels.bytes().subspan(pixelStart, pixelEnd-pixelStart);
    std::copy(pixels.begin(), pixels.end(), expected.begin());
    if (!expand_rgba_tiles({rect.width, rect.height, rect.x, rect.y, rect.w, rect.h},
                           static_cast<unsigned>(number(records, offset+12, 4)),
                           {reinterpret_cast<const unsigned char*>(bitmap.data()), bitmap.size()},
                           pixels.size(), expected))
      throw std::runtime_error("standalone reader failed");
    const auto middle = Clock::now();
    if (!packed.read(rect.id, decoded)) throw std::runtime_error("shared reader failed");
    const auto end = Clock::now();
    if (expected != decoded)
      throw std::runtime_error("shared frame differs: " + std::to_string(rect.id));
    if (i%2048 == 0) {
      sample.resize(bytes);
      if (!old.read(rect.id, sample) || sample != decoded)
        throw std::runtime_error("standalone sample differs");
    }
    standaloneNs += std::chrono::duration_cast<std::chrono::nanoseconds>(middle-before).count();
    sharedNs += std::chrono::duration_cast<std::chrono::nanoseconds>(end-middle).count();
    totalBytes += bytes;
    if ((i+1)%16384 == 0) std::cout << "Compared frames: " << i+1 << std::endl;
  }
  const auto finish = capture_process_resource_snapshot();
  std::cout << "physicalFrames=" << crop->count() << " logicalFrames=" << logical
            << " byteExact=" << totalBytes << " tiledReadNs=" << standaloneNs
            << " sharedReadNs=" << sharedNs << " privateBefore=" << start.privateBytes
            << " privateAfter=" << finish.privateBytes << " peakWorkingSet=" << finish.peakWorkingSetBytes
            << '\n';
  return 0;
}

int main(int argc, char** argv) {
  if (argc == 4 && std::string_view(argv[1]) == "--compare-shared-tiles") {
    try { return compare_shared_tiles(argv[2], argv[3]); }
    catch (const std::exception& e) { std::cerr << e.what() << '\n'; return 1; }
  }
  int option=1;
  std::uint64_t metadataMiB=0;
  if(argc>3 && std::string_view(argv[1])=="--metadata-mib") {
    try {
      std::size_t end=0;const std::string value(argv[2]);
      metadataMiB=std::stoull(value,&end);
      if(end!=value.size() || !metadataMiB || metadataMiB>256) return 1;
    } catch(...) {return 1;}
    option=3;
  }
  const bool catalogueOnly = argc > option+1 && std::string_view(argv[option]) == "--catalogue-only";
  const bool streamingPack = argc > option+1 && std::string_view(argv[option]) == "--streaming";
  const int first = option + (catalogueOnly || streamingPack ? 1 : 0);
  if (argc == first + 1 || argc == first + 2) {
    iee::effect_animation_x4::Options options;
    if(metadataMiB) options.metadataBytes=metadataMiB<<20;
    options.streaming = catalogueOnly || streamingPack;
    options.preloadImpactFrames = streamingPack;
    if (catalogueOnly) options.cpu.headBytes = 0;
    const auto before = iee::core::capture_process_resource_snapshot();
    const bool loaded = iee::effect_animation_x4::prepare(std::filesystem::path(argv[first]), options);
    if (!loaded || !iee::effect_animation_x4::ready()) {
      std::cerr << "external effect runtime pack rejected\n";
      return 1;
    }
    std::cout << "external effect runtime pack prepared and ready\n";
    const auto warm = iee::effect_animation_x4::cpu_cache_stats();
    std::size_t cold = 0;
    if (argc == first + 2) {
      std::ifstream contracts(argv[first + 1]);
      std::string line;
      std::size_t checked = 0;
      if (!contracts) return 1;
      while (std::getline(contracts, line)) {
        if (line.empty()) continue;
        std::istringstream row(line);
        std::string name;
        int slot = -1, width = 0, height = 0, phase = -1;
        if (!(row >> name >> slot >> width >> height >> phase) || name.size() > 8) return 1;
        int sequence = 0, expectedNative = slot * 2, expectedTarget = phase;
        row >> std::ws;
        if (!row.eof() && !(row >> sequence >> expectedNative >> expectedTarget)) return 1;
        int once = 0;
        row >> std::ws;
        if (!row.eof() && (!(row >> once) || (once != 0 && once != 1))) return 1;
        if (sequence < 0 || expectedNative < 0 || expectedTarget < 0) return 1;
        std::array<char, 8> ref{};
        std::copy(name.begin(), name.end(), ref.begin());
        iee::effect_animation_x4::FrameHandle native{}, target{};
        iee::effect_animation_x4::TimelineInfo timing{};
        if (!iee::effect_animation_x4::contains_resource(ref) ||
            !iee::effect_animation_x4::timeline_info(ref, sequence, timing, once != 0) ||
            !timing.enabled || timing.targetFpsNumerator != 30 || timing.targetFpsDenominator != 1 ||
            !iee::effect_animation_x4::resolve_frame(ref, sequence, slot, width, height, native, once != 0) ||
            !iee::effect_animation_x4::resolve_timeline_frame(ref, sequence, phase, width, height, target, once != 0) ||
            target.frameIndex != static_cast<std::size_t>(expectedTarget) ||
            native.frameIndex != static_cast<std::size_t>(expectedNative)) {
          std::cerr << "external effect contract failed: " << line << '\n';
          return 1;
        }
        using namespace iee::effect_animation_x4;
        using State = iee::core::EffectFrameCache::State;
        if (streamingPack && cold < 12 && cpu_frame_state(target) == State::Absent) {
          constexpr std::uintptr_t owner = 0x4321;
          begin_occurrence(owner);
          prefetch_window(owner, ref, sequence, static_cast<std::uint32_t>(phase), once != 0, true);
          const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(3);
          while (cpu_frame_state(target) != State::Ready && std::chrono::steady_clock::now() < deadline)
            std::this_thread::sleep_for(std::chrono::milliseconds(2));
          if (cpu_frame_state(target) != State::Ready) return 1;
          end_occurrence(owner);
          ++cold;
        }
        ++checked;
      }
      if (!checked) return 1;
      std::cout << "external native-slot/30fps phase contracts checked: " << checked << '\n';
    }
    if (streamingPack) {
      const auto memory = iee::core::capture_process_resource_snapshot();
      const auto stats = iee::effect_animation_x4::cpu_cache_stats();
      if (!warm.reads || stats.failures || stats.peakBytes > options.cpu.bytes ||
          warm.headBytes - warm.pinnedBytes > options.cpu.headBytes) return 1;
      std::cout << "streaming reads=" << stats.reads << " warmReads=" << warm.reads << " coldChecks=" << cold
                << " peakBytes=" << stats.peakBytes << " headBytes=" << stats.headBytes
                << " failures=" << stats.failures << " privateBefore=" << before.privateBytes
                << " privateAfter=" << memory.privateBytes << " workingSetAfter=" << memory.workingSetBytes
                << " peakWorkingSet=" << memory.peakWorkingSetBytes << '\n';
    }
    if (catalogueOnly && iee::effect_animation_x4::cpu_cache_stats().reads != 0) return 1;
    if (catalogueOnly) std::cout << "catalogue-only: zero RGBA reads\n";
    iee::effect_animation_x4::release();
    return 0;
  }
  const auto root = std::filesystem::temp_directory_path() /
                    "iee-effect-animation-x4-registry-test";
  std::error_code error;
  std::filesystem::remove_all(root, error);
  if (!write_fixture(root)) {
    std::cerr << "could not write effect registry fixture\n";
    return 1;
  }

  const bool loaded = iee::effect_animation_x4::prepare(root);
  iee::effect_animation_x4::FrameHandle frame{};
  const bool resolved = loaded && iee::effect_animation_x4::ready() &&
                        iee::effect_animation_x4::contains_resource(kResref) &&
                        iee::effect_animation_x4::resolve_frame(kResref, 0, 5, 64, 64, frame);
  constexpr std::array<char, 8> mixed{{'s', 'P', 'm', 'a', 'g', 'M', 'i', 's'}};
  const bool mixedResolved = iee::effect_animation_x4::contains_resource(mixed) &&
      iee::effect_animation_x4::resolve_frame(mixed, 0, 5, 64, 64, frame);
  const bool diagnosticGates =
      iee::effect_animation_x4::mark_diagnostic_stage_once(kResref, 1) &&
      !iee::effect_animation_x4::mark_diagnostic_stage_once(mixed, 1) &&
      iee::effect_animation_x4::mark_geometry_observation_once(kResref, 0, 5) &&
      !iee::effect_animation_x4::mark_geometry_observation_once(mixed, 0, 5);
  const bool rejectedDimensions =
      !iee::effect_animation_x4::resolve_frame(kResref, 0, 5, 32, 64, frame);
  const bool rejectedFrame =
      !iee::effect_animation_x4::resolve_frame(kResref, 0, 6, 64, 64, frame);
  iee::effect_animation_x4::release();
  std::filesystem::remove_all(root, error);
  const bool timelineWritten = write_fixture(root, true);
  iee::effect_animation_x4::TimelineInfo timing{};
  const bool timelineLoaded = timelineWritten && iee::effect_animation_x4::prepare(root) &&
                              iee::effect_animation_x4::timeline_info(mixed, 0, timing) &&
                              timing.enabled && timing.nativeFpsNumerator == 15 &&
                              timing.targetFpsNumerator == 30 && timing.phaseCount == 12 &&
                              iee::effect_animation_x4::resolve_timeline_frame(
                                  mixed, 0, 11, 64, 64, frame);
  iee::effect_animation_x4::release();
  std::filesystem::remove_all(root, error);
  const bool profileWritten = write_fixture(root, true, true);
  const bool profileLoaded = profileWritten && iee::effect_animation_x4::prepare(root);
  const bool profileResolved = profileLoaded &&
      iee::effect_animation_x4::resolve_timeline_frame(mixed, 0, 0, 64, 64, frame, true) && frame.frameIndex == 11 &&
      iee::effect_animation_x4::resolve_frame(mixed, 0, 5, 64, 64, frame, true) && frame.frameIndex == 1 &&
      iee::effect_animation_x4::resolve_timeline_frame(mixed, 0, 0, 64, 64, frame) && frame.frameIndex == 0;
  iee::effect_animation_x4::release();
  std::filesystem::remove_all(root, error);
  const bool malformedWritten = write_fixture(root, true, true);
  bool malformedRejected = false;
  if (malformedWritten) {
    std::fstream bad(root / "EffectAnimations-X4.registry", std::ios::binary | std::ios::in | std::ios::out);
    bad.seekp(-4, std::ios::end);
    const std::uint32_t invalidBacking = 99;
    bad.write(reinterpret_cast<const char*>(&invalidBacking), sizeof(invalidBacking));
    bad.close();
    malformedRejected = !iee::effect_animation_x4::prepare(root) && !iee::effect_animation_x4::ready();
  }
  iee::effect_animation_x4::release();
  std::filesystem::remove_all(root, error);
  using iee::core::effect_once_profile;
  const bool ownerRouting = effect_once_profile(8, 0, 0, 1) &&
      !effect_once_profile(9, 0, 0, 1) && !effect_once_profile(73, 1, 0, 1) &&
      effect_once_profile(9, 1, 2, 1) && !effect_once_profile(9, 1, 2, 2) &&
      effect_once_profile(9, 1, 2, 3);
  const bool streaming = streaming_contracts(root);
  iee::effect_animation_x4::release();
  const bool storage = storage_contracts(root);
  iee::effect_animation_x4::release();
  const bool crops = crop_rectangles(root);
  const bool tiles = tile_rectangles(root);
  std::filesystem::remove_all(root, error);
  if (!tiles || !crops || !storage || !streaming || !resolved || !mixedResolved || !diagnosticGates || !rejectedDimensions || !rejectedFrame ||
      !timelineLoaded || !profileResolved || !ownerRouting || !malformedRejected) {
    std::cerr << "effect registry resolution contract failed\n";
    return 1;
  }
  return 0;
}
