#include <windows.h>
#include <mfapi.h>
#include <mfidl.h>
#include <mfreadwrite.h>
#include <wrl/client.h>
#include <cstdio>
#include <cwchar>
#include <set>
#include <chrono>

using Microsoft::WRL::ComPtr;

void check(HRESULT result) {
    if (FAILED(result)) throw result;
}

int read_frame(IMFSourceReader* reader, bool& eof, DWORD minBytes) {
    LONGLONG timestamp = 0;
    for (;;) {
        DWORD flags = 0;
        ComPtr<IMFSample> sample;
        check(reader->ReadSample(MF_SOURCE_READER_FIRST_VIDEO_STREAM, 0, nullptr,
                                 &flags, &timestamp, &sample));
        eof = (flags & MF_SOURCE_READERF_ENDOFSTREAM) != 0;
        if (eof) return -1;
        if (!sample) continue;
        ComPtr<IMFMediaBuffer> buffer;
        check(sample->ConvertToContiguousBuffer(&buffer));
        DWORD length = 0;
        check(buffer->GetCurrentLength(&length));
        if (length < minBytes) { std::fprintf(stderr, "Short buffer: %lu\n", length); throw E_FAIL; }
        return static_cast<int>((timestamp * 24 + 5000000) / 10000000);
    }
}

void probe(const wchar_t* path, UINT32 width, UINT32 height, int frames) {
    ComPtr<IMFAttributes> attrs;
    check(MFCreateAttributes(&attrs, 1));
    check(attrs->SetUINT32(MF_SOURCE_READER_ENABLE_VIDEO_PROCESSING, TRUE));
    ComPtr<IMFSourceReader> reader;
    check(MFCreateSourceReaderFromURL(path, attrs.Get(), &reader));
    ComPtr<IMFMediaType> type;
    check(MFCreateMediaType(&type));
    check(type->SetGUID(MF_MT_MAJOR_TYPE, MFMediaType_Video));
    check(type->SetGUID(MF_MT_SUBTYPE, MFVideoFormat_NV12));
    check(reader->SetCurrentMediaType(MF_SOURCE_READER_FIRST_VIDEO_STREAM, nullptr, type.Get()));
    ComPtr<IMFMediaType> actual;
    check(reader->GetCurrentMediaType(MF_SOURCE_READER_FIRST_VIDEO_STREAM, &actual));
    UINT32 decodedWidth = 0, decodedHeight = 0;
    check(MFGetAttributeSize(actual.Get(), MF_MT_FRAME_SIZE, &decodedWidth, &decodedHeight));
    if (decodedWidth != width || decodedHeight != height) throw E_FAIL;
    const DWORD minBytes = width * height * 3u / 2u;
    const auto began=std::chrono::steady_clock::now();
    bool eof = false;
    for (int i = 0; i < frames; ++i) {
        const int got = read_frame(reader.Get(), eof, minBytes); if (got != i) { std::fprintf(stderr, "Sequential frame %d gave %d\n", i, got); throw E_FAIL; }
    }
    read_frame(reader.Get(), eof, minBytes);
    if (!eof) { std::fprintf(stderr, "Unexpected frame past the clip\n"); throw E_FAIL; }
    std::printf("Sequential NV12 decode: %.3f seconds for %d frames\n",std::chrono::duration<double>(std::chrono::steady_clock::now()-began).count(),frames);
    const std::set<int> seeks{1, frames / 4, frames / 2, frames * 3 / 4, frames - 1, 23, 24};
    for (const int wanted : seeks) {
        if (wanted >= frames) continue;
        PROPVARIANT position{};
        position.vt = VT_I8;
        position.hVal.QuadPart = (static_cast<LONGLONG>(wanted) * 10000000 + 12) / 24;
        check(reader->SetCurrentPosition(GUID_NULL, position));
        int got = read_frame(reader.Get(), eof, minBytes);
        while (!eof && got < wanted) got = read_frame(reader.Get(), eof, minBytes);
        if (got != wanted) {
            std::fwprintf(stderr, L"Seek %d gave %d\n", wanted, got);
            throw E_FAIL;
        }
    }
    std::wprintf(L"%ls: %u x %u, %d NV12 frames and exact seeks\n", path, width, height, frames);
}

int wmain(int argc, wchar_t** argv) {
    try {
        check(CoInitializeEx(nullptr, COINIT_MULTITHREADED));
        check(MFStartup(MF_VERSION));
        if (argc != 5) return 2;
        probe(argv[1], std::wcstoul(argv[2], nullptr, 10), std::wcstoul(argv[3], nullptr, 10),
              static_cast<int>(std::wcstol(argv[4], nullptr, 10)));
        MFShutdown();
        CoUninitialize();
        return 0;
    } catch (HRESULT result) {
        std::fwprintf(stderr, L"Media Foundation HRESULT=0x%08lX\n", result);
        return 1;
    }
}
