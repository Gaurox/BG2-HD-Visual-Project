// Inside fog_fade. Positive = fog. Only consume completed world passes:
// never infer visibility beyond the masks supplied by RenderFog.
static void advance_fields(unsigned dt) noexcept {
  auto& h = history;
  if (!sdfMs || h.points.empty() || !h.pass) return;
  const int w = int(h.width), size = int(h.points.size());
  const int height = size / w;
  // A changed sample can affect a truncated field only within two cells.
  // Rebuild both sides of the front, including unchanged neighboring points.
  // Invalidate points that left the viewport before their history can be reused.
  for (unsigned index : h.prior) {
    auto& p = h.points[index];
    if (p.frame == h.pass) continue;
    p.field[0] = p.field[1] = {};
    p.opacity = {};
    p.fieldPass = 0;
  }
  for (int i : h.touched) {
    auto& p = h.points[i];
    if (p.fieldPass && p.fieldPass + 1 == h.pass && p.mask == p.target) continue;
    const int x = i % w, y = i / w;
    for (int r = (std::max)(0,y-2); r <= (std::min)(height-1,y+2); ++r)
      for (int c = (std::max)(0,x-2); c <= (std::min)(w-1,x+2); ++c)
        h.points[r*w+c].dirty = true;
  }
  for (int i : h.touched) {
    auto& p = h.points[i];
    if (p.dirty) {
      p.dirty = false;
      const int x = i % w, y = i / w;
      unsigned unseen = 9, black = 9;
      bool opening[2]{};
      for (int r = (std::max)(0,y-2); r <= (std::min)(height-1,y+2); ++r) {
        for (int c = (std::max)(0,x-2); c <= (std::min)(w-1,x+2); ++c) {
          const auto& q = h.points[r*w+c];
          if (q.frame != h.pass) continue;
          const unsigned d2 = unsigned((r-y)*(r-y) + (c-x)*(c-x));
          if ((q.target != 0) != (p.target != 0)) unseen = (std::min)(unseen,d2);
          if ((q.target == 255) != (p.target == 255)) black = (std::min)(black,d2);
          if (q.fieldPass && q.fieldPass + 1 == h.pass) {
            opening[0] |= q.mask != 0 && q.target == 0;
            opening[1] |= q.mask == 255 && q.target != 255;
          }
        }
      }
      // Distance to nearest opposite sample minus half the 32 px spacing.
      // Start at the time the mask arrived, not the next render time.
      const bool valid = p.fieldPass && p.fieldPass + 1 == h.pass;
      p.field[0].retarget(unseen, p.target != 0, valid && opening[0]);
      p.field[1].retarget(black, p.target == 255, valid && opening[1]);
    }
    for (auto& f : p.field) f.advance(dt);
    auto& o = p.opacity;
    o.previous = o.written;
    o.written = 0;
    o.draining = o.tail;
    o.tail = false;
  }
  // Publish only after all distances have read the same old mask.
  for (unsigned index : h.touched) {
    auto& p = h.points[index];
    p.fieldPass = h.pass;
    p.mask = p.target;
  }
  h.prior.swap(h.touched);
  h.touched.clear();
}

static float coverage(float d) noexcept {
  return std::clamp(.5f + d / 32.f, 0.f, 1.f);
}

static unsigned constrain_fog(unsigned baseAlpha, float visible, float explored,
                              float visibleGoal, float exploredGoal) noexcept {
  // Only add the still travelling portion. A wall, scripted hide or
  // disconnected region can never be lighter than the V5 rendering.
  const auto opacity = [](float sight, float unknown) {
    return exploredAlpha * coverage(sight) + (255-exploredAlpha) * coverage(unknown);
  };
  const float moving = opacity(visible,explored);
  const float goal = opacity(visibleGoal,exploredGoal);
  const float extra = (std::max)(0.f, moving - (std::max)(float(baseAlpha),goal));
  return baseAlpha + static_cast<unsigned>(extra + .5f);
}

struct Front {
  Point* p[4];
  bool moving{};
  explicit Front(unsigned index) noexcept {
    auto& h = history;
    auto* first = h.points.data()+index;
    p[0]=first; p[1]=first+h.width; p[2]=first+h.width+1; p[3]=first+1;
    if (!sdfMs) return;
    for (auto* q : p) moving |= q->opacity.draining;
    for (auto* q : p)
      for (auto& f : q->field) moving |= f.current > f.goal;
  }
  // Retain the previous lightening step for the acceleration limiter.
  static void record(Opacity& o,unsigned slot,unsigned result) noexcept {
    const unsigned last = o.value[slot];
    const unsigned step = (o.previous & (1u<<slot)) && last>result ? last-result : 0;
    o.lightStep[slot] = static_cast<unsigned char>(step);
    o.value[slot] = static_cast<unsigned char>(result);
  }
  // Uniform cells need no extra draw. Seed their lattice for the next opening.
  void flat(unsigned alpha) const noexcept {
    constexpr unsigned masks[]{0xffff,0xf,1,0x1111};
    for (unsigned k=0;k<4;++k) {
      auto& o = p[k]->opacity;
      unsigned bits = masks[k] & ~o.written;
      o.written |= bits;
      for (unsigned i=0;bits;++i,bits>>=1) if (bits&1) {
        record(o,i,alpha);
        o.age[i] = 0;
        o.extra[i] = 0;
      }
    }
  }
  unsigned apply(unsigned alpha, unsigned i, unsigned j) const noexcept {
    if (!sdfMs) return alpha;
    auto& o = p[i==4 ? (j==4 ? 2 : 3) : (j==4 ? 1 : 0)]->opacity;
    const unsigned slot = (j%4)*4+i%4;
    const unsigned bit = 1u << slot;
    if (o.written & bit) return o.value[slot];
    o.written |= bit;
    unsigned result = alpha, age = 0;
    if (moving && alpha < 255 && (o.previous & bit)) {
      const unsigned desired = candidate(alpha,i*.25f,j*.25f);
      const unsigned last = o.value[slot];
      const unsigned drop = (history.dt*8+2)/5;
      // Never re-darken an opening. Native hides and the V5 floor take priority.
      const unsigned low = last > drop ? last-drop : 0;
      // Ease only the existing SDF excess back into V5 over ~50 ms.
      // No new coverage from an idle point, no speculative disclosure.
      const unsigned tail = o.extra[slot]*48u/(48u+history.dt);
      // Soft knee on the attainable extra opacity. Slope falls continuously
      // from 1 to 0 at 96, where the curve meets the 48-unit safety ceiling.
      const unsigned gap = last>alpha ? (std::min)(last,desired)-alpha : 0;
      const unsigned soft = gap>=96 ? 48 : gap-(gap*gap+96)/192;
      const unsigned eased = alpha+(std::max)(soft,tail);
      result = (std::max)(alpha,std::clamp(eased,low,last));
      // Accelerate only a confirmed SDF opening or its existing tail.
      // Scale the previous step to this frame's duration before limiting.
      if ((gap || o.extra[slot]) && result<last) {
        const unsigned prev = history.previousDt;
        const unsigned carriedStep = prev ? (o.lightStep[slot]*history.dt+prev/2)/prev : 0;
        const unsigned permit = carriedStep+history.rampStep;
        if (last-result>permit) result = last-permit;
      }
      age = (std::min)(300u,o.age[slot]+history.dt);
      // Bound extra opacity and fade out the allowance over the final 60 ms.
      const unsigned budget = (std::min)(48u,(300-age)*4/5);
      result = (std::min)(result,alpha+budget);
      if (result>alpha) o.tail = true;
      else if (desired<=alpha || last<=alpha) age=0;
    }
    o.extra[slot] = static_cast<unsigned char>(result-alpha);
    o.age[slot] = static_cast<unsigned short>(age);
    record(o,slot,result);
    return result;
  }
  unsigned candidate(unsigned alpha,float u,float v) const noexcept {
    const auto interpolate = [&](unsigned layer, float Distance::*member) {
      const float a = p[0]->field[layer].*member, b = p[1]->field[layer].*member;
      const float c = p[2]->field[layer].*member, d = p[3]->field[layer].*member;
      return (1-u)*((1-v)*a+v*b) + u*((1-v)*d+v*c);
    };
    return constrain_fog(alpha,interpolate(0,&Distance::current),interpolate(1,&Distance::current),
                         interpolate(0,&Distance::goal),interpolate(1,&Distance::goal));
  }
};
