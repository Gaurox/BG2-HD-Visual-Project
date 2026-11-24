#pragma once

#include <cstddef>

namespace iee::core {

// The engine owns both buffers. Success requires exactly one complete zlib
// stream and the original PVRZ's declared size. On failure the output is
// unspecified and the caller must run native zlib with its original arguments.
[[nodiscard]] bool try_pvr_libdeflate(const void* source, std::size_t sourceSize,
                                      void* destination, std::size_t decodedSize) noexcept;

}  // namespace iee::core
