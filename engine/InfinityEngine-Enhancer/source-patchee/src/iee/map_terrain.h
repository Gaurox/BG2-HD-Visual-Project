#pragma once

namespace iee {
struct AppContext;
namespace game { struct CGameArea; struct CInfTileSet; }

namespace map_terrain {
bool install(const AppContext& ctx) noexcept;
void disable() noexcept;
void remove() noexcept;
bool drawing_vanilla() noexcept;
bool area_map_active() noexcept;

class DrawScope {
 public:
  DrawScope(const AppContext* ctx, game::CGameArea* area) noexcept;
  ~DrawScope();
  DrawScope(const DrawScope&) = delete;
  DrawScope& operator=(const DrawScope&) = delete;

 private:
  game::CInfTileSet* previousSource_{};
  game::CInfTileSet* previousBank_{};
};
}  // namespace map_terrain
}  // namespace iee
