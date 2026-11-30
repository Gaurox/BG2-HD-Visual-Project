#include "parasite_video.h"

#include <mfapi.h>
#include <mferror.h>
#include <mfidl.h>
#include <mfreadwrite.h>
#include <wrl/client.h>

#include <algorithm>
#include <utility>

#include "iee/core/logger.h"

namespace iee::bridge::detail {
namespace {

using Microsoft::WRL::ComPtr;
constexpr DWORD kVideo = static_cast<DWORD>(MF_SOURCE_READER_FIRST_VIDEO_STREAM);
constexpr std::int64_t kTicksPerSecond = 10'000'000;
constexpr int kFps = 24;
constexpr std::uint64_t kLookAhead = 2;

HRESULT open_rgb32(const std::filesystem::path& path, ComPtr<IMFSourceReader>& reader,
                   UINT32& width, UINT32& height, LONG& stride) {
  ComPtr<IMFAttributes> attrs;
  HRESULT result = MFCreateAttributes(&attrs, 1);
  if (SUCCEEDED(result)) result = attrs->SetUINT32(MF_SOURCE_READER_ENABLE_VIDEO_PROCESSING, TRUE);
  if (SUCCEEDED(result)) result = MFCreateSourceReaderFromURL(path.c_str(), attrs.Get(), &reader);
  ComPtr<IMFMediaType> type;
  if (SUCCEEDED(result)) result = MFCreateMediaType(&type);
  if (SUCCEEDED(result)) result = type->SetGUID(MF_MT_MAJOR_TYPE, MFMediaType_Video);
  if (SUCCEEDED(result)) result = type->SetGUID(MF_MT_SUBTYPE, MFVideoFormat_RGB32);
  if (SUCCEEDED(result)) result = reader->SetCurrentMediaType(kVideo, nullptr, type.Get());
  if (SUCCEEDED(result)) result = reader->GetCurrentMediaType(kVideo, type.ReleaseAndGetAddressOf());
  if (SUCCEEDED(result)) result = MFGetAttributeSize(type.Get(), MF_MT_FRAME_SIZE, &width, &height);
  if (SUCCEEDED(result)) {
    UINT32 bits{};
    stride = SUCCEEDED(type->GetUINT32(MF_MT_DEFAULT_STRIDE, &bits))
                 ? static_cast<LONG>(bits) : static_cast<LONG>(width * 4);
  }
  return result;
}

HRESULT read_rgb32_frame(IMFSourceReader& reader, int target, UINT32 width, UINT32 height,
                         LONG stride, std::vector<std::uint8_t>& pixels) {
  ComPtr<IMFSample> sample;
  for (;;) {
    LONGLONG timestamp{};
    DWORD flags{};
    const auto result = reader.ReadSample(kVideo, 0, nullptr, &flags, &timestamp, &sample);
    if (FAILED(result)) return result;
    if (flags & MF_SOURCE_READERF_ERROR) return E_FAIL;
    if (flags & MF_SOURCE_READERF_ENDOFSTREAM) return MF_E_END_OF_STREAM;
    if (!sample) continue;
    const auto index = (timestamp * kFps + kTicksPerSecond / 2) / kTicksPerSecond;
    if (index == target) break;
    if (index > target) return E_UNEXPECTED;
    sample.Reset();
  }

  ComPtr<IMFMediaBuffer> buffer;
  auto result = sample->ConvertToContiguousBuffer(&buffer);
  if (FAILED(result)) return result;
  const auto rowBytes = static_cast<std::size_t>(width) * 4;
  const auto pitch = static_cast<std::size_t>(stride >= 0 ? stride : -static_cast<std::int64_t>(stride));
  if (pitch < rowBytes) return E_UNEXPECTED;
  pixels.resize(rowBytes * height);
  BYTE* data{};
  DWORD length{};
  result = buffer->Lock(&data, nullptr, &length);
  if (FAILED(result)) return result;
  if (length < pitch * (height - 1) + rowBytes) {
    buffer->Unlock();
    return E_UNEXPECTED;
  }
  for (UINT32 row = 0; row < height; ++row) {
    const auto offset = (stride >= 0 ? row : height - 1 - row) * pitch;
    std::copy_n(data + offset, rowBytes, pixels.data() + row * rowBytes);
  }
  return buffer->Unlock();
}

}  // namespace

bool ParasiteVideo::start(std::filesystem::path path, int width, int height, int frameCount, bool loop) {
  path_ = std::move(path);
  width_ = width;
  height_ = height;
  frameCount_ = frameCount;
  loop_ = loop;
  return worker_.start(worker_entry, this, this);
}

void ParasiteVideo::set_active(bool active) noexcept {
  std::lock_guard lock(mutex_);
  if (active_ == active) return;
  active_ = active;
  ++generation_;
  wanted_ = 0;
  buffer_ = {};
  failed_ = false;
  wake_.notify_all();
}

std::shared_ptr<const ParasiteVideo::Frame> ParasiteVideo::frame_at(std::uint64_t index, bool& failed) {
  std::lock_guard lock(mutex_);
  failed = failed_;
  if (!active_ || failed_) return {};
  if (index > wanted_) {
    wanted_ = index;
    wake_.notify_one();
  }
  std::shared_ptr<const Frame> result;
  for (const auto& frame : buffer_) {
    if (frame && frame->index <= index && (!result || frame->index > result->index))
      result = frame;
  }
  return result;
}

bool ParasiteVideo::stop() noexcept {
  {
    std::lock_guard lock(mutex_);
    stopping_ = true;
  }
  wake_.notify_all();
  const auto joined = worker_.join();
  if (joined != core::ProcessLifetimeWorker::JoinResult::Joined &&
      joined != core::ProcessLifetimeWorker::JoinResult::NotStarted) return false;
  buffer_ = {};
  active_ = stopping_ = failed_ = false;
  generation_ = wanted_ = 0;
  path_.clear();
  return worker_.release_module_reference();
}

unsigned __stdcall ParasiteVideo::worker_entry(void* context) noexcept {
  auto& video = *static_cast<ParasiteVideo*>(context);
  try {
    video.run();
  } catch (...) {
    std::lock_guard lock(video.mutex_);
    video.failed_ = true;
    LOG_ERROR("AR2806 parasite decoder stopped: {}", video.path_.string());
  }
  return 0;
}

void ParasiteVideo::run() {
  std::uint64_t handled{};
  for (;;) {
    std::unique_lock lock(mutex_);
    wake_.wait(lock, [&] { return stopping_ || (active_ && generation_ != handled); });
    if (stopping_) return;
    handled = generation_;
    lock.unlock();
    const HRESULT com = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    HRESULT result = com;
    if (SUCCEEDED(com)) {
      try {
        result = decode(handled);
      } catch (...) {
        result = E_FAIL;
      }
      CoUninitialize();
    }
    if (FAILED(result)) {
      lock.lock();
      if (generation_ == handled && !stopping_) {
        failed_ = true;
        LOG_WARN("AR2806 parasite H.264 decode failed: {} (HRESULT 0x{:08X})",
                 path_.string(), static_cast<unsigned>(result));
      }
    }
  }
}

HRESULT ParasiteVideo::decode(std::uint64_t generation) {
  ComPtr<IMFSourceReader> reader;
  UINT32 width{}, height{};
  LONG stride{};
  const auto opened = open_rgb32(path_, reader, width, height, stride);
  if (FAILED(opened)) return opened;
  if (width != static_cast<UINT32>(width_) || height != static_cast<UINT32>(height_)) return E_UNEXPECTED;

  const auto count = static_cast<std::uint64_t>(frameCount_);
  for (std::uint64_t next = 0;; ++next) {
    std::unique_lock lock(mutex_);
    wake_.wait(lock, [&] {
      return stopping_ || generation_ != generation ||
             (next <= wanted_ + kLookAhead && (loop_ || next < count));
    });
    if (stopping_ || generation_ != generation) return S_OK;
    const bool seek = wanted_ > next + kFps;
    if (seek) next = wanted_;
    lock.unlock();

    const auto index = static_cast<int>(next % count);
    if (seek || (index == 0 && next != 0)) {
      PROPVARIANT position{};
      position.vt = VT_I8;
      position.hVal.QuadPart = static_cast<LONGLONG>(index) * kTicksPerSecond / kFps;
      const auto result = reader->SetCurrentPosition(GUID_NULL, position);
      if (FAILED(result)) return result;
    }
    auto frame = std::make_shared<Frame>();
    frame->index = next;
    const auto result = read_rgb32_frame(*reader.Get(), index, width, height, stride, frame->pixels);
    if (FAILED(result)) return result;

    lock.lock();
    if (stopping_ || generation_ != generation) return S_OK;
    buffer_[next % buffer_.size()] = std::move(frame);
  }
}

}  // namespace iee::bridge::detail
