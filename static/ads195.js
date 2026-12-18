(() => {
  let queue = Promise.resolve();
  document.querySelectorAll('.s195').forEach(box => {
    const cards = Array.from(box.querySelectorAll('article'));
    const controls = box.querySelector('.top195 div');
    let page = 0;
    function show(delta) {
      const size = Number(getComputedStyle(box).getPropertyValue('--columns')) || 1;
      const perPage = size === 3 && box.classList.contains("reviewers195") ? 6 : size;
      const pages = Math.ceil(cards.length / perPage);
      page = (page + delta + pages) % pages;
      controls.hidden = pages < 2;
      controls.querySelector('span').textContent = (page + 1) + ' / ' + pages;
      cards.forEach((card,i) => card.hidden = Math.floor(i/perPage) !== page);
    }
    let playing = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const play = controls.querySelector('.play195');
    function setPlay(value) {
      playing = value;
      play.textContent = value ? '자동 넘김 끄기' : '자동 넘김 켜기';
    }
    setPlay(playing);
    controls.querySelectorAll('button[aria-label]').forEach((button,i) => button.onclick = () => {
      setPlay(false);
      show(i ? 1 : -1);
    });
    play.onclick = () => setPlay(!playing);
    setInterval(() => {
      if (!playing || controls.hidden || document.hidden || box.matches(':hover') ||
          box.querySelector('article:focus-within')) return;
      const bounds = box.getBoundingClientRect();
      if (bounds.top < innerHeight / 2 && bounds.bottom > innerHeight / 2) show(1);
    },8000);
    show(0);
    window.addEventListener('resize', () => show(0));
    if (!window.IntersectionObserver) return;
    const timers = new Map();
    const observer = new IntersectionObserver(entries => entries.forEach(({target,intersectionRatio}) => {
      clearTimeout(timers.get(target));
      if (intersectionRatio < 0.5 || document.hidden) return;
      timers.set(target,setTimeout(() => {
        if (document.hidden || target.hidden) return;
        observer.unobserve(target);
        const id = target.querySelector('[data-aid]').dataset.aid;
        queue = queue.then(() => fetch('/ads/'+id+'/view',{
          method:'POST',body:new URLSearchParams({csrf:box.dataset.token})
        })).catch(() => {});
      },1000));
    }),{threshold:[0.5]});
    document.addEventListener('visibilitychange',() => {
      timers.forEach(clearTimeout);
      observer.disconnect();
      if (!document.hidden) cards.forEach(c => observer.observe(c));
    });
    cards.forEach(c => observer.observe(c));
  });
})();
