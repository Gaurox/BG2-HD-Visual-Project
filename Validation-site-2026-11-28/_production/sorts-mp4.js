(() => {
const section = document.querySelector('#effects-isolated');
const animated = !matchMedia('(prefers-reduced-motion: reduce)').matches;
const cards = new Map();

function draw(card) {
  const {canvas, context, video, slider} = card;
  if (video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA) return;
  const size = video.videoWidth;
  const split = Number(slider.value) / 100;
  const sourceCut = Math.round(size * split);
  const cut = Math.round(canvas.width * split);
  if (cut && sourceCut) {
    context.drawImage(video, 0, size, sourceCut, size, 0, 0, cut, canvas.height);
  }
  if (cut < canvas.width && sourceCut < size) {
    context.drawImage(video, sourceCut, 0, size - sourceCut, size,
      cut, 0, canvas.width - cut, canvas.height);
  }
}

function resize(card) {
  if (!card.video.videoWidth || !card.width) return;
  const size = Math.min(card.video.videoWidth,
    Math.ceil(card.width * Math.min(devicePixelRatio || 1, 2)));
  if (card.canvas.width !== size) {
    card.canvas.width = card.canvas.height = size;
    card.context.imageSmoothingEnabled = false;
  }
  draw(card);
}

function update(card) {
  if (animated && card.visible && card.video.hasAttribute('src')) {
    card.video.play().catch(() => {});
  } else {
    card.video.pause();
  }
}

const viewport = new IntersectionObserver(entries => {
  for (const entry of entries) {
    const card = cards.get(entry.target);
    card.visible = entry.isIntersecting;
    update(card);
  }
});
const preloader = new IntersectionObserver(entries => {
  for (const entry of entries) {
    const card = cards.get(entry.target);
    const {video, canvas} = card;
    if (entry.isIntersecting) {
      video.src = card.url;
      update(card);
    } else if (video.hasAttribute('src')) {
      video.pause();
      video.removeAttribute('src');
      video.load();
      canvas.width = canvas.height = 1;
    }
  }
}, {rootMargin:'180px 0px'});
const resizer = new ResizeObserver(entries => {
  for (const entry of entries) {
    const card = cards.get(entry.target);
    card.width = entry.contentRect.width;
    resize(card);
  }
});

for (const figure of section.querySelectorAll('figure')) {
  const stage = figure.querySelector('.effect-isolated-stage');
  const slider = stage.querySelector('.compare-range');
  const canvas = stage.querySelector('canvas');
  const video = document.createElement('video');
  video.className = 'decoder';
  video.muted = video.loop = video.playsInline = true;
  video.preload = 'auto';
  video.setAttribute('aria-hidden','true');
  canvas.before(video);
  const card = {stage, slider, canvas, video, context:canvas.getContext('2d', {alpha:false}),
    width:0, url:'assets/' + figure.dataset.effectId + '.mp4'};
  video.addEventListener('loadeddata', () => resize(card));
  video.addEventListener('error', () => {
    if (!video.hasAttribute('src') || stage.querySelector('.asset-error')) return;
    const error = document.createElement('span');
    error.className = 'asset-error';
    error.textContent = section.dataset.effectError;
    stage.append(error);
  });
  const frame = () => {
    draw(card);
    video.requestVideoFrameCallback(frame);
  };
  if ('requestVideoFrameCallback' in video) video.requestVideoFrameCallback(frame);
  else video.addEventListener('play', () => {
    function tick() {
      if (video.paused) return;
      draw(card);
      requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  });
  const split = () => {
    stage.style.setProperty('--compare-position', slider.value + '%');
    draw(card);
  };
  slider.addEventListener('input', split);
  const drag = event => {
    const rect = stage.getBoundingClientRect();
    slider.value = Math.max(0, Math.min(100, 100 * (event.clientX - rect.left) / rect.width));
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
  viewport.observe(stage);
  preloader.observe(stage);
}
})();
