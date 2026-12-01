document.querySelectorAll('[data-sprite-idle]').forEach((gallery) => {
  const control = gallery.querySelector('[data-sprite-playback]');
  const assets = new Map();
  const active = new Set();
  const framesPerMillisecond = Number(gallery.dataset.spriteFps) / 1000;
  let playing = !matchMedia('(prefers-reduced-motion: reduce)').matches;
  let start = performance.now();
  let elapsed = 0;
  let request = 0;

  function render(sprite, time) {
    if (!sprite.atlas) return;
    const index = sprite.slots[Math.floor(time * framesPerMillisecond) % sprite.slots.length];
    if (sprite.current === index) return;
    const { width, height, columns } = sprite;
    const x = (index % columns) * 2 * width;
    const y = Math.floor(index / columns) * height;
    sprite.contexts.forEach((context, side) => {
      context.clearRect(0, 0, width, height);
      context.drawImage(sprite.atlas, x + side * width, y, width, height, 0, 0, width, height);
    });
    sprite.current = index;
  }

  function tick(now) {
    request = 0;
    const time = elapsed + Math.max(0, now - start);
    active.forEach(sprite => render(sprite, time));
    schedule();
  }

  function schedule() {
    if (playing && !request && active.size) request = requestAnimationFrame(tick);
  }

  function updateControl() {
    control.textContent = playing ? control.dataset.pauseLabel : control.dataset.playLabel;
  }

  control.addEventListener('click', () => {
    const now = performance.now();
    if (playing) {
      elapsed += now - start;
      cancelAnimationFrame(request);
      request = 0;
      active.forEach(sprite => render(sprite, elapsed));
    } else {
      start = now;
    }
    playing = !playing;
    updateControl();
    schedule();
  });
  updateControl();

  const observer = new IntersectionObserver(entries => {
    entries.forEach(entry => {
      const sprite = assets.get(entry.target);
      if (!entry.isIntersecting) {
        active.delete(sprite);
        return;
      }
      active.add(sprite);
      const paint = () => render(sprite, elapsed + (playing ? performance.now() - start : 0));
      if (!sprite.loading) {
        const image = new Image();
        sprite.loading = true;
        image.onload = () => {
          sprite.atlas = image;
          paint();
        };
        image.onerror = () => {
          const error = document.createElement('span');
          error.className = 'sprite-idle-error';
          error.textContent = gallery.dataset.spriteError;
          entry.target.append(error);
        };
        image.src = entry.target.dataset.spriteAtlas;
      }
      paint();
    });
    schedule();
  }, {rootMargin: '160px'});

  gallery.querySelectorAll('[data-sprite-atlas]').forEach(frame => {
    const vanilla = frame.querySelector('.compare-before canvas');
    const hd = frame.querySelector('.compare-after');
    const range = frame.querySelector('.compare-range');
    const drag = event => {
      const bounds = frame.getBoundingClientRect();
      range.value = Math.min(100, Math.max(0, (event.clientX - bounds.left) * 100 / bounds.width));
      range.dispatchEvent(new Event('input'));
    };
    range.addEventListener('pointerdown', event => {
      if (!event.isPrimary || event.button !== 0) return;
      event.preventDefault();
      range.focus({preventScroll: true});
      range.setPointerCapture(event.pointerId);
      drag(event);
    });
    range.addEventListener('pointermove', event => {
      if (range.hasPointerCapture(event.pointerId)) drag(event);
    });
    assets.set(frame, {
      width: hd.width,
      height: hd.height,
      contexts: [vanilla.getContext('2d'), hd.getContext('2d')],
      columns: Number(frame.dataset.spriteColumns),
      slots: frame.dataset.spriteSlots.split(',').map(Number),
    });
    observer.observe(frame);
  });
});
