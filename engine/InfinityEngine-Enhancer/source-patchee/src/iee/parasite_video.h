#pragma once

#include <array>
#include <condition_variable>
#include <cstdint>
#include <filesystem>
#include <memory>
#include <mutex>
#include <vector>

#include "iee/core/process_lifetime_worker.h"

namespace iee::bridge::detail {

// Each active pose has a bounded buffer. Decoding and seeks stay off the
// render thread, including when a looping parasite comes back into view.
class ParasiteVideo {
 public:
  struct Frame {
    std::uint64_t index{};
    std::vector<std::uint8_t> pixels;
  };

  bool start(std::filesystem::path path, int width, int height, int frameCount, bool loop);
  void set_active(bool active) noexcept;
  std::shared_ptr<const Frame> frame_at(std::uint64_t index, bool& failed);
  bool stop() noexcept;

 private:
  static unsigned __stdcall worker_entry(void* context) noexcept;
  void run();
  HRESULT decode(std::uint64_t generation);

  static constexpr std::size_t kBufferFrames = 4;
  core::ProcessLifetimeWorker worker_;
  std::mutex mutex_;
  std::condition_variable wake_;
  std::filesystem::path path_;
  std::array<std::shared_ptr<const Frame>, kBufferFrames> buffer_{};
  std::uint64_t generation_{};
  std::uint64_t wanted_{};
  int width_{};
  int height_{};
  int frameCount_{};
  bool loop_{};
  bool active_{};
  bool stopping_{};
  bool failed_{};
};

}  // namespace iee::bridge::detail
