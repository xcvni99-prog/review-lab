(() => {
 const run=document.getElementById('audit190');
 if(!run)return;
 const results=document.getElementById('results190');
 const note=text=>{const p=document.createElement('p');p.textContent=text;results.append(p)};
 const get=path=>fetch(path,{credentials:'omit',redirect:'error',signal:AbortSignal.timeout(12000)});
 run.onclick=async()=>{
  run.disabled=true;
  results.replaceChildren();
  try{
   const map=new DOMParser().parseFromString(await (await get('/sitemap.xml')).text(),'application/xml');
   const paths=[...map.getElementsByTagName('loc')].map(n=>new URL(n.textContent).pathname);
   const sample=new Set(['/','/direct','/research','/brands/guide','/bloggers','/campaigns']);
   for(const prefix of ['/research/','/campaigns/item/','/campaign/','/campaigns/region/','/campaigns/channel/','/campaigns/category/']){
    const path=paths.find(x=>x.startsWith(prefix));if(path)sample.add(path);
   }
   const links=new Set(),titles=new Set(),descriptions=new Set();
   for(const path of sample){
    try{
     const res=await get(path);
     const doc=document.implementation.createHTMLDocument('');
     doc.documentElement.innerHTML=await res.text();
     const desc=doc.querySelector('meta[name=description]')?.content;
     const canonical=doc.querySelector('link[rel=canonical]')?.getAttribute('href');
     const warnings=[];
     if(!doc.title||titles.has(doc.title))warnings.push('제목 누락·중복');
     if(!desc||descriptions.has(desc))warnings.push('설명 누락·중복');
     if(canonical!=='https://review-lab.onrender.com'+path)warnings.push('대표 주소 확인');
     if(!doc.querySelector('h1'))warnings.push('제목 구조 확인');
     if(!doc.querySelector('script[type="application/ld+json"]'))warnings.push('구조화 데이터 확인');
     titles.add(doc.title);descriptions.add(desc);
     note([path,res.status,...warnings].join(' · '));
     for(const a of doc.querySelectorAll('main a[href]')){
      const url=new URL(a.getAttribute('href'),location.origin+path);
      if(url.origin===location.origin && /^\/(campaigns(?:\/|$)|campaign\/\d+$|research(?:\/|$)|bloggers$|brands\/guide$|direct$|plans$)/.test(url.pathname)&&!sample.has(url.pathname))links.add(url.pathname);
     }
    }catch{note(path+' 응답 확인 필요')}
   }
   for(const path of [...links].slice(0,20)){
    try{const res=await fetch(path,{method:'HEAD',credentials:'omit',signal:AbortSignal.timeout(12000)});if(!res.ok)note(path+' · '+res.status)}catch{note(path+' 연결 확인 필요')}
   }
   note('점검 종료 · 내부 링크 '+Math.min(links.size,20)+'건');
  }catch{note('사이트맵 요청을 확인하세요.')}finally{run.disabled=false}
 };
})();