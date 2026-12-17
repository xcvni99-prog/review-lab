(() => {
  const marker = document.querySelector('[data-visit153]');
  if (!marker) return;
  function record() {
    if (document.visibilityState !== 'visible') return;
    document.removeEventListener('visibilitychange', record);
    const source = new URLSearchParams(location.search).get('src');
    const data = new URLSearchParams({
      csrf: marker.dataset.token,
      source: ['home','direct','external','share','qr','saved'].includes(source) ? source : 'other'
    });
    fetch(marker.dataset.visit153, {method:'POST', body:data, keepalive:true}).catch(()=>{});
  }
  document.addEventListener('visibilitychange',record);
  record();
})();
