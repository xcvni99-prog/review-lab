(() => {
  const code = document.getElementById('invite160');
  if (!code) return;
  const label = document.getElementById('benefit160');
  const check = document.getElementById('check160');
  let revision = 0;
  code.addEventListener('input', () => {
    revision++;
    label.textContent = code.value.trim() ? '코드 확인을 눌러 혜택을 확인하세요.' : '';
  });
  check.addEventListener('click', async () => {
    const current = ++revision;
    if (!code.value.trim()) {
      label.textContent = '초대코드를 입력하세요.';
      return;
    }
    label.textContent = '확인 중…';
    try {
      const response = await fetch('/invite/check?' + new URLSearchParams({invite:code.value.trim()}));
      if (!response.ok) throw Error();
      const result = await response.json();
      if (current === revision) label.textContent = result.message;
    } catch {
      if (current === revision) label.textContent = '확인하지 못했습니다. 잠시 후 다시 시도하세요.';
    }
  });
})();
