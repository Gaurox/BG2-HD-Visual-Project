#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>

#include <filesystem>
#include <fstream>
#include <optional>
#include <string>
#include <string_view>

namespace {

struct lua_State;
using LuaFunction = int (*)(lua_State*);
using GetLuaState = lua_State* (*)(void*);
using DestroySharedState = void (*)(void*);
lua_State* gameLuaState;
void (*pushClosure)(lua_State*, LuaFunction, int);
void (*setGlobal)(lua_State*, const char*);
const char* (*pushString)(lua_State*, const char*, size_t);
void (*pushBoolean)(lua_State*, int);
const char* (*toString)(lua_State*, int, size_t*);
int (*toBoolean)(lua_State*, int);

constexpr size_t maxFileSize = 1024 * 1024;

std::filesystem::path gameFile(const wchar_t* name) {
    wchar_t file[MAX_PATH];
    const DWORD length = GetModuleFileNameW(nullptr, file, MAX_PATH);
    if (length == 0 || length == MAX_PATH) return {};
    return std::filesystem::path(file).parent_path() / name;
}

std::optional<std::string> readFile(const std::filesystem::path& path) {
    std::ifstream file(path, std::ios::binary | std::ios::ate);
    if (!file) return std::nullopt;
    const std::streamoff length = file.tellg();
    if (length < 0 || static_cast<size_t>(length) > maxFileSize) return std::nullopt;
    std::string data(static_cast<size_t>(length), '\0');
    file.seekg(0);
    if (!file.read(data.data(), data.size())) return std::nullopt;
    return data;
}

bool replaceFile(const std::filesystem::path& path, std::string_view original, std::string_view updated) {
    if (path.empty() || updated.size() > maxFileSize) return false;
    wchar_t staged[MAX_PATH];
    if (!GetTempFileNameW(path.parent_path().c_str(), L"bho", 0, staged)) return false;

    bool published = false;
    try {
        std::ofstream file(std::filesystem::path(staged), std::ios::binary);
        file.write(updated.data(), updated.size());
        file.close();
        if (file && readFile(path) == original) {
            published = MoveFileExW(staged, path.c_str(), MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH) != 0;
        }
    } catch (...) {
        DeleteFileW(staged);
        return false;
    }
    if (!published) DeleteFileW(staged);
    return published;
}

bool resolveLuaProvider() {
    const HMODULE lua = GetModuleHandleW(L"LuaProvider.dll");
    if (!lua) return false;
    pushClosure = reinterpret_cast<decltype(pushClosure)>(GetProcAddress(lua, "?lua_pushcclosure@@YAXPEAUlua_State@@P6AH0@ZH@Z"));
    setGlobal = reinterpret_cast<decltype(setGlobal)>(GetProcAddress(lua, "?lua_setglobal@@YAXPEAUlua_State@@PEBD@Z"));
    pushString = reinterpret_cast<decltype(pushString)>(GetProcAddress(lua, "?lua_pushlstring@@YAPEBDPEAUlua_State@@PEBD_K@Z"));
    pushBoolean = reinterpret_cast<decltype(pushBoolean)>(GetProcAddress(lua, "?lua_pushboolean@@YAXPEAUlua_State@@H@Z"));
    toString = reinterpret_cast<decltype(toString)>(GetProcAddress(lua, "?lua_tolstring@@YAPEBDPEAUlua_State@@HPEA_K@Z"));
    toBoolean = reinterpret_cast<decltype(toBoolean)>(GetProcAddress(lua, "?lua_toboolean@@YAHPEAUlua_State@@H@Z"));
    return pushClosure && setGlobal && pushString && pushBoolean && toString && toBoolean;
}

} // namespace

static int pushFile(lua_State* state, const wchar_t* name) {
    try {
        if (const auto data = readFile(gameFile(name))) {
            pushString(state, data->data(), data->size());
            return 1;
        }
    } catch (...) {
        return 0;
    }
    return 0;
}

static int readConfig(lua_State* state) {
    return pushFile(state, L"InfinityEngine-Enhancer.ini");
}

static int readInstallLog(lua_State* state) {
    return pushFile(state, L"WeiDU.log");
}

static int publishBetaLocation(lua_State* state) {
    try {
        size_t size{};
        const char* text = toString(state, 1, &size);
        if (!text || size == 0 || size > 512) return 0;
        const std::string_view value(text, size);
        static std::string previous;
        if (previous == value) return 0;
        wchar_t localAppData[MAX_PATH]{};
        const auto length = GetEnvironmentVariableW(L"LOCALAPPDATA", localAppData, MAX_PATH);
        if (!length || length >= MAX_PATH) return 0;
        const auto folder = std::filesystem::path(localAppData) / L"BG2HD" / L"Beta" / L"Context";
        std::filesystem::create_directories(folder);
        const auto file = folder / (std::to_wstring(GetCurrentProcessId()) + L".txt");
        auto stage = file;
        stage += L".tmp";
        std::ofstream output(stage, std::ios::binary);
        output.write(value.data(), value.size());
        output.close();
        if (output && MoveFileExW(stage.c_str(), file.c_str(), MOVEFILE_REPLACE_EXISTING)) {
            previous.assign(value);
        } else {
            DeleteFileW(stage.c_str());
        }
    } catch (...) {
        // A report may still be created from the launcher and its logs.
    }
    return 0;
}

static bool startContentWorker() {
    const auto script = gameFile(L"BG2HD-ContentWorker.ps1");
    if (!std::filesystem::is_regular_file(script)) return false;
    wchar_t systemDirectory[MAX_PATH];
    const UINT length = GetSystemDirectoryW(systemDirectory, MAX_PATH);
    if (length == 0 || length >= MAX_PATH) return false;
    const auto shell = std::filesystem::path(systemDirectory) / L"WindowsPowerShell/v1.0/powershell.exe";
    auto command = L"\"" + shell.wstring() + L"\" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File \""
        + script.wstring() + L"\"";
    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    PROCESS_INFORMATION process{};
    if (!CreateProcessW(shell.c_str(), command.data(), nullptr, nullptr, FALSE, CREATE_NO_WINDOW,
                        nullptr, script.parent_path().c_str(), &startup, &process)) return false;
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    return true;
}

static int readContentRequest(lua_State* state) {
    try {
        const auto request = readFile(gameFile(L"BG2HDOptions-content.request"));
        if (request && (*request == "on" || *request == "off")) {
            startContentWorker();
            pushString(state, request->data(), request->size());
            return 1;
        }
        const auto result = readFile(gameFile(L"BG2HDOptions-content.result"));
        if (result && *result == "error") {
            pushString(state, "error", 5);
            return 1;
        }
    } catch (...) {
        return 0;
    }
    return 0;
}

static int queueCinematics(lua_State* state) {
    bool queued = false;
    try {
        const auto request = gameFile(L"BG2HDOptions-content.request");
        HANDLE file = CreateFileW(request.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, nullptr);
        if (file != INVALID_HANDLE_VALUE) {
            const std::string_view target = toBoolean(state, 1) ? "on" : "off";
            const auto length = static_cast<DWORD>(target.size());
            DWORD written = 0;
            const bool saved = WriteFile(file, target.data(), length, &written, nullptr) && written == length;
            CloseHandle(file);
            try {
                queued = saved && startContentWorker();
            } catch (...) {
                queued = false;
            }
            if (!queued) DeleteFileW(request.c_str());
        }
    } catch (...) {
        queued = false;
    }
    pushBoolean(state, queued);
    return 1;
}

static int saveConfig(lua_State* state) {
    size_t originalSize = 0;
    size_t updatedSize = 0;
    const char* original = toString(state, 1, &originalSize);
    const char* updated = toString(state, 2, &updatedSize);
    bool saved = false;
    try {
        if (original && updated) {
            saved = replaceFile(gameFile(L"InfinityEngine-Enhancer.ini"), {original, originalSize}, {updated, updatedSize});
        }
    } catch (...) {
        saved = false;
    }
    pushBoolean(state, saved);
    return 1;
}

// InfinityLoader passes its SharedState by reference in the Windows x64 ABI.
extern "C" __declspec(dllexport) void __stdcall InitBindings(void* sharedState) {
    const HMODULE loader = GetModuleHandleW(L"InfinityLoaderCommon.dll");
    if (!loader) return;

    const auto getState = reinterpret_cast<GetLuaState>(GetProcAddress(loader, "?LuaState@SharedState@@QEAAPEAUlua_State@@XZ"));
    const auto destroy = reinterpret_cast<DestroySharedState>(GetProcAddress(loader, "??1SharedState@@QEAA@XZ"));
    gameLuaState = getState ? getState(sharedState) : nullptr;
    if (destroy) destroy(sharedState);
}

extern "C" __declspec(dllexport) void __stdcall OpenBindings() {
    if (!gameLuaState || !resolveLuaProvider()) return;
    pushClosure(gameLuaState, readConfig, 0);
    setGlobal(gameLuaState, "BG2HDOptions_ReadConfig");
    pushClosure(gameLuaState, saveConfig, 0);
    setGlobal(gameLuaState, "BG2HDOptions_SaveConfig");
    pushClosure(gameLuaState, readInstallLog, 0);
    setGlobal(gameLuaState, "BG2HDOptions_ReadInstallLog");
    pushClosure(gameLuaState, readContentRequest, 0);
    setGlobal(gameLuaState, "BG2HDOptions_ReadContentRequest");
    pushClosure(gameLuaState, queueCinematics, 0);
    setGlobal(gameLuaState, "BG2HDOptions_QueueCinematics");
    pushClosure(gameLuaState, publishBetaLocation, 0);
    setGlobal(gameLuaState, "BG2HDOptions_PublishBetaLocation");
}
