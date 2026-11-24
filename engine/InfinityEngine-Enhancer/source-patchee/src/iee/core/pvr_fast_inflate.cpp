#include "pvr_fast_inflate.h"

#include <libdeflate.h>
#include <memory>

namespace iee::core {

bool try_pvr_libdeflate(const void* source, std::size_t sourceSize,
                       void* destination, std::size_t decodedSize) noexcept {
  if (!source || !destination || sourceSize == 0 || decodedSize == 0) return false;
  // Each thread has its own decoder; allocation and CPU dispatch are reused.
  thread_local std::unique_ptr<libdeflate_decompressor, decltype(&libdeflate_free_decompressor)>
      decoder(libdeflate_alloc_decompressor(), &libdeflate_free_decompressor);
  if (!decoder) return false;
  std::size_t bytesRead{};
  return libdeflate_zlib_decompress_ex(decoder.get(), source, sourceSize,
                                      destination, decodedSize, &bytesRead, nullptr) ==
             LIBDEFLATE_SUCCESS &&
         bytesRead == sourceSize;
}

}  // namespace iee::core
