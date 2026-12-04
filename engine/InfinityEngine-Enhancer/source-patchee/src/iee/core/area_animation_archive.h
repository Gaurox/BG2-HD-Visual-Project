#pragma once

#include "iee/core/rgba_tile_decode.h"

#include <algorithm>
#include <array>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <memory>
#include <stdexcept>
#include <string_view>
#include <utility>
#include <vector>
#include <zlib.h>

namespace iee::core {

// The same frame table can address stored ZIP members or a contiguous area pack.
// Expansion reuses the RGBA buffer with either layout.
class AreaAnimationArchive {
 public:
  AreaAnimationArchive(const std::filesystem::path& directory,
                       const std::filesystem::path& index,
                       std::span<const std::byte> registry,
                       bool allowGrouped = true) {
    const auto registryCrc = crc(registry);
    if (allowGrouped) {
      auto grouped = index;
      grouped.replace_extension(".grouped");
      if (open_grouped(grouped, registryCrc)) return;
    }
    index_.open(index, std::ios::binary | std::ios::ate);
    archive_.open(directory / "AreaAnimations-X4.zip", std::ios::binary | std::ios::ate);
    std::array<unsigned char, kHeaderBytes> header{};
    const auto indexEnd = index_.tellg();
    const auto archiveEnd = archive_.tellg();
    if (indexEnd < static_cast<std::streamoff>(kHeaderBytes) ||
        archiveEnd < 0 || !index_.seekg(0) ||
        !read_bytes(index_, header.data(), header.size()) ||
        std::string_view(reinterpret_cast<const char*>(header.data()), 8) != "AAX4RUN1" ||
        number(header.data() + 8, 8) != static_cast<std::uint64_t>(archiveEnd) ||
        number(header.data() + 16, 4) != registryCrc) {
      throw std::runtime_error("invalid area-animation archive or registry binding");
    }
    archiveBytes_ = static_cast<std::uint64_t>(archiveEnd);
    frameCount_ = static_cast<std::uint32_t>(number(header.data() + 20, 4));
    if (static_cast<std::uint64_t>(indexEnd) != kHeaderBytes + kRowBytes * frameCount_) {
      throw std::runtime_error("invalid area-animation archive index size");
    }
  }

  bool read(unsigned width, unsigned height, std::span<std::byte> pixels) {
    if (nextFrame_ >= frameCount_ || !read_frame(nextFrame_, width, height, pixels))
      return false;
    ++nextFrame_;
    return true;
  }

  bool read_frame(std::uint32_t ordinal, unsigned width, unsigned height,
                  std::span<std::byte> pixels) {
    if (ordinal >= frameCount_) return false;
    std::array<unsigned char, kRowBytes> row{};
    const auto rowOffset = kHeaderBytes + kRowBytes * ordinal;
    if (grouped()) {
      std::memcpy(row.data(), groupedRows_.data() + kRowBytes * ordinal, row.size());
    } else {
      if (ordinal != indexCursor_) {
        index_.clear();
        if (!index_.seekg(static_cast<std::streamoff>(rowOffset))) return false;
      }
      if (!read_bytes(index_, row.data(), row.size())) {
        indexCursor_ = frameCount_;
        return false;
      }
      indexCursor_ = ordinal + 1;
    }
    const auto value = [&](unsigned offset) {
      return static_cast<std::uint32_t>(number(row.data() + offset, 4));
    };
    const RgbaTileRectangle rect{value(0), value(4), value(8), value(12), value(16), value(20)};
    const auto pixelOffset = number(row.data() + 24, 8);
    const auto maskOffset = number(row.data() + 32, 8);
    const auto packedBytes = value(40);
    const auto edge = value(52);
    if (rect.width != width || rect.height != height ||
        rect.x > width || rect.y > height || rect.w > width - rect.x || rect.h > height - rect.y ||
        (!rect.w != !rect.h) || (!rect.w && (rect.x || rect.y || edge)) ||
        (edge && (edge < 4 || edge > 64 || (edge & (edge - 1)))) ||
        packedBytes > pixels.size() || packedBytes % 4) return false;
    const auto denseBytes = std::uint64_t{rect.w} * rect.h * 4;
    if ((!edge && packedBytes != denseBytes) ||
        (edge && (!packedBytes || packedBytes > denseBytes))) return false;
    const auto bits = edge ? ((std::uint64_t{rect.w} + edge - 1) / edge) *
                             ((std::uint64_t{rect.h} + edge - 1) / edge) : 0;
    const auto maskBytes = static_cast<std::size_t>((bits + 7) / 8);
    if (maskOffset > archiveBytes_ || maskBytes > archiveBytes_ - maskOffset ||
        pixelOffset > archiveBytes_ || packedBytes > archiveBytes_ - pixelOffset) return false;
    if (grouped() && ((maskBytes && maskOffset < groupedPayloadOffset_) ||
                      (packedBytes && pixelOffset < groupedPayloadOffset_))) return false;
    bitmap_.resize(maskBytes);
    if (!read_at(maskOffset, bitmap_.data(), maskBytes) ||
        !read_at(pixelOffset, pixels.data(), packedBytes) ||
        crc(pixels.first(packedBytes)) != value(44) ||
        crc(std::as_bytes(std::span(bitmap_))) != value(48) ||
        !expand_rgba_tiles(rect, edge, bitmap_, packedBytes, pixels)) return false;
    bytesRead_ += maskBytes + packedBytes;
    return true;
  }

  bool finished() const { return nextFrame_ == frameCount_; }
  std::uint32_t frame_count() const { return frameCount_; }
  std::uint64_t bytes_read() const { return bytesRead_; }
  std::size_t bitmap_capacity() const { return bitmap_.capacity(); }
  bool grouped() const { return !groupedRows_.empty(); }

 private:
  static constexpr std::uint64_t kHeaderBytes = 24;
  static constexpr std::uint64_t kRowBytes = 56;
  static constexpr std::uint64_t kMaxGroupedBytes = 128ull << 20;
  static constexpr std::size_t kGroupedReadBytes = 1u << 20;

  bool open_grouped(const std::filesystem::path& path, std::uint32_t registryCrc) {
    std::ifstream file(path, std::ios::binary | std::ios::ate);
    const auto end = file.tellg();
    if (end < static_cast<std::streamoff>(kHeaderBytes) ||
        end > static_cast<std::streamoff>(kMaxGroupedBytes)) return false;
    const auto size = static_cast<std::uint64_t>(end);
    std::array<unsigned char, kHeaderBytes> header{};
    if (!file.seekg(0) || !read_bytes(file, header.data(), header.size())) return false;
    const auto count = static_cast<std::uint32_t>(number(header.data() + 20, 4));
    const auto payloadOffset = kHeaderBytes + kRowBytes * count;
    if (std::string_view(reinterpret_cast<const char*>(header.data()), 8) != "AAX4GRP1" ||
        number(header.data() + 8, 8) != size || number(header.data() + 16, 4) != registryCrc ||
        !count || payloadOffset > size) return false;
    std::vector<unsigned char> rows(static_cast<std::size_t>(payloadOffset - kHeaderBytes));
    if (!read_bytes(file, rows.data(), rows.size())) return false;
    groupedReadBuffer_ = std::make_unique_for_overwrite<unsigned char[]>(kGroupedReadBytes);
    groupedRows_ = std::move(rows);
    archive_ = std::move(file);
    archiveBytes_ = size;
    frameCount_ = count;
    groupedPayloadOffset_ = payloadOffset;
    groupedReadOffset_ = payloadOffset;
    return true;
  }

  bool read_grouped_at(std::uint64_t offset, void* data, std::size_t bytes) {
    auto* out = static_cast<unsigned char*>(data);
    while (bytes) {
      if (offset < groupedReadOffset_ || offset - groupedReadOffset_ >= groupedReadSize_) {
        const auto block = (offset - groupedPayloadOffset_) / kGroupedReadBytes;
        const auto start = groupedPayloadOffset_ + block * kGroupedReadBytes;
        const auto next = groupedReadOffset_ + groupedReadSize_;
        groupedReadSize_ = 0;
        if (start != next || !archive_) {
          archive_.clear();
          if (!archive_.seekg(static_cast<std::streamoff>(start))) return false;
        }
        const auto size = static_cast<std::size_t>(
            std::min<std::uint64_t>(kGroupedReadBytes, archiveBytes_ - start));
        if (!read_bytes(archive_, groupedReadBuffer_.get(), size)) return false;
        groupedReadOffset_ = start;
        groupedReadSize_ = size;
      }
      const auto inBlock = static_cast<std::size_t>(offset - groupedReadOffset_);
      const auto count = std::min(bytes, groupedReadSize_ - inBlock);
      std::memcpy(out, groupedReadBuffer_.get() + inBlock, count);
      offset += count;
      out += count;
      bytes -= count;
    }
    return true;
  }
  static std::uint32_t crc(std::span<const std::byte> bytes) {
    return crc32_z(0, reinterpret_cast<const unsigned char*>(bytes.data()), bytes.size());
  }

  static std::uint64_t number(const unsigned char* data, unsigned size) {
    std::uint64_t value = 0;
    for (unsigned i = 0; i < size; ++i) value |= std::uint64_t{data[i]} << (8 * i);
    return value;
  }

  static bool read_bytes(std::ifstream& input, void* data, std::size_t bytes) {
    return static_cast<bool>(input.read(reinterpret_cast<char*>(data),
                                        static_cast<std::streamsize>(bytes)));
  }

  bool read_at(std::uint64_t offset, void* data, std::size_t bytes) {
    if (!bytes) return true;
    if (grouped()) return read_grouped_at(offset, data, bytes);
    archive_.clear();
    return archive_.seekg(static_cast<std::streamoff>(offset)) &&
           read_bytes(archive_, data, bytes);
  }

  std::ifstream index_, archive_;
  std::vector<unsigned char> groupedRows_;
  std::unique_ptr<unsigned char[]> groupedReadBuffer_;
  std::uint64_t groupedPayloadOffset_{}, groupedReadOffset_{};
  std::size_t groupedReadSize_{};
  std::uint64_t archiveBytes_{}, bytesRead_{};
  std::uint32_t frameCount_{}, nextFrame_{}, indexCursor_{};
  std::vector<unsigned char> bitmap_;
};

}  // namespace iee::core
