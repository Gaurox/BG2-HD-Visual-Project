document.querySelectorAll('[data-paired-loop]').forEach(stage => {
  const video = stage.querySelector('video');
  const canvas = stage.querySelector('canvas');
  const range = stage.querySelector('.compare-range');
  const control = stage.closest('article').querySelector('[data-loop-toggle]');
  const context = canvas.getContext('2d', {alpha: false});
  const {width, height} = canvas;
  let enabled = !matchMedia('(prefers-reduced-motion: reduce)').matches;
  let visible = false;
  const fps = 30;
  const frames = [];
  let loading = false;
  let ready = false;
  let request = 0;
  let start = 0;
  let elapsed = 0;
  let current = 0;
  let stride = height;

  function draw() {
    const frame = frames[current];
    if (!frame) return;
    const split = Math.round(width * Number(range.value) / 100);
    if (split > 0) context.drawImage(frame, 0, stride, split, height, 0, 0, split, height);
    if (split < width) {
      const right = width - split;
      context.drawImage(frame, split, 0, right, height, split, 0, right, height);
    }
  }

  function tick(now) {
    const index = Math.floor((elapsed + Math.max(0, now - start)) * fps / 1000) % frames.length;
    if (index !== current) {
      current = index;
      draw();
    }
    request = requestAnimationFrame(tick);
  }

  function update() {
    control.textContent = enabled ? control.dataset.pauseLabel : control.dataset.playLabel;
    if (visible && enabled && ready && !request) {
      start = performance.now();
      request = requestAnimationFrame(tick);
    } else if (request && (!visible || !enabled)) {
      elapsed += performance.now() - start;
      cancelAnimationFrame(request);
      request = 0;
    }
  }

  function waitForVideo(event, action) {
    return new Promise((resolve, reject) => {
      const cleanup = () => {
        video.removeEventListener(event, done);
        video.removeEventListener('error', fail);
      };
      const done = () => { cleanup(); resolve(); };
      const fail = () => { cleanup(); reject(video.error); };
      video.addEventListener(event, done);
      video.addEventListener('error', fail);
      action();
    });
  }

  async function loadFrames() {
    try {
      await waitForVideo('loadeddata', () => {
        video.preload = 'auto';
        video.load();
      });
      const count = Math.round(video.duration * fps);
      stride = video.videoHeight / 2;
      if (count < 2 || video.videoWidth !== width || stride !== height + (height % 2)) {
        throw new Error('Unexpected video geometry');
      }
      for (let i = 0; i < count; i++) {
        if (i > 0) await waitForVideo('seeked', () => {
          video.currentTime = (i + .25) / fps;
        });
        const frame = document.createElement('canvas');
        frame.width = width;
        frame.height = stride * 2;
        frame.getContext('2d', {alpha: false}).drawImage(video, 0, 0);
        frames.push(frame);
        if (i === 0) draw();
      }
      ready = true;
      update();
    } catch {
      control.textContent = control.dataset.errorLabel;
      control.disabled = true;
    }
  }

  range.addEventListener('input', draw);
  control.addEventListener('click', () => {
    enabled = !enabled;
    update();
  });
  update();

  const observer = new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    if (visible && !loading) {
      loading = true;
      loadFrames();
    }
    update();
  }, {rootMargin: '120px'});
  observer.observe(stage);
});
