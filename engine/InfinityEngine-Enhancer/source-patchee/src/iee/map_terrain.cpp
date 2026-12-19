#include "map_terrain.h"

#include <windows.h>

#include <cstring>
#include <fstream>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <sstream>

#include "iee/app_context.h"
#include "iee/core/hooking.h"
#include "iee/core/logger.h"
#include "iee/core/pattern_scanner.h"
#include "iee/game/runtime_types_x64.h"
#include "iee/game/tis_runtime.h"
#include "iee/water_route2_registry.h"

namespace iee::map_terrain {
namespace {
using game::CInfTileSet;
using Render = int (*)(CInfTileSet*, int, int, const void*, int, int, const void*, unsigned, unsigned char);
using Construct = CInfTileSet* (*)(CInfTileSet*, void*);
using SetResID = int (*)(CInfTileSet*, int, std::uint64_t, unsigned char, std::uint64_t);
using Lookup = game::CRes* (*)(const game::CResRef*, unsigned, unsigned char);
using Demand = void* (*)(game::CRes*);
using Release = void (*)(void*);
using FreeTile = void (*)(void*, std::size_t);

struct Binding {
  std::string alias;
  std::uint32_t hdCount{};
  std::uint32_t nativeCount{};
  bool allowRain{};
};

struct Runtime {
  const game::MapTerrainRuntime* layout{};
  const std::byte* module{};
  Construct construct{};
  SetResID setResID{};
  Lookup lookup{};
  Demand demand{};
  Release dump{}, freeArray{}, destroyVidTile{};
  FreeTile freeTile{};
  std::map<std::string, Binding, std::less<>> bindings;
};

struct BankState {
  const game::CGameArea* area{};
  const game::CResWED* wed{};
  const CInfTileSet* hd{};
  const Binding* binding{};
  std::unique_ptr<CInfTileSet> alternate;
  std::optional<bool> ready;
  bool bindingChecked{};
  bool rainReady{};
  bool engaged{};
};

Runtime g_runtime;
core::Hook<Render> g_hook;
// Engine-owned tile wrappers are created and retired on the world render thread.
BankState g_state;
thread_local CInfTileSet* g_source{};
thread_local CInfTileSet* g_bank{};

bool valid_resref(std::string_view name) {
  const auto family = name.substr(0, 2);
  return (name.size() == 6 || (name.size() == 7 && name.back() == 'N')) &&
         (family == "AR" || family == "OH") &&
         name.substr(2, 4).find_first_not_of("0123456789") == std::string_view::npos;
}

bool matches(const core::ModuleSpan& module, const game::MapTerrainRuntime::Target& target) {
  std::vector<std::byte> bytes;
  std::vector<bool> mask;
  if (!core::parse_ida_pattern(target.signature, bytes, mask) ||
      target.rva > module.size || bytes.size() > module.size - target.rva) return false;
  for (std::size_t i = 0; i < bytes.size(); ++i)
    if (mask[i] && bytes[i] != module.base[target.rva + i]) return false;
  return true;
}

game::CResRef resref(std::string_view name) {
  game::CResRef ref{};
  name.copy(ref.m_resRef.data(), ref.m_resRef.size());
  return ref;
}

void retire_bank() noexcept {
  if (auto& bank = g_state.alternate) {
    // Match FreeWED's cleanup for a dry PVR tileset with no CVRamPool.
    for (std::uint32_t i = 0; bank->pResTiles && i < bank->nTiles; ++i) {
      auto* tile = static_cast<game::CResTile*>(bank->pResTiles[i]);
      if (!tile) continue;
      g_runtime.dump(tile->pvr);
      g_runtime.freeTile(tile, 0x30);
    }
    g_runtime.freeArray(bank->pResTiles);
    g_runtime.dump(bank->tis[0]);
    g_runtime.destroyVidTile(&bank->cVidTile);
  }
  g_state = {};
}

bool build_bank(const Binding& binding) {
  constexpr unsigned tisType = 0x3EB, pvrType = 0x404;
  const auto alias = resref(binding.alias);
  auto* source = g_runtime.lookup(&alias, tisType, 0);
  if (!source || !g_runtime.demand(source)) return false;
  game::CResTileSet tis{};
  game::TisFileHeader header{};
  if (!core::safe_read(source, tis) || !core::safe_read(tis.h, header) ||
      header.tileDimension != 64 || tis.baseclass_0.nCount != binding.nativeCount ||
      tis.baseclass_0.nSize != sizeof(game::PVRZTileEntry) || !tis.baseclass_0.pData)
    return false;
  game::TileInfo tiles{};
  tiles.table = static_cast<const game::PVRZTileEntry*>(tis.baseclass_0.pData);
  tiles.tileCount = binding.nativeCount;
  std::set<int> pages;
  for (std::uint32_t i = 0; i < binding.nativeCount; ++i) {
    game::PVRZTileEntry tile{};
    if (!game::read_tis_tile_entry(tiles, i, tile) || tile.page < -1 || tile.page > 999) return false;
    if (tile.page >= 0) pages.insert(tile.page);
  }
  for (const int page : pages) {
    std::string digits = std::to_string(page);
    if (digits.size() == 1) digits.insert(digits.begin(), '0');
    const auto name = binding.alias.substr(0, 1) + binding.alias.substr(2) + digits;
    if (name.size() > 8) return false;
    const auto ref = resref(name);
    if (!g_runtime.lookup(&ref, pvrType, 0)) return false;
  }

  auto bank = std::make_unique<CInfTileSet>();
  g_runtime.construct(bank.get(), nullptr);
  std::uint64_t aliasBits{};
  std::memcpy(&aliasBits, alias.m_resRef.data(), sizeof(aliasBits));
  g_runtime.setResID(bank.get(), 0, aliasBits, 0, 0);
  g_state.alternate = std::move(bank);
  return g_state.alternate->nTiles == binding.nativeCount && g_state.alternate->pResTiles;
}

int detour(CInfTileSet* tiles, int primary, int secondary, const void* clip,
           int x, int y, const void* tint, unsigned flags, unsigned char weather) {
  if (tiles == g_source && g_bank && weather < 2 && primary >= 0 &&
      static_cast<unsigned>(primary) < g_bank->nTiles &&
      (secondary == -1 || (secondary >= 0 && static_cast<unsigned>(secondary) < g_bank->nTiles))) {
    tiles = g_bank;
  }
  return g_hook.original()(tiles, primary, secondary, clip, x, y, tint, flags, weather);
}
}  // namespace

bool install(const AppContext& ctx) noexcept {
  try {
    if (!ctx.manifest) return false;
    const auto* layout = game::map_terrain_runtime(*ctx.manifest);
    const auto path = core::ConfigManager::config_path().parent_path() / "IEE-map-terrain.index";
    if (!layout || !std::filesystem::exists(path)) return false;
    if (std::filesystem::file_size(path) > 16384) throw std::runtime_error("index size");
    std::ifstream input(path);
    std::string line;
    if (!std::getline(input, line) || line != "BG2HD_MAP_TERRAIN 1")
      throw std::runtime_error("index version");
    Runtime candidate{};
    while (std::getline(input, line)) {
      std::istringstream row(line);
      std::string name, weatherMode, extra;
      Binding binding;
      if (!(row >> name >> binding.alias >> binding.hdCount >> binding.nativeCount) ||
          !valid_resref(name) ||
          binding.alias != (name.starts_with("OH") ? "XV" : "ZV") + name.substr(2) ||
          binding.hdCount == 0 || binding.hdCount > 65535 ||
          binding.nativeCount == 0 || binding.nativeCount > 65535)
        throw std::runtime_error("invalid terrain binding");
      if (row >> weatherMode) {
        if (weatherMode != "rain" || row >> extra)
          throw std::runtime_error("invalid terrain weather mode");
        binding.allowRain = true;
      }
      if (!candidate.bindings.emplace(name, std::move(binding)).second)
        throw std::runtime_error("duplicate terrain binding");
    }
    const auto module = core::get_module_span(nullptr);
    if (!input.eof() || candidate.bindings.empty() || !module) return false;
    for (const auto& target : {layout->render, layout->construct, layout->setResID, layout->lookup,
                               layout->demand, layout->dump, layout->freeArray,
                               layout->freeTile, layout->destroyVidTile}) {
      if (!matches(*module, target)) {
        LOG_WARN("Map terrain native signature differs at RVA 0x{:X}", target.rva);
        return false;
      }
    }
    candidate.layout = layout;
    candidate.module = module->base;
    const auto address = [&module](auto target) { return module->base + target.rva; };
    candidate.construct = reinterpret_cast<Construct>(address(layout->construct));
    candidate.setResID = reinterpret_cast<SetResID>(address(layout->setResID));
    candidate.lookup = reinterpret_cast<Lookup>(address(layout->lookup));
    candidate.demand = reinterpret_cast<Demand>(address(layout->demand));
    candidate.dump = reinterpret_cast<Release>(address(layout->dump));
    candidate.freeArray = reinterpret_cast<Release>(address(layout->freeArray));
    candidate.freeTile = reinterpret_cast<FreeTile>(address(layout->freeTile));
    candidate.destroyVidTile = reinterpret_cast<Release>(address(layout->destroyVidTile));
    g_runtime = std::move(candidate);
    g_hook.create(const_cast<std::byte*>(address(layout->render)), reinterpret_cast<void*>(&detour));
    g_hook.enable();
    LOG_INFO("Map terrain draw substitution enabled for {} WEDs", g_runtime.bindings.size());
    return true;
  } catch (const std::exception& error) {
    remove();
    LOG_WARN("Map terrain draw substitution disabled: {}", error.what());
    return false;
  }
}

void disable() noexcept { (void)g_hook.disable(); }
bool drawing_vanilla() noexcept { return g_bank != nullptr; }
bool area_map_active() noexcept {
  const auto* layout = g_runtime.layout;
  if (!layout) return false;
  const std::byte* chitin{};
  const void* active{};
  const void* map{};
  return core::safe_read(g_runtime.module + layout->chitin, chitin) && chitin &&
         core::safe_read(chitin + layout->activeScreen, active) && active &&
         core::safe_read(chitin + layout->mapScreen, map) && active == map;
}
void remove() noexcept {
  disable();
  (void)g_hook.remove();
  g_runtime.layout = nullptr;
}

DrawScope::DrawScope(const AppContext* ctx, game::CGameArea* area) noexcept
    : previousSource_(g_source), previousBank_(g_bank) {
  g_source = g_bank = nullptr;
  const auto* layout = g_runtime.layout;
  if (previousSource_ || !layout || !ctx || !area || !wglGetCurrentContext()) return;
  try {
    const auto& inf = area->m_cInfinity;
    auto* hd = inf.pTileSets[0];
    if (g_state.area != area || g_state.wed != area->m_pResWED || g_state.hd != hd) {
      retire_bank();
      g_state.area = area;
      g_state.wed = area->m_pResWED;
      g_state.hd = hd;
    }
    if (!hd || ctx->activeArea.load(std::memory_order_acquire) != area) {
      g_state.engaged = false;
      return;
    }
    const std::byte* chitin{};
    const std::byte* world{};
    const void* active{};
    const void* map{};
    int zoom{};
    if (!core::safe_read(g_runtime.module + layout->chitin, chitin) || !chitin ||
        !core::safe_read(chitin + layout->worldScreen, world) || !world ||
        !core::safe_read(chitin + layout->activeScreen, active) || !active ||
        !core::safe_read(chitin + layout->mapScreen, map) ||
        !core::safe_read(world + layout->autoZoom, zoom)) return;
    const bool useNative = (active == map && (g_state.engaged || zoom != 0)) ||
                           (active == world && g_state.engaged && zoom != 0);
    if (!useNative) {
      if (g_state.engaged && ctx->cfg.enableTilePageDiagnostics) LOG_INFO("Map terrain restored HD");
      g_state.engaged = false;
      return;
    }
    if (!g_state.bindingChecked) {
      g_state.bindingChecked = true;
      const auto wed = ctx->wed.load(std::memory_order_acquire);
      if (!wed || wed->overlays.empty() || !area->m_pResWED) return;
      const auto name = wed->areaResrefView();
      const auto binding = g_runtime.bindings.find(name);
      game::ResrefBuffer live{}, base{};
      if (binding == g_runtime.bindings.end() || !water_route2::has_validated_area(name) ||
          !game::read_runtime_resref(area->m_pResWED->baseclass_0.resref, live) ||
          game::resref_view(live) != name || !hd->tis[0] ||
          !game::read_runtime_resref(hd->tis[0]->baseclass_0.resref, base) ||
          game::resref_view(base) != name || hd->nTiles != binding->second.hdCount) return;
      g_state.binding = &binding->second;
      // When the base has no distinct rain resource, native weather selection
      // stays on the liquid overlays. Keep their live receivers and resources.
      g_state.rainReady = binding->second.allowRain &&
                          (!hd->tis[1] || hd->tis[1] == hd->tis[0]) &&
                          water_route2::has_validated_area(name, true);
    }
    // CInfinity can copy the next rain level into the current level during this draw.
    const bool rainy = inf.nCurrentRainLevel != 0 || inf.nNextRainLevel != 0;
    if (!g_state.binding || (rainy && !g_state.rainReady)) {
      if (g_state.engaged && ctx->cfg.enableTilePageDiagnostics) LOG_INFO("Map terrain restored HD");
      g_state.engaged = false;
      return;
    }
    if (!g_state.ready.has_value()) g_state.ready = build_bank(*g_state.binding);
    if (!*g_state.ready) return;
    if (!g_state.engaged && ctx->cfg.enableTilePageDiagnostics)
      LOG_INFO("Map terrain draw substitution active (rain={})", rainy);
    g_state.engaged = true;
    g_source = hd;
    g_bank = g_state.alternate.get();
  } catch (const std::exception& error) {
    LOG_WARN("Map terrain draw substitution bypassed: {}", error.what());
  }
}

DrawScope::~DrawScope() {
  g_source = previousSource_;
  g_bank = previousBank_;
}
}  // namespace iee::map_terrain
