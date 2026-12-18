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
if(fields.length===3){
 const note=document.createElement('p');
 fields[0].parentElement.before(note);
 note.textContent='기기에서만 처리합니다. 선택한 사진은 공고에 자동 등록되지 않습니다. 등록하려면 공개 HTTPS 주소를 입력하세요.';
 let enabled=false;
 async function optimize(f){
  if(f.size>10485760 || !['image/jpeg','image/png','image/webp'].includes(f.type))throw Error();
  const img=await createImageBitmap(f);
  try{
   if(img.width*img.height>20000000)throw Error();
   const canvas=document.createElement('canvas');
   for(let side=1280;side>=240;side=Math.floor(side*.75)){
    const ratio=Math.min(1,side/Math.max(img.width,img.height));
    canvas.width=Math.max(1,Math.round(img.width*ratio));
    canvas.height=Math.max(1,Math.round(img.height*ratio));
    canvas.getContext('2d').drawImage(img,0,0,canvas.width,canvas.height);
    for(const q of [.86,.74,.62]){
     const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/webp',q));
     if(!blob||blob.type!=='image/webp')throw Error();
     if(blob.size<=100000)return blob;
    }
   }
   throw Error();
  }finally{img.close()}
 }
 const slots=fields.map((field,i)=>{
  const box=document.createElement('div'),image=new Image(),file=document.createElement('input');
  const status=document.createElement('span'),save=document.createElement('a');
  const slot={field,file,blob:null,objectURL:null,version:0};
  box.className='photo18';field.parentElement.after(box);
  file.dataset.preview185=i;file.type='file';file.accept='image/jpeg,image/png,image/webp';file.hidden=true;
  status.role='status';save.textContent='WebP 내려받기';save.download='photo-'+(i+1)+'.webp';
  image.referrerPolicy='no-referrer';image.alt='사진 미리보기';image.onerror=()=>image.hidden=true;
  slot.draw=()=>{
   if(slot.objectURL)URL.revokeObjectURL(slot.objectURL);
   slot.objectURL=slot.blob?URL.createObjectURL(slot.blob):null;
   const src=slot.objectURL||field.value.trim();
   image.hidden=!/^(https:\/\/|blob:|\/photo\/)/.test(src);
   if(!image.hidden)image.src=src;
   save.hidden=!slot.blob;
   if(slot.blob)save.href=slot.objectURL;else save.removeAttribute('href');
   status.textContent=slot.blob?Math.ceil(slot.blob.size/1000)+'KB · '+(enabled?'등록 예정':'기기 전용'):'';
  };
  slot.select=async f=>{
   if(!f)return;
   const current=++slot.version;
   status.textContent='변환 중…';
   try{
    const blob=await optimize(f);
    if(current!==slot.version)return;
    slot.blob=blob;
    if(enabled)field.value='';
    slot.draw();
   }catch{
    if(current===slot.version)status.textContent='10MB 이하 JPG·PNG·WebP 사진을 확인하세요.';
   }
  };
  file.onchange=()=>{slot.select(file.files[0]);file.value=''};
  field.oninput=()=>{slot.version++;slot.blob=null;slot.draw()};
  const swap=j=>{
   const t=slots[j];slot.version++;t.version++;
   if(enabled||(!slot.blob&&!t.blob))[field.value,t.field.value]=[t.field.value,field.value];
   [slot.blob,t.blob]=[t.blob,slot.blob];slot.draw();t.draw();
  };
  box.append(image,file,btn('사진 선택',()=>{file.removeAttribute('capture');file.click()}),
   btn('카메라 촬영',()=>{file.setAttribute('capture','environment');file.click()}),
   btn('삭제',()=>{if(!slot.blob||enabled)field.value='';field.oninput()}),status,save);
  if(i)box.append(btn('대표로',()=>swap(0)),btn('앞으로',()=>swap(i-1)));
  box.ondragover=e=>e.preventDefault();
  box.ondrop=e=>{e.preventDefault();if(e.dataTransfer.files.length===1)slot.select(e.dataTransfer.files[0])};
  slot.draw();return slot;
 });
 const form=fields[0].form;
 if(form.dataset.guest!=='1')fetch('/photo-options').then(r=>r.json()).then(r=>{
  if(!r.enabled||slots.some(s=>s.version))return;
  enabled=true;
  note.textContent='사진을 선택하거나 끌어 놓으세요. 공고 제출 시 최적화한 사진만 전송됩니다.';
  form.addEventListener('formdata',e=>{
   slots.forEach((s,i)=>{if(s.blob)e.formData.set('upload'+i,s.blob,'photo.webp')});
  });
 }).catch(()=>{});
}
})();
