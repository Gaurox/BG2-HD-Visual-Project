#include "iee/core/multipart_shadow_alpha.h"
#include <vector>
extern "C" __declspec(dllexport) unsigned dragon_mask(const unsigned char* source, int width, int height, unsigned char* result) {
  namespace shadow=iee::core::multipart_shadow_alpha;
  std::vector<unsigned char> classes(source,source+static_cast<std::size_t>(width)*height);
  std::size_t total=0;
  if (!shadow::classify(classes,width,height,total)) return 0xffffffffu;
  const auto preserved=total>=300?shadow::preserve_broad_dragon_shadows(classes,width,height):0;
  for(std::size_t i=0;i<classes.size();++i)result[i]=classes[i]==shadow::kInteriorShadow;
  return static_cast<unsigned>(preserved);
}
