(()=>{
const ref=document.querySelector('#ref18');
if(ref){
 document.querySelector('#share18').onclick=async()=>{try{await navigator.share({title:'체험단 설계소',url:ref.value})}catch{ref.select()}};
 document.querySelector('#banner18').onclick=()=>{
  const c=document.createElement('canvas');c.width=900;c.height=260;
  const g=c.getContext('2d');g.fillStyle='#ede7ff';g.fillRect(0,0,900,260);g.fillStyle='#423273';g.font='bold 46px sans-serif';g.fillText('✦ 체험단 설계소에서 함께해요',44,95);
  g.font='23px sans-serif';g.fillText('친구 초대 · 가입 인증 후 PRO 체험 혜택',44,156);g.font='16px sans-serif';g.fillText(ref.value,44,214);
  const a=document.createElement('a');a.download='review-lab.png';a.href=c.toDataURL();a.click();
 };
}
const fields=[...document.querySelectorAll('.lab17 input[type=text][name^=photo]')];
const btn=(label,fn)=>{const b=document.createElement('button');b.type='button';b.textContent=label;b.onclick=fn;return b};
if(fields.length===4 && fields[0].form.dataset.guest!=='1'){
 const slots=fields.map((field,i)=>{
  const box=document.createElement('div'),image=new Image(),file=document.createElement('input');
  box.className='photo18';field.parentElement.after(box);
  file.type='file';file.name='upload'+i;file.accept='image/jpeg,image/png,image/webp';file.hidden=true;
  image.referrerPolicy='no-referrer';image.alt='사진 미리보기';image.onerror=()=>image.hidden=true;
  let blob;
  const draw=()=>{
    if(blob)URL.revokeObjectURL(blob);
    const src=file.files.length?(blob=URL.createObjectURL(file.files[0])):field.value.trim();
    image.hidden=!/^(https:\/\/|blob:|\/photo\/)/.test(src);
    if(!image.hidden)image.src=src;
  };
  file.onchange=()=>{if(file.files[0]?.size>10485760){alert('사진은 최대 10MB입니다.');file.value=''}if(file.files.length)field.value='';draw()};
  field.onchange=()=>{file.value='';draw()};
  const swap=j=>{const t=slots[j];[field.value,t.field.value]=[t.field.value,field.value];const a=file.files,b=t.file.files;file.files=b;t.file.files=a;draw();t.draw()};
  const camera=btn('카메라 촬영',()=>{file.setAttribute('capture','environment');file.click()});
  const choose=btn('사진 선택',()=>{file.removeAttribute('capture');file.click()});
  camera.hidden=choose.hidden=true;
  box.append(image,file,choose,camera,btn('삭제',()=>{field.value=file.value='';draw()}));
  if(i)box.append(btn('대표로',()=>swap(0)),btn('앞으로',()=>swap(i-1)));
  box.ondragover=e=>e.preventDefault();
  box.ondrop=e=>{e.preventDefault();if(!choose.hidden&&e.dataTransfer.files.length===1){file.files=e.dataTransfer.files;file.onchange()}};
  draw();return {file,field,draw,choose,camera};
 });
 fetch('/photo-options').then(r=>r.json()).then(r=>{
  for(const s of slots)s.choose.hidden=s.camera.hidden=!r.enabled;
  fields[0].parentElement.insertAdjacentText('beforebegin',r.enabled?'사진을 끌어 놓거나 선택하세요. 장당 10MB, 최대 4장입니다.':'현재 사진은 공개 HTTPS 주소로 등록할 수 있습니다.');
 }).catch(()=>{});
}
})();