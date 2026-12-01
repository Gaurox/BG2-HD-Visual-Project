(() => {
const section = document.getElementById('effects-isolated');
if (!section) return;
const assetRoot = new URL('../comparisons/effects/isolated/', document.currentScript.src);
const gallery = /* DATA */;
const animated = !matchMedia('(prefers-reduced-motion: reduce)').matches;
const cards = new Map();
const visible = new Set();
const pending = new Set();
let request = 0;
let loading = false;
let scrolling = 0;
let density = Math.min(devicePixelRatio || 1, 2);

function renderLayer(card, layer, index) {
  if (layer.index === index) return;
  layer.index = index;
  const {canvas, context, data, image} = layer;
  if (layer.lastRect) context.clearRect(...layer.lastRect);
  layer.lastRect = null;
  const frame = data.frames[index];
  if (!frame) return;
  const [x, y, w, h, dx, dy, dw = data.scale * w, dh = data.scale * h] = frame;
  const scale = canvas.width / card.spell.size;
  const left = Math.round(dx * scale);
  const top = Math.round(dy * scale);
  const width = Math.round((dx + dw) * scale) - left;
  const height = Math.round((dy + dh) * scale) - top;
  if (!width || !height) return;
  layer.lastRect = [left, top, width, height];
  context.drawImage(image, x, y, w, h, left, top, width, height);
}

function render(card) {
  const {phase, spell, layers} = card;
  renderLayer(card, layers[0], Math.floor(phase * spell.nativeFps / spell.fps));
  renderLayer(card, layers[1], phase);
}

function displayPixels(card) {
  return Math.max(1, Math.ceil(card.width * density));
}

function targetHD(card) {
  const {compactHd, hd} = card.spell;
  return compactHd && displayPixels(card) <= compactHd.maxSize ? compactHd : hd;
}

function resize(card) {
  if (!card.layers[0].image || card.width <= 0) return;
  const pixels = displayPixels(card);
  for (const layer of card.layers) {
    const size = Math.min(pixels, layer.data.maxSize ?? card.spell.size / layer.data.scale);
    if (layer.canvas.width === size) continue;
    layer.canvas.width = layer.canvas.height = size;
    layer.context.imageSmoothingEnabled = false;
    layer.index = -1;
    layer.lastRect = null;
  }
  render(card);
}

function schedule() {
  if (animated && visible.size && !request && !scrolling) request = requestAnimationFrame(tick);
}

window.addEventListener('scroll', () => {
  cancelAnimationFrame(request);
  request = 0;
  clearTimeout(scrolling);
  scrolling = setTimeout(() => {
    scrolling = 0;
    const now = performance.now();
    for (const card of visible) card.start = now - card.phase * 1000 / card.spell.fps;
    schedule();
  }, 100);
}, {passive:true});

function tick(now) {
  request = 0;
  updateDensity();
  for (const card of visible) {
    const phase = Math.floor(Math.max(0, now - card.start) * card.spell.fps / 1000)
      % card.spell.hd.frames.length;
    if (phase === card.phase) continue;
    card.phase = phase;
    render(card);
  }
  schedule();
}

async function load(file) {
  const image = new Image();
  image.src = new URL(file, assetRoot).href;
  await image.decode();
  return image;
}

function activate(card) {
  if (!card.onScreen || !card.layers[0].image) return;
  if (!visible.has(card)) {
    card.start = performance.now() - card.phase * 1000 / card.spell.fps;
    visible.add(card);
  }
  resize(card);
  schedule();
}

function queue(card) {
  if (!card.near || !card.width || card.loading || card.failed) return;
  if (card.layers[1].image && card.layers[1].data === targetHD(card)) return;
  pending.add(card);
  pump();
}

async function pump() {
  if (loading || !pending.size) return;
  const card = [...pending].find(item => item.onScreen) ?? pending.values().next().value;
  pending.delete(card);
  loading = card.loading = true;
  const [vanilla, hd] = card.layers;
  const data = targetHD(card);
  card.stage.querySelector('.asset-error')?.remove();
  try {
    const [base, detailed] = await Promise.all([vanilla.image ?? load(vanilla.data.image), load(data.image)]);
    if (!card.near) return;
    vanilla.image = base;
    hd.image = detailed;
    hd.data = data;
    hd.index = -1;
    activate(card);
  } catch {
    if (!card.near) return;
    card.failed = true;
    const message = document.createElement('span');
    message.className = 'asset-error';
    message.textContent = section.dataset.effectError;
    card.stage.append(message);
  } finally {
    loading = card.loading = false;
    queue(card);
    pump();
  }
}

const observer = new IntersectionObserver(entries => {
  for (const entry of entries) {
    const card = cards.get(entry.target);
    card.onScreen = entry.isIntersecting;
    if (card.onScreen) activate(card);
    else visible.delete(card);
  }
});
const preloader = new IntersectionObserver(entries => {
  for (const entry of entries) {
    const card = cards.get(entry.target);
    card.near = entry.isIntersecting;
    if (card.near) queue(card);
    else {
      pending.delete(card);
      card.failed = false;
      visible.delete(card);
      for (const layer of card.layers) {
        if (!layer.image) continue;
        layer.image = null;
        layer.index = -1;
        layer.lastRect = null;
        layer.canvas.width = layer.canvas.height = 1;
      }
    }
  }
}, {rootMargin: '180px 0px'});
const resizer = new ResizeObserver(entries => {
  for (const entry of entries) {
    const card = cards.get(entry.target);
    card.width = entry.contentRect.width;
    resize(card);
    queue(card);
  }
});

function updateDensity() {
  const next = Math.min(devicePixelRatio || 1, 2);
  if (next === density) return;
  density = next;
  for (const card of cards.values()) {
    if (!card.near) continue;
    resize(card);
    queue(card);
  }
}
window.addEventListener('resize', updateDensity, {passive:true});

for (const spell of gallery) {
  const stage = section.querySelector(`[data-effect-id="${spell.id}"] .effect-isolated-stage`);
  const slider = stage.querySelector('.compare-range');
  const hd = stage.querySelector('canvas');
  hd.classList.add('effect-layer-hd');
  const vanilla = document.createElement('canvas');
  vanilla.className = 'effect-layer-vanilla';
  vanilla.width = vanilla.height = 1;
  vanilla.setAttribute('aria-hidden', 'true');
  hd.after(vanilla);
  const layers = [[vanilla, spell.vanilla], [hd, spell.hd]].map(([canvas, data]) =>
    ({canvas, data, context:canvas.getContext('2d'), index:-1}));
  const card = {spell, stage, layers, width:0, phase:animated ? 0 : spell.poster};
  const split = () => stage.style.setProperty('--compare-position', slider.value + '%');
  slider.addEventListener('input', split);
  const drag = event => {
    const bounds = stage.getBoundingClientRect();
    slider.value = Math.max(0, Math.min(100, 100 * (event.clientX - bounds.left) / bounds.width));
    split();
  };
  slider.addEventListener('pointerdown', event => {
    if (event.button !== 0 || !event.isPrimary) return;
    event.preventDefault();
    slider.focus({preventScroll:true});
    slider.setPointerCapture(event.pointerId);
    drag(event);
  });
  slider.addEventListener('pointermove', event => {
    if (slider.hasPointerCapture(event.pointerId)) drag(event);
  });
  cards.set(stage, card);
  resizer.observe(stage);
  observer.observe(stage);
  preloader.observe(stage);
}
})();
