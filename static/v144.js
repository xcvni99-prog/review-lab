(() => {
  const main = document.querySelector('main');
  if (!main) return;
  const deadline = main.querySelector('.community-form input[name=deadline]');
  if (deadline) {
    const buttons = main.querySelectorAll('[data-deadline]');
    function sync() {
      const preset = Array.from(buttons).some(b => b.dataset.deadline === deadline.value);
      buttons.forEach(b => b.setAttribute('aria-pressed', String(b.dataset.deadline === (preset ? deadline.value : ''))));
    }
    buttons.forEach(b => b.addEventListener('click', () => {
      if (b.dataset.deadline) deadline.value = b.dataset.deadline;
      else { deadline.focus(); try { deadline.showPicker?.(); } catch {} }
      sync();
    }));
    deadline.addEventListener('change', sync);
    sync();
  }
  main.querySelectorAll('table').forEach(table => {
    if (table.parentElement.children.length === 1 && getComputedStyle(table.parentElement).overflowX === 'auto') return;
    const box = document.createElement('div');
    box.className = 'rl-scroll';
    box.tabIndex = 0;
    box.setAttribute('role', 'region');
    box.setAttribute('aria-label', table.caption?.innerText || '표 가로 스크롤');
    table.before(box);
    box.append(table);
  });
  const labels = {q:'검색어',source:'플랫폼',channel:'채널',kind:'유형',mode:'정렬 방식',tab:'공고 분류',view:'보기 방식'};
  main.querySelectorAll('input[placeholder],select').forEach(el => {
    if (!el.labels?.length && !el.hasAttribute('aria-label') && !el.hasAttribute('aria-labelledby')) {
      const label = labels[el.name] || el.placeholder || el.options?.[0]?.text;
      if (label) el.setAttribute('aria-label', label);
    }
  });
  if (location.pathname === '/external') {
    const key = 'rl144-favorite';
    try {
      const state = JSON.parse(sessionStorage.getItem(key));
      sessionStorage.removeItem(key);
      if (state && Date.now()-state.time < 20000 && main.querySelector('.rl-success')) {
        requestAnimationFrame(() => window.scrollTo(0,state.y));
      }
    } catch {}
    main.querySelectorAll('form[action="/external/favorite"]').forEach(f => f.addEventListener('submit', () => {
      try { sessionStorage.setItem(key,JSON.stringify({time:Date.now(),y:scrollY})); } catch {}
    }));
  }
  main.addEventListener('submit', e => {
    const form = e.target;
    if (form.method !== 'post' || e.defaultPrevented || !form.matches('.community-form, .v111-preset, [action="/external/favorite"]')) return;
    if (form.hasAttribute('aria-busy')) { e.preventDefault(); return; }
    form.setAttribute('aria-busy','true');
  });
  window.addEventListener('pageshow', () => main.querySelectorAll('form[aria-busy]').forEach(f => f.removeAttribute('aria-busy')));
})();
