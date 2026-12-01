(() => {
  const figure = document.getElementById('projectile-magique-video');
  if (!figure) return;
  const stage = figure.querySelector('[data-compare]');
  const canvas = stage.querySelector('canvas');
  const video = stage.querySelector('video');
  const range = stage.querySelector('input');
  const replay = figure.querySelector('button');
  const error = figure.querySelector('[data-video-error]');
  const ctx = canvas.getContext('2d', {alpha:false});
  const mirrored = figure.hasAttribute('data-mirror');
  let visible = false;
  let playing = !matchMedia('(prefers-reduced-motion: reduce)').matches;

  function draw() {
    if (video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA) return;
    const w = video.videoWidth;
    const h = video.videoHeight / 2;
    const split = Number(range.value) / 100;
    const sourceCut = Math.round(w * split);
    const cut = Math.round(canvas.width * split);
    if (mirrored) ctx.setTransform(-1, 0, 0, 1, canvas.width, 0);
    if (cut) ctx.drawImage(video, mirrored ? w-sourceCut : 0, h, sourceCut, h,
      mirrored ? canvas.width-cut : 0, 0, cut, canvas.height);
    if (cut < canvas.width) ctx.drawImage(video, mirrored ? 0 : sourceCut, 0, w-sourceCut, h,
      mirrored ? 0 : cut, 0, canvas.width-cut, canvas.height);
    if (mirrored) ctx.resetTransform();
  }

  function resize() {
    const pixels = Math.round(stage.clientWidth * Math.min(devicePixelRatio || 1, 2));
    const width = Math.min(2560, pixels);
    if (width > 0 && canvas.width !== width) {
      canvas.width = width;
      canvas.height = Math.round(width * 9/16);
    }
    draw();
  }

  function update() {
    if (playing && visible && video.hasAttribute('src')) video.play().catch(() => {});
    else video.pause();
  }

  new ResizeObserver(resize).observe(stage);
  const loadAhead = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return;
    video.src = video.dataset.src;
    loadAhead.disconnect();
    update();
  }, {rootMargin:'160px 0px'});
  loadAhead.observe(stage);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    update();
  }).observe(stage);
  video.addEventListener('loadeddata', resize);
  video.addEventListener('seeked', draw);
  video.addEventListener('ended', () => { playing = false; draw(); });
  video.addEventListener('error', () => {
    if (replay) {
      replay.disabled = true;
      replay.textContent = replay.dataset.error;
    }
    if (error) error.hidden = false;
  });
  replay?.addEventListener('click', () => {
    playing = true;
    video.currentTime = 0;
    update();
  });

  if ('requestVideoFrameCallback' in video) {
    const onFrame = () => {
      draw();
      video.requestVideoFrameCallback(onFrame);
    };
    video.requestVideoFrameCallback(onFrame);
  } else {
    const tick = () => {
      if (video.paused) return;
      draw();
      requestAnimationFrame(tick);
    };
    video.addEventListener('play', () => requestAnimationFrame(tick));
  }

  range.addEventListener('input', draw);
  const drag = event => {
    const rect = stage.getBoundingClientRect();
    range.value = Math.max(0, Math.min(100, (event.clientX - rect.left) * 100 / rect.width));
    range.dispatchEvent(new Event('input'));
  };
  range.addEventListener('pointerdown', event => {
    if (!event.isPrimary || event.button !== 0) return;
    event.preventDefault();
    range.focus({preventScroll:true});
    range.setPointerCapture(event.pointerId);
    drag(event);
  });
  range.addEventListener('pointermove', event => {
    if (range.hasPointerCapture(event.pointerId)) drag(event);
  });
})();
