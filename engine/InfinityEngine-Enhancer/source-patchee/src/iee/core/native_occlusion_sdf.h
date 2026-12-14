#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

namespace iee::core {
namespace occlusion_sdf_detail {

struct Distances {
  std::vector<float> distance;
  std::vector<int> nearest;
};

// Short-range chamfer distance. Keeping a nearest seed also identifies
// which native occlusion operation belongs to a newly covered boundary pixel.
inline Distances distances(const std::vector<std::uint8_t>& labels, int width, int height,
                           std::uint8_t seed) {
  constexpr float diagonal = 1.41421356f;
  Distances result{std::vector<float>(labels.size(), 16.f),
                   std::vector<int>(labels.size(), -1)};
  for (std::size_t i=0; i<labels.size(); ++i) {
    if (labels[i]!=seed) continue;
    result.distance[i]=0.f;
    result.nearest[i]=static_cast<int>(i);
  }
  auto relax=[&](int i,int from,float cost) {
    const float d=result.distance[from]+cost;
    if (d>=result.distance[i]) return;
    result.distance[i]=d;
    result.nearest[i]=result.nearest[from];
  };
  for (int y=0;y<height;++y) for (int x=0;x<width;++x) {
    const int i=y*width+x;
    if (x>0) relax(i,i-1,1.f);
    if (y>0) {
      relax(i,i-width,1.f);
      if (x>0) relax(i,i-width-1,diagonal);
      if (x+1<width) relax(i,i-width+1,diagonal);
    }
  }
  for (int y=height-1;y>=0;--y) for (int x=width-1;x>=0;--x) {
    const int i=y*width+x;
    if (x+1<width) relax(i,i+1,1.f);
    if (y+1<height) {
      relax(i,i+width,1.f);
      if (x>0) relax(i,i+width-1,diagonal);
      if (x+1<width) relax(i,i+width+1,diagonal);
    }
  }
  return result;
}

inline std::vector<float> filtered_field(const Distances& clear, const Distances& covered,
                                         int width,int height) {
  constexpr std::array<float,5> weights{1.f,4.f,6.f,4.f,1.f};
  const auto size=clear.distance.size();
  std::vector<float> signed_distance(size),horizontal(size),filtered(size);
  for (std::size_t i=0;i<size;++i)
    signed_distance[i]=covered.distance[i]-clear.distance[i];

  for (int y=0;y<height;++y) for (int x=0;x<width;++x) {
    float sum=0.f;
    for (int dx=-2;dx<=2;++dx)
      sum+=weights[dx+2]*signed_distance[y*width+std::clamp(x+dx,0,width-1)];
    horizontal[y*width+x]=sum/16.f;
  }
  for (int y=0;y<height;++y) for (int x=0;x<width;++x) {
    float sum=0.f;
    for (int dy=-2;dy<=2;++dy)
      sum+=weights[dy+2]*horizontal[std::clamp(y+dy,0,height-1)*width+x];
    const int i=y*width+x;
    filtered[i]=std::clamp(sum/16.f,signed_distance[i]-1.15f,signed_distance[i]+1.15f);
  }
  return filtered;
}

inline float sample(const std::vector<float>& field,int width,int height,float x,float y) {
  x=std::clamp(x,0.f,static_cast<float>(width-1));
  y=std::clamp(y,0.f,static_cast<float>(height-1));
  const int l=static_cast<int>(x),t=static_cast<int>(y);
  const int r=std::min(l+1,width-1),b=std::min(t+1,height-1);
  const float a=field[t*width+l]+(field[t*width+r]-field[t*width+l])*(x-l);
  const float c=field[b*width+l]+(field[b*width+r]-field[b*width+l])*(x-l);
  return a+(c-a)*(y-t);
}

}  // namespace occlusion_sdf_detail

// Unknown logical texels were transparent before native clipping. They do
// not vote for the visible side of the WED edge. The native transfer is
// copied byte-exact outside the boundary band and for expansion clears.
inline bool build_native_occlusion_sdf(const std::vector<std::uint8_t>& transfer,
                                       const std::vector<std::uint8_t>& source_support,
                                       int width,int height,int scale,
                                       std::vector<std::uint8_t>& output) {
  using namespace occlusion_sdf_detail;
  if (width<=1 || height<=1 || width>256 || height>256 ||
      (scale!=2 && scale!=4)) return false;
  const auto pixels=static_cast<std::size_t>(width)*height;
  if (transfer.size()!=4*pixels || source_support.size()!=pixels) return false;

  std::vector<std::uint8_t> labels(pixels);
  std::vector<bool> dither_hole(pixels);
  unsigned nvisible=0,ncovered=0;
  for (std::size_t i=0;i<pixels;++i) {
    const auto* t=transfer.data()+4*i;
    if (!source_support[i] && t[1]==0) continue;
    if (t[2]!=0) continue;
    if (t[0]==255 && t[1]==0) {
      labels[i]=1;
      ++nvisible;
    } else {
      labels[i]=2;
      ++ncovered;
    }
  }
  if (!nvisible || !ncovered) return false;
  for (int y=1;y<height-1;++y) for (int x=1;x<width-1;++x) {
    const auto i=y*width+x;
    dither_hole[i]=labels[i]==1 && labels[i-1]==2 && labels[i+1]==2 &&
        labels[i-width]==2 && labels[i+width]==2;
  }
  // An isolated unchanged pixel inside native dither must not become an edge.
  for (std::size_t i=0;i<pixels;++i) if (dither_hole[i]) labels[i]=2;

  const auto visible=distances(labels,width,height,1);
  // Exclude the unchanged dither samples from the list of occlusion operations.
  const auto covered_geometry=distances(labels,width,height,2);
  for (std::size_t i=0;i<pixels;++i) if (dither_hole[i]) labels[i]=1;
  const auto covered_ops=distances(labels,width,height,2);
  const auto field=filtered_field(visible,covered_geometry,width,height);
  const int hw=width*scale;
  output.resize(pixels*scale*scale*4u);
  constexpr int samples=4;
  constexpr int num_samples=samples*samples;
  bool changed=false;

  for (int y=0;y<height;++y) for (int x=0;x<width;++x) {
    int i=y*width+x;
    const auto* old=transfer.data()+4*i;
    const auto nearest_masked=covered_ops.nearest[i];
    const bool boundary=old[2]==0 && !dither_hole[i] && nearest_masked>=0 &&
        std::max(visible.distance[i],covered_geometry.distance[i]) <= 2.45f;
    const auto* op=boundary?transfer.data()+4*nearest_masked:old;
    for (int sy=0;sy<scale;++sy) for (int sx=0;sx<scale;++sx) {
      auto* dst=output.data()+4*((y*scale+sy)*hw+x*scale+sx);
      std::copy_n(old,4,dst);
      if (!boundary) continue;
      int covered=0;
      for (int yy=0;yy<samples;++yy) for (int xx=0;xx<samples;++xx) {
        const float fx=x+(sx+(xx+.5f)/samples)/scale-.5f;
        const float fy=y+(sy+(yy+.5f)/samples)/scale-.5f;
        covered+=sample(field,width,height,fx,fy)<0.f;
      }
      const unsigned visibility=op[1]!=0 ? 0u : op[0];
      const auto r=static_cast<std::uint8_t>(255-((255-visibility)*covered+num_samples/2)/num_samples);
      const auto g=static_cast<std::uint8_t>((op[1]*covered+num_samples/2)/num_samples);
      const unsigned old_visibility=old[1]!=0 ? 0u : old[0];
      if (r==old_visibility && g==old[1]) continue;
      dst[0]=r;
      dst[1]=g;
      dst[2]=0;
      dst[3]=0;  // reconstructed coverage; the shader composes the black component
      changed=true;
    }
  }
  return changed;
}

}  // namespace iee::core
