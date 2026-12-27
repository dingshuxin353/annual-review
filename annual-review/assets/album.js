// JPEG pages are already compressed. Store them in a standard ZIP without any external service.
async function albumZip(pages){
  const crcTable=Uint32Array.from({length:256},(_,n)=>{
    for(let j=0;j<8;j++)n=(n>>>1)^((n&1)?0xedb88320:0);
    return n
  });
  function header(length,values){
    const bytes=new Uint8Array(length),view=new DataView(bytes.buffer);
    for(const [at,value,size] of values){
      if(size===4)view.setUint32(at,value,true);
      else view.setUint16(at,value,true)
    }
    return bytes
  }
  const files=[],directory=[],today=new Date();
  const date=(today.getFullYear()-1980)<<9|(today.getMonth()+1)<<5|today.getDate();
  let offset=0;
  for(const {name,blob} of pages){
    const filename=new TextEncoder().encode(name);
    let crc=0xffffffff;
    for(const b of new Uint8Array(await blob.arrayBuffer()))crc=(crc>>>8)^crcTable[(crc^b)&255];
    const metadata=[[4,20],[6,0x800],[12,date],[14,~crc,4],[18,blob.size,4],[22,blob.size,4],[26,filename.length]];
    const entry=header(30,[[0,0x04034b50,4],...metadata]);
    files.push(entry,filename,blob);
    const index=header(46,[[0,0x02014b50,4],[4,20],[42,offset,4]]);
    index.set(entry.subarray(4),6);
    directory.push(index,filename);
    offset+=entry.length+filename.length+blob.size
  }
  const size=directory.reduce((n,part)=>n+part.length,0);
  const end=header(22,[[0,0x06054b50,4],[8,pages.length],[10,pages.length],[12,size,4],[16,offset,4]]);
  return new Blob([...files,...directory,end],{type:'application/zip'})
}

function setupAlbum({titles,print}){
  const preview=el('proof-image'),state=el('proof-state');
  const single=el('save-card'),all=el('save-album');
  const pages=[],thumbs=titles.map((name,i)=>{
    const b=button(el('thumbnails'),'');
    b.setAttribute('aria-label',digits(i+1)+' '+name);
    b.onclick=()=>select(i);
    return b
  });
  let current=0,rendering=false;
  const bundleLabel='打包下载 '+titles.length+' 张';
  all.textContent=bundleLabel;
  function select(i){
    current=(i+titles.length)%titles.length;
    thumbs.forEach((b,k)=>b.setAttribute('aria-pressed',k===current));
    const item=pages[current];
    preview.hidden=!item;state.hidden=!!item;
    if(!item){
      single.removeAttribute('href');
      return
    }
    preview.src=single.href=item.url;
    preview.alt=item.description;
    single.download=item.name
  }
  async function build(){
    if(rendering||all.hasAttribute('href'))return;
    rendering=true;
    all.textContent=bundleLabel;
    state.textContent='正在排版…';
    try{
      await document.fonts.ready;
      for(let i=pages.length;i<titles.length;i++){
        const {jpeg,...item}=await print(i);
        const bytes=Uint8Array.from(atob(jpeg),c=>c.charCodeAt(0));
        item.blob=new Blob([bytes],{type:'image/jpeg'});
        const thumb=new Image();
        item.url=thumb.src=URL.createObjectURL(item.blob);
        thumb.alt='';
        pages.push(item);
        thumbs[i].append(thumb);
        if(current===i)select(i)
      }
      all.href=URL.createObjectURL(await albumZip(pages))
    }catch(error){
      console.error(error);
      state.textContent='图片生成失败，请关闭后重试。';
      all.textContent='请关闭后重试'
    }finally{rendering=false}
  }
  el('share').onclick=()=>{
    album.showModal();
    select(current);
    build()
  };
  el('close-album').onclick=()=>album.close();
  album.onclick=e=>{if(e.target===album)album.close()};
  album.onkeydown=e=>{
    if(e.key!=='ArrowRight'&&e.key!=='ArrowLeft')return;
    e.preventDefault();
    select(current+(e.key==='ArrowRight'?1:-1));
    if(e.target.closest('#thumbnails'))thumbs[current].focus()
  };
  let start;
  preview.addEventListener('touchstart',e=>{start=e.touches.length===1?e.touches[0]:null},{passive:true});
  preview.addEventListener('touchend',e=>{
    if(!start)return;
    const dx=e.changedTouches[0].clientX-start.clientX,dy=e.changedTouches[0].clientY-start.clientY;
    if(abs(dx)>max(40,abs(dy)*1.4))select(current+(dx<0?1:-1));
    start=null
  },{passive:true})
}

async function exportAlbum(){
  const images=await Promise.all(book.cards.map(c=>c.photo?photoSource(c.photo,true):null));
  await document.fonts.ready;
  document.body.replaceChildren();
  for(let i=0;i<book.cards.length;i++){
    const item=await postcards.print(i,images[i]);
    put(document.body,'pre',item.jpeg,'jpeg')
  }
}
if(!book.pages&&location.hash==='#export'){
  exportAlbum().catch(e=>{document.body.textContent=e.message})
}else{
  setupAlbum(postcards);
  el('save-album').download=book.year+'-分享图.zip';
  if(book.pages)document.querySelector('.tools').prepend(el('share'));
  else{
    el('close-album').hidden=el('share').hidden=true;
    album.oncancel=e=>e.preventDefault();
    album.onclick=null;
    el('share').click()
  }
}

