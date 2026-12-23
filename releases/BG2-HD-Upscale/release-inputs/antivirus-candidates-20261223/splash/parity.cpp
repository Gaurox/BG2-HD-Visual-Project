#define NOMINMAX
#include <windows.h>
#include <algorithm>
#include <array>
#include <charconv>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <limits>
#include <optional>
#include <regex>
#include <sstream>
#include <string>
#include <string_view>
// Reads SetPrivateProfileString('Window','x','123') and its y, w, h siblings.
std::optional<RECT> readGameWindowBounds(const std::string& profile) {
    std::array<std::optional<LONG>, 4> values;
    for (size_t start = 0; start < profile.size();) {
        const auto end = std::min(profile.find('\n', start), profile.size());
        const auto line = profile.substr(start, end - start);
        start = end + 1;
        char key{};
        long number{};
        if (sscanf_s(line.c_str(), " SetPrivateProfileString ( %*1['\"]Window%*1['\"] , %*1['\"]%c%*1['\"] , %*1['\"]%ld",
                     &key, 1u, &number) != 2) continue;
        const auto index = std::string_view("xywh").find(key);
        if (index == std::string_view::npos) continue;
        values[index] = number;
    }
    const auto& [x, y, width, height] = values;
    if (!x || !y || !width || !height || *width <= 0 || *height <= 0) return std::nullopt;
    if (*x > std::numeric_limits<LONG>::max() - *width || *y > std::numeric_limits<LONG>::max() - *height) {
        return std::nullopt;
    }
    return RECT{*x, *y, *x + *width, *y + *height};
}

std::optional<RECT> oldBounds(std::istream& profile) {
    constexpr std::string_view keys = "xywh";
    std::array<std::optional<LONG>, keys.size()> values;
    const std::regex setting(R"(^\s*SetPrivateProfileString\s*\(\s*['"]Window['"]\s*,\s*['"]([xywh])['"]\s*,\s*['"](-?[0-9]+)['"]\s*\))");
    for (std::string line; std::getline(profile, line);) {
        std::smatch entry;
        if (!std::regex_search(line, entry, setting)) continue;
        const auto value = entry[2].str();
        LONG number{};
        const auto parsed = std::from_chars(value.data(), value.data() + value.size(), number);
        if (parsed.ec == std::errc{}) values[keys.find(*entry[1].first)] = number;
    }
    const auto& [x, y, width, height] = values;
    if (!x || !y || !width || !height || *width <= 0 || *height <= 0) return std::nullopt;
    if (*x > std::numeric_limits<LONG>::max() - *width || *y > std::numeric_limits<LONG>::max() - *height) {
        return std::nullopt;
    }
    return RECT{*x, *y, *x + *width, *y + *height};
}


int main(int n,char**a){int bad=0,i=0; auto T=[&](std::string s){std::istringstream q(s);auto x=readGameWindowBounds(s),y=oldBounds(q);bool ok=x.has_value()==y.has_value()&&(!x||EqualRect(&*x,&*y));printf("%d %s %s\n",i++,ok?"OK":"DIFF",x?"rect":"none");bad+=!ok;};
auto L=[](std::string k,std::string v){return "SetPrivateProfileString('Window','"+k+"','"+v+"')\r\n";};
T(L("x","-1920")+L("y","0")+L("w","1920")+L("h","1080")); T(L("x","5")+L("y","6")+L("w","0")+L("h","9")); T(L("x","5")); T("");
T("  SetPrivateProfileString ( \"Window\" , \"x\" , \"7\" )\nSetPrivateProfileString('Window','Full Screen','1')\n"+L("y","1")+L("w","640")+L("h","480"));
T(L("x","2147483647")+L("y","1")+L("w","640")+L("h","480"));
if(n>1){std::ifstream f(a[1]);std::stringstream s;s<<f.rdbuf();T(s.str());} return bad;}
