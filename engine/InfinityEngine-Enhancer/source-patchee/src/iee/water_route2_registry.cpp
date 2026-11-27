#include "water_route2_registry.h"

#include <windows.h>
#include <bcrypt.h>

#include <algorithm>
#include <fstream>
#include <map>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string>
#include <system_error>
#include <vector>

#include "iee/core/logger.h"
#include "iee/water_route2_registry.generated.h"

// The exported reference keeps the registry fingerprint in the PE even with
// whole-program optimization; installers inspect it without loading the DLL.
extern "C" __declspec(dllexport) const char* IEE_WaterRegistryBuildContract() noexcept {
  return iee::water_route2::generated::kRegistryBuildContract;
}

namespace iee::water_route2 {
namespace {
struct ValidatedRegistry {
  std::vector<const RegistryEntry*> entries;
  RegistryMode mode{};
};

std::atomic<std::shared_ptr<const ValidatedRegistry>> g_registry;

bool file_sha256(const std::filesystem::path& path, Sha256& digest) noexcept {
  BCRYPT_ALG_HANDLE algorithm = nullptr;
  BCRYPT_HASH_HANDLE hash = nullptr;
  try {
    if (BCryptOpenAlgorithmProvider(&algorithm, BCRYPT_SHA256_ALGORITHM, nullptr, 0) < 0)
      return false;
    DWORD objectBytes = 0;
    DWORD copied = 0;
    DWORD digestBytes = 0;
    if (BCryptGetProperty(algorithm, BCRYPT_OBJECT_LENGTH,
                          reinterpret_cast<PUCHAR>(&objectBytes), sizeof(objectBytes),
                          &copied, 0) < 0 ||
        BCryptGetProperty(algorithm, BCRYPT_HASH_LENGTH,
                          reinterpret_cast<PUCHAR>(&digestBytes), sizeof(digestBytes),
                          &copied, 0) < 0 || digestBytes != digest.size()) {
      BCryptCloseAlgorithmProvider(algorithm, 0);
      return false;
    }
    std::vector<UCHAR> object(objectBytes);
    if (BCryptCreateHash(algorithm, &hash, object.data(), objectBytes, nullptr, 0, 0) < 0) {
      BCryptCloseAlgorithmProvider(algorithm, 0);
      return false;
    }
    std::ifstream stream(path, std::ios::binary);
    if (!stream) throw std::runtime_error("open");
    std::vector<char> buffer(1024 * 1024);
    while (stream) {
      stream.read(buffer.data(), static_cast<std::streamsize>(buffer.size()));
      const auto count = stream.gcount();
      if (count > 0 && BCryptHashData(
              hash, reinterpret_cast<PUCHAR>(buffer.data()),
              static_cast<ULONG>(count), 0) < 0) throw std::runtime_error("hash");
    }
    if (!stream.eof() || BCryptFinishHash(
            hash, reinterpret_cast<PUCHAR>(digest.data()),
            static_cast<ULONG>(digest.size()), 0) < 0) throw std::runtime_error("finish");
    BCryptDestroyHash(hash);
    BCryptCloseAlgorithmProvider(algorithm, 0);
    return true;
  } catch (...) {
    if (hash) BCryptDestroyHash(hash);
    if (algorithm) BCryptCloseAlgorithmProvider(algorithm, 0);
    return false;
  }
}

// Cache the observed digest for this preparation only. Every registry entry
// still compares its own expected size and digest independently.
class StartupFileHashes {
 public:
  bool matches(const std::filesystem::path& path, const Sha256& expected) noexcept {
    try {
      auto [it, inserted] = hashes_.try_emplace(path);
      if (inserted) {
        Sha256 digest{};
        if (file_sha256(path, digest)) it->second = digest;
      }
      return it->second && *it->second == expected;
    } catch (...) {
      return false;
    }
  }

 private:
  std::map<std::filesystem::path, std::optional<Sha256>> hashes_;
};

std::filesystem::path evidence_path(const std::filesystem::path& root,
                                    const RegistryFileEvidence& evidence) {
  const auto extension = evidence.kind == RegistryFileKind::BaseTis ||
                                 evidence.kind == RegistryFileKind::OverlayTis
                             ? ".TIS" : ".PVRZ";
  return root / (std::string(resref_view(evidence.resref)) + extension);
}

bool validate_file(const std::filesystem::path& root,
                   const RegistryFileEvidence& evidence, StartupFileHashes& hashes) noexcept {
  try {
    const auto path = evidence_path(root, evidence);
    std::error_code error;
    const auto bytes = std::filesystem::file_size(path, error);
    if (error || bytes != evidence.bytes) return false;
    return hashes.matches(path, evidence.sha256);
  } catch (...) {
    return false;
  }
}

bool validate_entry(const std::filesystem::path& root,
                    const RegistryEntry& entry, StartupFileHashes& hashes) noexcept {
  if (!entry.secondaryArtTiles.empty()) {
    if (entry.allowStockWedWhenOverrideAbsent || entry.secondaryArtSourceAlpha == 0 ||
        entry.secondaryArtSourceAlpha > 255 || entry.secondaryArtTargetAlpha == 0 ||
        entry.secondaryArtTargetAlpha > 255 ||
        !std::is_sorted(entry.secondaryArtTiles.begin(), entry.secondaryArtTiles.end()) ||
        std::adjacent_find(entry.secondaryArtTiles.begin(), entry.secondaryArtTiles.end()) !=
            entry.secondaryArtTiles.end() || entry.secondaryArtTiles.back() >= entry.baseTileCount)
      return false;
  } else if (entry.secondaryArtSourceAlpha || entry.secondaryArtTargetAlpha) return false;
  if (entry.slotCount < 2 || entry.slotCount > entry.slots.size() ||
      entry.overlaySlot == 0 || entry.overlaySlot >= entry.slotCount ||
      entry.fileStart > generated::kFiles.size() ||
      entry.fileCount > generated::kFiles.size() - entry.fileStart ||
      !(entry.approvedStrength >= 0.0f && entry.approvedStrength <= 1.0f)) return false;
  const bool hasTemporal = entry.temporalFrameCount != 0 || entry.temporalSourceFps != 0.0f ||
                           entry.temporalTargetFps != 0.0f ||
                           entry.temporalAtlasColumns != 0 ||
                           entry.temporalAtlasStridePixels != 0 ||
                           entry.temporalAtlasPaddingPixels != 0;
  if (hasTemporal &&
      (entry.temporalFrameCount != entry.overlayTileCount ||
       entry.temporalFrameCount < 2 || entry.temporalSourceFps <= 0.0f ||
       entry.temporalTargetFps < entry.temporalSourceFps ||
       entry.temporalAtlasColumns == 0 ||
       entry.temporalAtlasStridePixels <= entry.temporalAtlasPaddingPixels * 2 ||
       entry.temporalAtlasStridePixels - entry.temporalAtlasPaddingPixels * 2 !=
           entry.tileDimension)) return false;
  const auto wedOverride = root / (std::string(resref_view(entry.wed)) + ".WED");
  std::error_code error;
  const bool hasWedOverride = std::filesystem::is_regular_file(wedOverride, error);
  const bool wedOverrideAbsent = error == std::errc::no_such_file_or_directory;
  if ((error && !wedOverrideAbsent) ||
      (!hasWedOverride && !entry.allowStockWedWhenOverrideAbsent)) return false;
  if (hasWedOverride && !hashes.matches(wedOverride, entry.wedSha256)) return false;
  bool overlayPagePresent = false;
  for (std::uint32_t index = 0; index < entry.fileCount; ++index) {
    const auto& evidence = generated::kFiles[entry.fileStart + index];
    if (!validate_file(root, evidence, hashes)) return false;
    overlayPagePresent |= evidence.kind == RegistryFileKind::OverlayPvrz;
  }
  return overlayPagePresent;
}

bool page_matches(const Query& query, const RegistryEntry& entry) noexcept {
  unsigned matches = 0;
  for (std::uint32_t index = 0; index < entry.fileCount; ++index) {
    const auto& evidence = generated::kFiles[entry.fileStart + index];
    if (evidence.kind == RegistryFileKind::OverlayPvrz &&
        query.page == resref_view(evidence.resref) &&
        query.pageWidth == evidence.width && query.pageHeight == evidence.height) ++matches;
  }
  return matches == 1;
}
}  // namespace

bool prepare(const std::filesystem::path& overrideRoot, RegistryMode mode) noexcept {
  try {
    auto validated = std::make_shared<ValidatedRegistry>();
    validated->mode = mode;
    StartupFileHashes hashes;
    for (const auto& entry : generated::kEntries) {
      if (mode == RegistryMode::Ar3000ArtOnly &&
          (resref_view(entry.wed) != "AR3000" || entry.secondaryArtTiles.empty())) continue;
      if (validate_entry(overrideRoot, entry, hashes)) {
        validated->entries.push_back(&entry);
      } else {
        LOG_WARN("WATER_ROUTE2 registry rejected wed={} overlay={} slot={}",
                 resref_view(entry.wed), resref_view(entry.overlayTis), entry.overlaySlot);
      }
    }
    g_registry.store(validated, std::memory_order_release);
    if (mode == RegistryMode::Ar3000ArtOnly) {
      LOG_INFO("WATER_ART_OPACITY AR3000 standalone validated={}", validated->entries.size());
    } else {
      LOG_INFO("WATER_ROUTE2 registry version={} validated={}/{}",
               generated::kRegistryVersion, validated->entries.size(), generated::kEntries.size());
    }
    return !validated->entries.empty();
  } catch (...) {
    release();
    return false;
  }
}

std::optional<Match> match(const Query& query) noexcept {
  const auto registry = g_registry.load(std::memory_order_acquire);
  if (!registry || registry->mode != RegistryMode::FullRoute2) return std::nullopt;
  const RegistryEntry* matched = nullptr;
  for (const auto* entry : registry->entries) {
    if (!identity_matches(query, *entry) || !page_matches(query, *entry)) continue;
    if (matched) return std::nullopt;
    matched = entry;
  }
  if (!matched) return std::nullopt;
  return Match{matched->approvedStrength,
               matched->materialId,
               generated::kRegistryVersion,
               matched->temporalFrameCount,
               matched->temporalSourceFps,
               matched->temporalTargetFps,
               matched->temporalAtlasColumns,
               matched->temporalAtlasStridePixels,
               matched->temporalAtlasPaddingPixels,
               matched->wed,
               matched->overlayTis != matched->slots[matched->overlaySlot]};
}

bool has_overlay_page(std::string_view wed, std::uint32_t width, std::uint32_t height) noexcept {
  const auto registry = g_registry.load(std::memory_order_acquire);
  if (!registry || registry->mode != RegistryMode::FullRoute2) return false;
  for (const auto* entry : registry->entries) {
    if (resref_view(entry->wed) != wed) continue;
    for (std::uint32_t index = 0; index < entry->fileCount; ++index) {
      const auto& evidence = generated::kFiles[entry->fileStart + index];
      if (evidence.kind == RegistryFileKind::OverlayPvrz && evidence.width == width &&
          evidence.height == height) return true;
    }
  }
  return false;
}

std::uint32_t approved_material(std::string_view wed, std::span<const std::string_view> slots,
                                std::uint32_t slot) noexcept {
  const auto registry = g_registry.load(std::memory_order_acquire);
  if (!registry || registry->mode != RegistryMode::FullRoute2) return 0;
  std::uint32_t material = 0;
  for (const auto* entry : registry->entries) {
    if (!approved_material_identity(*entry, wed, slots, slot)) continue;
    if (material && material != entry->materialId) return 0;
    material = entry->materialId;
  }
  return material;
}

std::uint32_t version() noexcept { return generated::kRegistryVersion; }

bool has_validated_area(std::string_view wed, bool rainOnly) noexcept {
  const auto registry = g_registry.load(std::memory_order_acquire);
  if (!registry || registry->mode != RegistryMode::FullRoute2) return false;
  if (!rainOnly) {
    return std::any_of(registry->entries.begin(), registry->entries.end(),
                       [wed](const auto* entry) { return resref_view(entry->wed) == wed; });
  }
  const auto wetForArea = [wed](const RegistryEntry& entry) {
    return resref_view(entry.wed) == wed && entry.overlaySlot < entry.slots.size() &&
           entry.overlayTis != entry.slots[entry.overlaySlot];
  };
  // A multi-overlay WED needs every manifested rain identity, including slots
  // that have not yet been drawn and could appear later in the map view.
  const auto expected = std::count_if(generated::kEntries.begin(), generated::kEntries.end(), wetForArea);
  return expected != 0 &&
         expected == std::count_if(registry->entries.begin(), registry->entries.end(),
                                   [&](const auto* entry) { return wetForArea(*entry); });
}

const RegistryEntry* secondary_art_entry(std::string_view wed) noexcept {
  const auto registry = g_registry.load(std::memory_order_acquire);
  if (!registry) return nullptr;
  return select_secondary_art_entry(wed, registry->entries);
}

void release() noexcept { g_registry.store({}, std::memory_order_release); }
}  // namespace iee::water_route2
