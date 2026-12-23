#include <windows.h>
#include <filesystem>
#include <fstream>
int main() {
    wchar_t path[32768]{};
    if (!GetModuleFileNameW(nullptr, path, ARRAYSIZE(path))) return 1;
    const auto name = std::filesystem::path(path).stem().wstring() + L"-ran.txt";
    std::ofstream marker{std::filesystem::path(name)};
    marker << "executed";
    return marker ? 0 : 1;
}
