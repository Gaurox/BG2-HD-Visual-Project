// Included inside iee::hooks. BG2EE 2.7.3 world fog pass only.
namespace fog_fade {
using Codes = void (*)(const game::CVisibilityMap*, short, unsigned char*);
using Draw = void (*)(int, int, void*, const unsigned char*, int, int, bool);
static core::Hook<Codes> codes;
static core::Hook<Draw> draw;
static void (*color)(unsigned);
static void (*vertex)(int, int);
static std::uintptr_t base;
static unsigned revealMs, darkenMs, spatialPercent, exploredAlpha = 128;

static unsigned sdfMs;
struct Distance {
  float current{}, goal{}, speed{}, cruise{};
  void retarget(unsigned squared, bool hidden, bool animate) noexcept {
    const float next = (std::sqrt(float(squared))*32.f-16.f)*(hidden ? 1.f : -1.f);
    if (next == goal) return;
    goal = next;
    if (!animate || current <= goal) {
      current = goal;
      speed = cruise = 0;
      return;
    }
    // Keep velocity across consecutive openings. Only the requested speed changes.
    cruise = std::clamp((current-goal)/sdfMs, .12f, .32f);
  }
  void advance(unsigned dt) noexcept {
    // Retain a decaying launch speed for nearby pulses on the same field.
    // The front stays exactly at the confirmed mask while waiting.
    if (current <= goal) {
      speed = (std::max)(0.f,speed - .0016f*dt);
      return;
    }
    const float step = dt * .008f;
    const float next = speed + std::clamp(cruise-speed,-step,step);
    const float ramp = std::abs(next-speed)/.008f;
    current -= next*dt + .5f*(speed-next)*ramp;
    speed = next;
    if (current <= goal) current = goal;
  }
};

// Unique world-space owner per 8 px vertex.
struct Opacity {
  unsigned previous{}, written{};
  unsigned char value[16]{};
  unsigned short age[16]{};
  unsigned char extra[16]{}, lightStep[16]{};
  bool tail{}, draining{};
};

struct Point {
  unsigned frame{}, start{};
  float from{};
  unsigned target{};
  unsigned char peak{}, previousPeak{};
  Opacity opacity{};
  Distance field[2]{};
  unsigned fieldPass{}, mask{};
  bool dirty{};
  unsigned char cachedRaw{};

  unsigned sample(unsigned next, unsigned now, unsigned pass) noexcept {
    if (frame == pass && next == target) return cachedRaw;
    if (frame != pass) {
      previousPeak = frame && pass - frame == 1 ? peak : 0;
      peak = 0;
    }
    if (!frame || pass - frame > 1 || (target != 255 && next == 255)) {
      // Never fade into unexplored territory after a reset or a scripted hide.
      from = static_cast<float>(target = next);
      start = now;
    }
    frame = pass;
    const bool revealing = from > target;
    const unsigned duration = revealing ? revealMs : darkenMs;
    const float t = (std::min)(1.f, static_cast<float>(now - start) / duration);
    // Cubic ease-out on reveal. Keep V2 smoothstep when fog returns.
    const float remaining = 1.f - t;
    const float value = revealing
        ? target + (from - target) * remaining * remaining * remaining
        : from + (target - from) * t * t * (3.f - 2.f * t);
    if (next != target) {
      from = value;
      start = now;
      target = next;
    }
    return cachedRaw = static_cast<unsigned char>(value + .5f);
  }
};

struct History {
  std::vector<Point> points;
  std::vector<unsigned> touched, prior;
  unsigned previousDt{}, rampStep{};
  const void* map{};
  std::uint64_t generation{};
  unsigned pass{}, now{}, width{}, index{};
  unsigned dt{};
  const unsigned char* pending{};
};
static thread_local History history;

#include "fog_sdf.inl"

static void begin(bool video) noexcept {
  if (!base) return;
  auto& h = history;
  h.pending = nullptr;
  if (video) {
    h.pass = 0;
    h.points.clear();
    h.touched.clear(); h.prior.clear();
    return;
  }
  const auto now = static_cast<unsigned>(std::chrono::duration_cast<std::chrono::milliseconds>(
      std::chrono::steady_clock::now().time_since_epoch()).count());
  const auto gen = g_mapRedrawGeneration.load(std::memory_order_relaxed);
  if (now - h.now > 500 || gen != h.generation || h.pass == UINT_MAX) {
    h.pass = 1;
    h.points.clear();
    h.touched.clear(); h.prior.clear();
    h.generation = gen;
  }
  else {
    h.previousDt = h.dt;
    h.dt = now-h.now;
    // 9 alpha units/frame^2 at 60 Hz. Never exceed V10's velocity limit.
    h.rampStep = h.dt ? (std::max)(1u,(h.dt*h.dt*81u+1250u)/2500u) : 0;
    advance_fields(h.dt);
    ++h.pass;
  }
  h.now = now;
}

static void get_codes(const game::CVisibilityMap* vis, short index, unsigned char* out) {
  codes.original()(vis, index, out);
  if (reinterpret_cast<std::uintptr_t>(_ReturnAddress()) != base + 0x2A1CC6) return;
  auto& h = history;
  h.pending = nullptr;
  if (!h.pass || index < 0 || !vis || !vis->m_pMap) return;
  const int w = vis->m_nWidth, height = vis->m_nHeight;
  if (w < 3 || height < 3 || w * height != vis->m_nMapSize || w * height > 1048576) return;
  const int first = 2 * ((index / (w / 2)) * w + index % (w / 2));
  if (first % w + 2 >= w || first + 2*w + 2 >= w * height) return;
  if (h.map != vis->m_pMap || h.width != static_cast<unsigned>(w) ||
      h.points.size() != static_cast<size_t>(w * height)) {
    try {
      h.touched.clear(); h.prior.clear();
      if (sdfMs) { h.touched.reserve(w*height); h.prior.reserve(w*height); }
      h.points.assign(w * height, Point{});
    }
    catch (...) { h.pass = 0; return; }
    h.map = vis->m_pMap;
    h.width = w;
  }
  h.index = first;
  h.pending = out;
}

// Static noise in world space, linearly filtered on a 16 px lattice.
static float variation(unsigned u, unsigned v) noexcept {
  const auto noise = [](unsigned i, unsigned j) {
    unsigned n = i * 0x9E3779B9u + j * 0x85EBCA6Bu;
    n = (n ^ (n >> 16)) * 0x7FEB352Du;
    return static_cast<float>(n >> 24) / 127.5f - 1.f;
  };
  const unsigned x = u / 2, y = v / 2;
  const auto row = [&](unsigned j) {
    const float a = noise(x, j);
    return (u & 1) ? .5f * (a + noise(x + 1, j)) : a;
  };
  return (v & 1) ? .5f * (row(y) + row(y + 1)) : row(y);
}

static void smooth_cell(int x, int y, unsigned rgb, const unsigned* a,
                            unsigned worldX, unsigned worldY, unsigned origin) {
  // Interpolate all four corners continuously. A single light corner must
  // not illuminate the opposite triangle when three corners are opaque.
  // The guard fades to zero as the two lightest corners become equal.
  unsigned light = 0, second = 255;
  for (unsigned k = 1; k < 4; ++k) {
    if (a[k] < a[light]) {
      second = a[light];
      light = k;
    } else second = (std::min)(second, a[k]);
  }
  const Front front(origin);
  unsigned grid[5][5];
  const float strength = spatialPercent * .01f;
  const int cross = int(a[0]) + int(a[2]) - int(a[1]) - int(a[3]);
  for (unsigned j = 0; j <= 4; ++j) {
    for (unsigned i = 0; i <= 4; ++i) {
      const float u = i * .25f, v = j * .25f;
      const float plane = a[0] + (int(a[3])-int(a[0]))*u + (int(a[1])-int(a[0]))*v;
      const float bilinear = plane + cross * u * v;
      const float distance = (light >= 2 ? 1-u : u) + (light == 1 || light == 2 ? 1-v : v);
      const float guard = a[light] + (second-a[light]) * (std::min)(1.f, distance);
      const float rounded = (std::max)(bilinear, guard);
      // Weighted absolute deviation vanishes on flat terrain and depends
      // only on the two shared endpoints along each cell edge.
      const float spread =
          (1-u)*((1-v)*std::abs(a[0]-bilinear) + v*std::abs(a[1]-bilinear)) +
          u*((1-v)*std::abs(a[3]-bilinear) + v*std::abs(a[2]-bilinear));
      const float bias = .12f + .10f * variation(worldX*4+i, worldY*4+j);
      grid[j][i] = static_cast<unsigned>((std::min)(255.f, rounded + spread*strength*bias) + .5f);
      grid[j][i] = front.apply(grid[j][i],i,j);
    }
  }
  const auto emit = [&](unsigned u, unsigned v) {
    color(rgb | (grid[v][u] << 24));
    vertex(x + int(u)*8, y + int(v)*8);
  };
  for (unsigned j = 0; j < 4; ++j) {
    for (unsigned i = 0; i < 4; ++i) {
      // Fixed topology, independent of the four animated opacity values.
      const unsigned diagonal = (i+j) & 1;
      emit(i,j); emit(i+1,j); emit(i+1-diagonal,j+1);
      emit(i+diagonal,j); emit(i+1,j+1); emit(i,j+1);
    }
  }
}

static void render(int x, int y, void* clip, const unsigned char* mask, int w, int height, bool shade) {
  auto& h = history;
  if (reinterpret_cast<std::uintptr_t>(_ReturnAddress()) != base + 0x2A1D01 ||
      !mask || mask != h.pending || !shade || w != 64 || height != 64) {
    return draw.original()(x, y, clip, mask, w, height, shade);
  }
  h.pending = nullptr;
  // Native corner order TL, BL, BR, TR. Low nibble = unexplored, high = unseen.
  constexpr unsigned dx[]{0,0,1,1}, dy[]{0,1,1,0};
  unsigned alpha[4][4]{};
  unsigned char stable[4]{};
  unsigned changed = 0, smooth = 0, shaded = 0;
  for (unsigned q = 0; q < 4; ++q) {
    const unsigned origin = h.index + (q & 1) + (q >> 1) * h.width;
    const Front front(origin);
    unsigned raw[4];
    for (unsigned k = 0; k < 4; ++k) {
      const unsigned target = mask[q] & (1u << k) ? 255 : mask[q] & (16u << k) ? exploredAlpha : 0;
      auto& point = h.points[origin + dy[k] * h.width + dx[k]];
      const bool firstVisit = point.frame != h.pass;
      if (sdfMs && firstVisit) h.touched.push_back(origin + dy[k]*h.width + dx[k]);
      raw[k] = point.sample(target, h.now, h.pass);
      if (raw[k] != target) changed |= 1u << q;
      if (target == exploredAlpha && exploredAlpha != 128) shaded |= 1u << q;
    }
    // Extend a faint shoulder into the brighter cell. Accumulate only raw
    // values, never filtered ones, so the band cannot propagate or feed back.
    for (unsigned k = 0; k < 4; ++k) {
      auto& point = h.points[origin + dy[k] * h.width + dx[k]];
      const unsigned neighbor = (std::max)(raw[(k+1)&3], raw[(k+3)&3]);
      point.peak = static_cast<unsigned char>((std::max)(unsigned(point.peak), neighbor));
      const unsigned gap = (std::max)(raw[k], unsigned(point.previousPeak)) - raw[k];
      alpha[q][k] = raw[k] + (gap * spatialPercent + 400) / 800;
      if (alpha[q][k] != raw[k]) shaded |= 1u << q;
    }
    const auto& a = alpha[q];
    if (front.moving || (spatialPercent && (a[0] != a[1] || a[0] != a[2] || a[0] != a[3])))
      smooth |= 1u << q;
    if (sdfMs && !(smooth & (1u << q))) front.flat(a[0]);
    if (!((changed | smooth | shaded) & (1u << q))) {
      stable[q] = mask[q];
    }
  }
  const unsigned custom = changed | smooth | shaded;
  draw.original()(x, y, clip, custom ? stable : mask, w, height, shade);
  if (!custom) return;
  const unsigned rgb = *reinterpret_cast<const unsigned*>(base + 0x65B4D0) & 0xFFFFFF;
  for (unsigned q = 0; q < 4; ++q) {
    if (!(custom & (1u << q))) continue;
    const auto& a = alpha[q];
    if (smooth & (1u << q)) {
      const unsigned origin = h.index + (q & 1) + (q >> 1) * h.width;
      smooth_cell(x + 32 * int(q & 1), y + 32 * int(q >> 1), rgb, a,
                                   origin % h.width, origin / h.width, origin);
      continue;
    }
    for (unsigned k : {0u,3u,2u,0u,2u,1u}) {
      color(rgb | (a[k] << 24));
      vertex(x + 32 * int((q & 1) + dx[k]), y + 32 * int((q >> 1) + dy[k]));
    }
  }
}

static void remove() noexcept {
  (void)draw.remove();
  (void)codes.remove();
  base = 0;
}
static void disable() noexcept {
  (void)draw.disable();
  (void)codes.disable();
}
static void install(const core::ModuleSpan& m) {
  wchar_t exe[MAX_PATH]{};
  const auto length = GetModuleFileNameW(nullptr, exe, MAX_PATH);
  if (!length || length >= MAX_PATH) return;
  const auto ini = std::filesystem::path(exe).parent_path() / L"BG2HD-Fog.ini";
  if (GetPrivateProfileIntW(L"Fog", L"Enabled", 0, ini.c_str()) != 1) return;
  revealMs = std::clamp(GetPrivateProfileIntW(L"Fog", L"RevealMs", 250, ini.c_str()), 1u, 1500u);
  darkenMs = std::clamp(GetPrivateProfileIntW(L"Fog", L"DarkenMs", 350, ini.c_str()), 1u, 1500u);
  spatialPercent = (std::min)(GetPrivateProfileIntW(L"Fog", L"SpatialPercent", 0, ini.c_str()), 100u);
  exploredAlpha = std::clamp(GetPrivateProfileIntW(L"Fog", L"ExploredAlpha", 128, ini.c_str()), 1u, 254u);
  sdfMs = (std::min)(GetPrivateProfileIntW(L"Fog", L"SdfMs", 0, ini.c_str()), 400u);
  if (m.size < 0x65B4D4 ||
      !matches_pattern_at_rva(m, 0x2565E0, "48 89 5C 24 08 48 89 6C 24 10 48 89 74 24 18 57") ||
      !matches_pattern_at_rva(m, 0x257520, "48 89 5C 24 10 55 56 57 41 56 41 57 48 8D 6C 24") ||
      !matches_pattern_at_rva(m, 0x2575C5, "89 05 05 3F 40 00") ||
      !matches_pattern_at_rva(m, 0x2A1CC1, "E8 1A 49 FB FF 8B D7") ||
      !matches_pattern_at_rva(m, 0x2A1CFC, "E8 1F 58 FB FF FF C3") ||
      !matches_pattern_at_rva(m, 0x413200, "83 3D A9 77 31 00 01 0F 84 13 4F 01 00") ||
      !matches_pattern_at_rva(m, 0x4135A0, "83 3D 09 74 31 00 01 0F 84 23 68 01 00")) {
    LOG_WARN("Fog fade: unsupported renderer, using native fog");
    return;
  }
  try {
    base = reinterpret_cast<std::uintptr_t>(m.base);
    color = reinterpret_cast<decltype(color)>(base + 0x413200);
    vertex = reinterpret_cast<decltype(vertex)>(base + 0x4135A0);
    codes.create(m.base + 0x2565E0, reinterpret_cast<void*>(&get_codes));
    draw.create(m.base + 0x257520, reinterpret_cast<void*>(&render));
    codes.enable();
    draw.enable();
    LOG_INFO("Fog fade V11 final: world renderer enabled, reveal={}ms darken={}ms spatial={}% explored={} sdf={}ms",
             revealMs, darkenMs, spatialPercent, exploredAlpha, sdfMs);
  } catch (const std::exception& e) {
    remove();
    LOG_WARN("Fog fade: keeping native fog: {}", e.what());
  }
}
} // namespace fog_fade
