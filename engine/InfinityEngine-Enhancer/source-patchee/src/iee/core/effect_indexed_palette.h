#pragma once
#include "iee/core/area_animation_lighting.h"
#include "iee/core/effect_sharea_source_palette.h"
#include "iee/core/effect_native_projectile_palettes.h"
#include "iee/core/effect_residual_projectile_palettes.h"
#include "iee/core/effect_blood_source_palette.h"
#include <limits>

namespace iee::core::effect_indexed_palette {
// Native BMP/tint palettes change hue across RGB channels. A channel-wise
// smoke ramp cannot represent them. Interpolate palette deltas in source RGB
// space; exact native knots and identity palettes remain byte-exact. Only the
// upload copy changes, never the production frame or its cached CPU bytes.
enum class SourceKind { Sharea, Air, Earth, HolyMight, Water, Boom, Chunks, Blood };

// SPCHUNKS stock BAM uses indices 5 through 15 for visible fragments.
inline constexpr std::array<char,8> chunksRef{'S','P','C','H','U','N','K','S'};
inline constexpr std::array<char,8> bloodRef{'S','P','B','L','O','O','D','\0'};
inline constexpr bool death_fragment(const std::array<char,8>& ref) noexcept {
  return ref==chunksRef || ref==bloodRef;
}
inline constexpr std::array<std::uint32_t,256> spchunksSource{
  0,0,0,0,0,0xeeeef6,0xe5e5ed,0xd9dae6,0xcacddf,0xbfc2da,0xb7bfd4,
  0xacb4ce,0xa0a9c6,0x949dc0,0x8b94c0,0x818abc
};
// RANGES12.BMP, columns 1–11 of rows 72 (observed fragment ramp) and 95
// (warm stone trial). Indices 5–15 of SPCHUNKS use these columns.
inline constexpr std::array<std::uint32_t,11> chunksPaleRamp{
  0xd4d8e0,0xcbcfd9,0xbcbfc6,0xabacb0,0x979394,0x888382,
  0x726a66,0x5c514d,0x3e3631,0x2b231c,0x1f1812
};
inline constexpr std::array<std::uint32_t,11> chunksStoneRamp{
  0xe0cfc0,0xd4bc9a,0xc6a77b,0xb79467,0xa88254,0x936f40,
  0x7f5b2f,0x66451f,0x4e3213,0x37240b,0x1b1307
};

inline const std::array<std::uint32_t,256>& source_palette(SourceKind kind) noexcept {
  switch(kind) {
    case SourceKind::Air: return shairSource;
    case SourceKind::Earth: return shearthSource;
    case SourceKind::HolyMight: return hlymiteSource;
    case SourceKind::Water: return shwaterSource;
    case SourceKind::Boom: return spboomSource;
    case SourceKind::Chunks: return spchunksSource;
    case SourceKind::Blood: return spbloodSource;
    default: return source;
  }
}

inline SourceKind source_kind(const std::array<char,8>& ref) noexcept {
  if(ref==std::array<char,8>{'S','H','A','I','R'}) return SourceKind::Air;
  if(ref==std::array<char,8>{'S','H','E','A','R','T','H'}) return SourceKind::Earth;
  if(ref==std::array<char,8>{'H','L','Y','M','I','T','E'}) return SourceKind::HolyMight;
  if(ref==std::array<char,8>{'S','H','W','A','T','E','R'}) return SourceKind::Water;
  if(ref==std::array<char,8>{'S','P','B','O','O','M'}) return SourceKind::Boom;
  if(ref==chunksRef) return SourceKind::Chunks;
  if(ref==bloodRef) return SourceKind::Blood;
  return SourceKind::Sharea;
}

struct Transfer {
  std::array<std::array<int,3>,256> delta{};
  std::uint64_t fingerprint{};
  unsigned opacity{255};
  bool valid{}, identity{true}, straightOutput{};
  SourceKind sourceKind{SourceKind::Sharea};
};

inline bool enabled(const std::array<char,8>& ref) noexcept {
  return ref==std::array<char,8>{'S','H','A','R','E','A','\0','\0'} ||
         ref==std::array<char,8>{'S','H','A','I','R'} ||
         ref==std::array<char,8>{'S','H','E','A','R','T','H'} ||
         ref==std::array<char,8>{'S','H','W','A','T','E','R'} ||
         ref==std::array<char,8>{'S','P','B','O','O','M'} ||
         ref==std::array<char,8>{'H','L','Y','M','I','T','E'} || death_fragment(ref);
}

// KEY/BIF native pixel-index inventory is pinned by the residual palette recipe.
// Water BMPs contain217 entries; their unused tail is not a colour/alpha contract.
// Boom's actual images use only range0 (4..15), never its duplicate unused RGBs.
inline bool used_index(SourceKind kind,unsigned i) noexcept {
  if(kind==SourceKind::Water) return i>=1 && i<=214;
  if(kind==SourceKind::Boom) return i>=4 && i<=15;
  if(kind==SourceKind::Chunks) return i>=5 && i<=15;
  if(kind==SourceKind::Blood) return i<256 && (spbloodUsed[i/64] & (std::uint64_t{1}<<(i%64)))!=0;
  return i>=1 && i<256;
}

inline bool chunks_pale_lighting(const area_lighting::Palette& realized, bool bgra,
                                  std::array<unsigned,3>& gains) noexcept {
  for (unsigned c=0;c<3;++c) {
    const unsigned sourceShift=(2-c)*8;
    const unsigned realizedShift=(bgra?2-c:c)*8;
    unsigned low=0, high=256;
    for (unsigned i=0;i<chunksPaleRamp.size();++i) {
      const auto base=(chunksPaleRamp[i]>>sourceShift)&255;
      const auto value=(realized[i+5]>>realizedShift)&255;
      low=std::max(low,(value*256+base-1)/base);
      high=std::min(high,((value+1)*256-1)/base);
    }
    if (low>high) return false;
    gains[c]=low;
  }
  return true;
}

inline Transfer derive(const area_lighting::Palette& realized, bool bgra,
                       SourceKind kind=SourceKind::Sharea) noexcept {
  Transfer out{};
  out.sourceKind=kind;
  const auto& knots=source_palette(kind);
  const unsigned opacityIndex=kind==SourceKind::Chunks?5u:kind==SourceKind::Boom?4u:2u;
  out.opacity=realized[opacityIndex]>>24;
  std::array<unsigned,3> chunksLighting{};
  const bool warmChunks=kind==SourceKind::Chunks && chunks_pale_lighting(realized,bgra,chunksLighting);
  std::uint64_t hash=0x5348415245410008ull ^ static_cast<unsigned>(kind);
  // SHAREA's black index1 keeps the established neutral policy. The other
  // three BAMs have a colored index1 and must include it in the transfer.
  for(unsigned i=kind==SourceKind::Sharea?2u:1u;i<256;++i) {
    if(!used_index(kind,i)) continue;
    if((realized[i]>>24)!=out.opacity) return {};
    for(unsigned c=0;c<3;++c) {
      const int value=warmChunks
          ? (((chunksStoneRamp[i-5]>>((2-c)*8))&255)*chunksLighting[c])/256
          : (realized[i]>>((bgra?2-c:c)*8))&255;
      const int base=(knots[i]>>((2-c)*8))&255;
      out.delta[i][c]=value-base;
      out.identity=out.identity && value==base;
      hash=(hash^static_cast<unsigned>(value))*1099511628211ull;
    }
  }
  // HLYMITE has duplicate source RGB values. If a realized palette separates
  // those indices, RGB-only HD pixels cannot represent it: retain native draw.
  if(kind==SourceKind::HolyMight)
    for(const auto [a,b]:hlymiteDuplicatePairs)
      if((realized[a]&0xffffffu)!=(realized[b]&0xffffffu)) return {};
  // Zero is the additive neutral, including outside each palette.
  out.fingerprint=(hash^out.opacity)*1099511628211ull;
  out.valid=true;
  return out;
}

inline bool requires_transfer(const std::array<char,8>& ref,const Transfer& transfer) noexcept {
  // Preserve accepted neutral Fireball SPBOOM on its original normal/composite
  // path. Coloured/invalid Boom transfers must not silently draw neutral HD.
  return enabled(ref) && !(source_kind(ref)==SourceKind::Boom &&
      transfer.valid && transfer.identity && transfer.opacity==255);
}

inline bool supports_normal(SourceKind kind) noexcept {
  return kind==SourceKind::Water || kind==SourceKind::Boom || kind==SourceKind::Chunks ||
         kind==SourceKind::Blood;
}

inline Transfer for_draw(Transfer transfer,bool normal) noexcept {
  // Source backings stay premultiplied. Only the private GPU upload becomes
  // straight for a native normal-blend draw; cache identities must stay distinct.
  if(transfer.straightOutput!=normal) transfer.fingerprint^=0x4e4f524d414c0001ull;
  transfer.straightOutput=normal;
  return transfer;
}

inline unsigned distance(unsigned a,unsigned b) noexcept {
  const int r=int(a>>16)-int(b>>16);
  const int g=int((a>>8)&255)-int((b>>8)&255);
  const int blue=int(a&255)-int(b&255);
  return static_cast<unsigned>(r*r+g*g+blue*blue);
}

struct Search {
  std::array<std::pair<unsigned,unsigned>,255> exact{};
  // Fixed memory; eight local candidates, four weighted knots per RGB sample.
  std::array<std::array<unsigned char,8>,4096> grid{};
  explicit Search(SourceKind kind) noexcept {
    const auto& knots=source_palette(kind);
    exact.fill({std::numeric_limits<unsigned>::max(),0});
    unsigned exactCount=0;
    for(unsigned i=1;i<256;++i) if(used_index(kind,i)) exact[exactCount++]={knots[i],i};
    std::sort(exact.begin(),exact.end());
    for(unsigned bin=0;bin<4096;++bin) {
      const auto rgb=(((bin>>8)*16+8)<<16) |
          ((((bin>>4)&15)*16+8)<<8) | ((bin&15)*16+8);
      std::array<std::pair<unsigned,unsigned>,255> ranked{};
      ranked.fill({std::numeric_limits<unsigned>::max(),0});
      unsigned count=0;
      for(unsigned i=1;i<256;++i) if(used_index(kind,i)) ranked[count++]={distance(rgb,knots[i]),i};
      std::partial_sort(ranked.begin(),ranked.begin()+8,ranked.end());
      for(unsigned i=0;i<8;++i) grid[bin][i]=static_cast<unsigned char>(ranked[i].second);
    }
  }
};

inline const Search& search_for(SourceKind kind) noexcept {
  if(kind==SourceKind::Air) { static const Search table{SourceKind::Air}; return table; }
  if(kind==SourceKind::Earth) { static const Search table{SourceKind::Earth}; return table; }
  if(kind==SourceKind::HolyMight) { static const Search table{SourceKind::HolyMight}; return table; }
  if(kind==SourceKind::Water) { static const Search table{SourceKind::Water}; return table; }
  if(kind==SourceKind::Boom) { static const Search table{SourceKind::Boom}; return table; }
  if(kind==SourceKind::Chunks) { static const Search table{SourceKind::Chunks}; return table; }
  if(kind==SourceKind::Blood) { static const Search table{SourceKind::Blood}; return table; }
  static const Search table{SourceKind::Sharea}; return table;
}

inline std::array<unsigned,3> recolor(std::array<unsigned,3> rgb,
                                    const Transfer& transfer) noexcept {
  if(transfer.identity || (rgb[0]|rgb[1]|rgb[2])==0) return rgb;
  const auto& search=search_for(transfer.sourceKind);
  const auto& knots=source_palette(transfer.sourceKind);
  const unsigned packed=(rgb[0]<<16)|(rgb[1]<<8)|rgb[2];
  const auto found=std::lower_bound(search.exact.begin(),search.exact.end(),
                                  std::pair<unsigned,unsigned>{packed,0});
  if(found!=search.exact.end() && found->first==packed) {
    for(unsigned c=0;c<3;++c)
      rgb[c]=static_cast<unsigned>(std::clamp(int(rgb[c])+transfer.delta[found->second][c],0,255));
    return rgb;
  }
  const auto bin=((rgb[0]>>4)<<8)|((rgb[1]>>4)<<4)|(rgb[2]>>4);
  std::array<std::pair<unsigned,unsigned>,8> ranked{};
  for(unsigned j=0;j<8;++j) {
    const auto i=search.grid[bin][j];ranked[j]={distance(packed,knots[i]),i};
  }
  std::partial_sort(ranked.begin(),ranked.begin()+4,ranked.end());
  std::array<double,3> delta{};double weights=0;
  for(unsigned j=0;j<4;++j) {
    const double weight=1.0/std::max(1u,ranked[j].first);
    weights+=weight;
    for(unsigned c=0;c<3;++c) delta[c]+=weight*transfer.delta[ranked[j].second][c];
  }
  for(unsigned c=0;c<3;++c)
    rgb[c]=static_cast<unsigned>(std::clamp(std::lround(rgb[c]+delta[c]/weights),0L,255L));
  return rgb;
}

inline void apply(std::span<std::byte> pixels,const Transfer& transfer) noexcept {
  if(!transfer.valid || pixels.size()%4 || (transfer.identity && transfer.opacity==255 && !transfer.straightOutput)) return;
  for(std::size_t i=0;i<pixels.size();i+=4) {
    const auto alpha=std::to_integer<unsigned>(pixels[i+3]);
    if(!alpha) continue;
    std::array<unsigned,3> rgb{};
    for(unsigned c=0;c<3;++c)
      rgb[c]=std::min(255u,(std::to_integer<unsigned>(pixels[i+c])*255u+alpha/2)/alpha);
    rgb=recolor(rgb,transfer);
    const auto outputAlpha=(alpha*transfer.opacity+127)/255;
    for(unsigned c=0;c<3;++c) pixels[i+c]=static_cast<std::byte>(transfer.straightOutput?rgb[c]:(rgb[c]*outputAlpha+127)/255);
    pixels[i+3]=static_cast<std::byte>(outputAlpha);
  }
}
} // namespace iee::core::effect_indexed_palette
