#pragma once

#include <filesystem>
#include <memory>
#include <string_view>

namespace iee::biglogo {
struct ReplacementUpload {
  int width{};
  int height{};
  int byteCount{};
  const void* data{};
  std::shared_ptr<const void> backing;
};

// Prepares the selected x2/x4 atlases. Deferred x4 pages can be requested
// before the native decode and are held through their GL upload.
// Each missing or invalid asset leaves only that original game upload untouched.
bool prepare(const std::filesystem::path& assetsDirectory, int scale, bool includeBigLogo,
             bool includeMainMenu, bool includeSelector = false,
             bool includeGameplayMenus = false, bool deferGameplayAtlases = false) noexcept;
void request(std::string_view resref) noexcept;
void release() noexcept;

// Matches registered PVRZ pages by dimensions, DXT5 payload size, and fingerprint.
// The original upload remains the fallback for every mismatch.
bool try_replacement(unsigned target, int level, unsigned internalFormat, int width, int height,
                     int byteCount, const void* originalData,
                     ReplacementUpload& out) noexcept;
}  // namespace iee::biglogo
