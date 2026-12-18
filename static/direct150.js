(() => {
  document.querySelectorAll('.copy17').forEach(b=>b.onclick=async()=>{
    const field=b.previousElementSibling.querySelector('input,textarea');
    try{await navigator.clipboard.writeText(field.value);b.textContent='복사 완료';}
    catch{field.select();b.textContent='선택된 내용을 직접 복사하세요';}
  });
  const transfer=document.querySelector('#transfer17');
  if(transfer) {
    const input=transfer.form.elements.keywords;
    const incoming=new URLSearchParams(location.hash.slice(1)).get('keyword');
    if(incoming && incoming.length<=100 && !input.value) input.value=incoming;
    transfer.onclick=()=>{
      const word=input.value.split(',')[0].trim();
      if(!word || word.length>100){input.focus();return;}
      window.open('https://keyword-lab.onrender.com/#reviewKeyword='+encodeURIComponent(word),'_blank','noopener,noreferrer');
    };
  }
  const share = document.querySelector('.d150-share');
  if (share) {
    share.querySelector('button').onclick = async () => {
      const input = share.querySelector('input'), status = share.querySelector('span');
      try {
        await navigator.clipboard.writeText(input.value);
        status.textContent = ' 주소를 복사했습니다.';
      } catch {
        input.select();
        status.textContent = ' 선택된 주소를 복사하세요.';
      }
    };
  }
  const form = document.querySelector('#wizard150');
  const mission=document.querySelector('#mission17');
  if(mission) mission.onclick=()=>{
    const f=mission.form.elements;
    const topic=f.category.value;
    const idea=/맛집|음식|카페/.test(topic)?'메뉴, 맛과 매장 분위기':/여행|숙박/.test(topic)?'동선, 시설과 예약 팁':/뷰티/.test(topic)?'사용 방법, 제형과 사용감':'체험 과정, 장단점과 활용 팁';
    if(!f.mission.value || confirm('기존 미션을 교체할까요?')) f.mission.value='제공받은 혜택을 글 첫 부분에 밝히고 '+idea+'을 직접 촬영한 사진과 함께 솔직하게 소개해 주세요.';
  };
  if (!form) return;
  const exhausted = form.dataset.quota === '0건';
  const guest = form.dataset.guest === '1';
  const key = 'campaign150';
  const field = name => form.elements.namedItem(name);
  const groups = [
    ['분야와 지역','category','channel','region'],
    ['혜택과 일정','benefit','reward','capacity','opens','closes'],
    ['신청 조건과 소개','minimum','conditions','title','description'],
    ['공고 미리보기']
  ];
  const names = groups.flatMap(g => g.slice(1));
  const make = (tag,text) => {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  };
  const action = (text,fn) => {
    const node = make('button',text);
    node.type = 'button';
    node.onclick = fn;
    return node;
  };
  let step = 0;
  const heading = make('h2',''), preview = make('div','');
  heading.tabIndex = -1;
  preview.className = 'd150-preview';
  const kind=field('kind'), sets=[...form.querySelectorAll('.lab17')];
  const extras=sets.flatMap(s=>[...s.querySelectorAll('[name]')]);
  form.prepend(heading);
  const submit=form.querySelector('button:not([type])');
  const val = k => field(k).value.trim();
  const generate = action('제목과 설명 자동 작성', () => {
    const title = '['+val('region')+'] '+val('category')+' '+val('channel')+' '+kind.value+' 체험단 '+val('capacity')+'명 모집';
    const description = [kind.value+' 체험단을 모집합니다.', '활동 채널 · '+val('channel'),
      '모집 기간 · '+val('opens')+' ~ '+val('closes'),
      val('benefit') && '제공 혜택 · '+val('benefit'), val('conditions') && '신청 조건 · '+val('conditions')].filter(Boolean).join('\n');
    if ((val('title') || val('description')) && !confirm('제목과 설명을 새로 작성할까요?')) return;
    field('title').value = title.slice(0,200);
    field('description').value = description;
  });
  field('title').parentElement.before(generate);
  const status = make('p','');
  status.setAttribute('role','status');
  const prev = action('이전',()=>show(step-1));
  const next = action('다음',()=>{
    field('closes').min = val('opens');
    if (extras.filter(e=>!e.closest("fieldset").hidden).every(e=>e.reportValidity()) && groups[step].slice(1).every(k=>field(k).reportValidity())) show(step+1);
  });
  for (const k of ['title','region','benefit','conditions','description'])
    field(k).maxLength = {title:200,region:100,description:8000}[k] || 2000;
  for (const k of ['minimum','reward','capacity']) field(k).max = 2147483647;
  const proceed = action('광고주 로그인 후 등록',()=>resume('login'));
  const join = action('광고주 가입 후 등록',()=>resume('register'));
  function resume(path) {
    try {
      sessionStorage.setItem(key,JSON.stringify({until:Date.now()+1800000,kind:kind.value,extra:extras.map(e=>e.type==="checkbox"?e.checked:e.value),
        values:Object.fromEntries(names.map(k=>[k,val(k)]))}));
    } catch {
      status.textContent = '임시 저장이 차단되어 이동하지 않았습니다. 브라우저 저장 권한을 확인하세요.';
      return;
    }
    location.assign('/'+path+'?role=advertiser&next='+encodeURIComponent('/campaign/new?resume=1'));
  }
  form.append(preview,status,prev,next,submit,proceed,join);
  submit.textContent = exhausted ? '이번 달 한도 소진' : '공고 등록';
  submit.disabled = exhausted;
  function show(index) {
    step = index;
    heading.textContent = (index+1)+' / 4　'+groups[index][0];
    sets.forEach(s=>s.hidden=Number(s.dataset.step)!==index);
    for (const k of names) field(k).parentElement.hidden = !groups[index].includes(k);
    generate.hidden = index!==2;
    prev.hidden = index===0;
    next.hidden = index===3;
    submit.hidden = guest || index!==3;
    proceed.hidden = join.hidden = !guest || index!==3;
    preview.hidden = index!==3;
    if (index===3) preview.replaceChildren(make('h3',val('title')),make('p',[val('category'),val('channel'),val('region')].join(' · ')),
      make('p','모집 '+val('capacity')+'명 · 원고료 '+Number(val('reward')).toLocaleString('ko-KR')+'원 · 최소 방문자 '+val('minimum')+'명'),
      make('p',val('opens')+' ~ '+val('closes')),make('p','혜택 · '+(val('benefit')||'미입력')),
      make('p','신청 조건 · '+(val('conditions')||'미입력')),make('p',val('description')),make('p',extras.filter(e=>e.value&&(e.type!=='checkbox'||e.checked)).map(e=>e.tagName==='SELECT'?e.selectedOptions[0].text:e.value).join(' · ')));
    if (document.activeElement !== document.body) heading.focus();
  }
  form.addEventListener('submit',e=>{
    if (guest || exhausted || step!==3) e.preventDefault();
    else submit.disabled = true;
  });
  window.addEventListener('pageshow',()=>submit.disabled=exhausted);
  let start = 0;
  if (!guest && new URLSearchParams(location.search).get('resume')==='1') {
    try {
      const draft = JSON.parse(sessionStorage.getItem(key));
      sessionStorage.removeItem(key);
      if (!draft || draft.until<Date.now()) throw Error();
      for (const k of names) field(k).value = draft.values[k];
      kind.value = draft.kind;
      if(draft.extra?.length===extras.length+1) draft.extra.splice(extras.findIndex(e=>e.name==='photo2')+1,1);
      extras.forEach((e,i)=>{if(draft.extra && draft.extra.length===extras.length) e[e.type==="checkbox"?"checked":"value"]=draft.extra[i];});
      if (form.checkValidity()) start = 3;
      status.textContent = '임시 작성한 내용을 확인한 뒤 등록하세요.';
    } catch {status.textContent = '같은 탭에서 복원할 수 있는 초안이 없습니다.';}
  }
  if (guest) {
    form.addEventListener('input',()=>{
      status.textContent = '로그인 또는 가입 버튼을 누르면 초안이 임시 저장됩니다.';
    });
  }
  show(start);
})();
