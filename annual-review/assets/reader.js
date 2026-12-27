const host=el('letter'),stage=el('stage'),pages=book.pages;
const chapters=[];
for(const [i,p] of pages.entries()){
  let ch=chapters[chapters.length-1];
  if(!ch||ch.title!==p.chapter){
    ch={title:p.chapter,start:i,entries:[],art:p.art};
    chapters.push(ch)
  }
  ch.entries.push(i);p.section=ch
}
let paused=matchMedia('(prefers-reduced-motion:reduce)').matches,protect=true;
let current=-2,lastPage=0,time=0,entered=0,paint=null;
const hasMasks=pages.some(p=>p.photo?.masks.length);
const motion=el('motion'),privacy=el('privacy');
privacy.hidden=!hasMasks;
function syncControls(){
  host.classList.toggle('still',paused);
  motion.textContent=paused?'▷':'Ⅱ';
  motion.title=paused?'播放动画':'暂停动画';
  motion.setAttribute('aria-label',motion.title);
  privacy.textContent=protect?'隐私已开':'隐私已关';
  privacy.setAttribute('aria-pressed',protect)
}
motion.onclick=()=>{paused=!paused;syncControls();paint?.(0)};
privacy.onclick=()=>{protect=!protect;syncControls();render(current)};
const tile=layer(140,140),pen=tile.getContext('2d'),paper=pen.createImageData(140,140);
for(let i=3;i<paper.data.length;i+=4)paper.data[i]=floor(255*rng());
pen.putImageData(paper,0,0);
host.style.setProperty('--grain','url('+tile.toDataURL()+')');
syncControls();

function choose(node,items,callback,initial=0,style='choices'){
  const group=put(node,'div',null,style);
  const buttons=items.map((item,i)=>button(group,item.label,()=>select(i)));
  function select(i){
    buttons.forEach((b,k)=>b.setAttribute('aria-pressed',k===i));
    callback(items[i],i)
  }
  select(initial);
  return {buttons,group,select}
}
function note(node,text){
  node.textContent=text||'';
  if(!paused)node.animate([{opacity:.18,transform:'translateY(5px)'},{opacity:1,transform:'none'}],{duration:440})
}
function motif(node,kind){
  const c=put(node,'canvas',null,'etching');
  c.setAttribute('aria-hidden','true');
  let changed=time,point=null;
  c.onpointermove=e=>{
    const box=c.getBoundingClientRect();
    point={x:e.clientX-box.left,y:e.clientY-box.top,strength:1}
  };
  paint=dt=>{
    const {g,w,h}=surface(c);
    if(point)point.strength*=Math.exp(-dt*3);
    if(point?.strength<.02)point=null;
    drawMotif(g,kind,0,0,w,h,time,paused?1:ease(.34+(time-changed)*1.25),point)
  };
  return next=>{if(next!==kind){kind=next;changed=time}paint(0)}
}
function intro(a){
  const sun=put(a,'span',null,'sun');
  sun.innerHTML='<svg viewBox="-28 -28 56 56" aria-hidden="true"><path fill="currentColor" d="M0 -15Q1 -2 12 0Q1 2 0 15Q-1 2 -12 0Q-1 -2 0 -15"/>'+Array.from({length:24},(_,i)=>'<path stroke="currentColor" d="M0 17V'+(i%3?21:26)+'" transform="rotate('+(15*i)+')"/>').join('')+'</svg>';
  const p=book.intro;
  if(p.lead)put(a,'p',p.lead,'lead');
  put(a,'h1',p.title);
  if(p.body)put(a,'p',p.body,'body');
  const start=button(a,'翻开你的 '+book.year+'　 →',()=>go(chapters.length>1?-1:0));
  start.className='forward';
  paint=()=>{
    const progress=clamp((time-entered)/12);
    start.style.setProperty('--read',paused?0:progress);
    if(!paused&&progress>=1&&document.activeElement!==start)start.click()
  }
}
function menu(a){
  a.classList.add('menu');
  put(a,'h1',book.year);
  const active=chapters.indexOf(pages[lastPage].section);
  const change=motif(a,chapters[active].art);
  const links=put(a,'nav',null,'choices');
  links.setAttribute('aria-label','章节目录');
  const list=chapters.map((ch,i)=>{
    const b=button(links,ch.title,()=>go(ch.start));
    b.onpointerenter=e=>{if(e.pointerType==='mouse')select(i)};
    b.onfocus=()=>select(i);
    return b
  });
  function select(i){
    list.forEach((b,k)=>b.setAttribute('aria-pressed',k===i));
    change(chapters[i].art)
  }
  select(active)
}
function story(a,p){
  a.classList.add('pair');
  const plate=put(a,'div',null,'plate');
  if(p.photo)mountPhoto(plate,p.photo,protect).catch(()=>{plate.textContent='照片无法显示'});
  else motif(plate,p.art);
  const copy=put(a,'div');
  if(p.lead)put(copy,'p',p.lead,'lead');
  put(copy,'h1',p.title);
  if(p.body)put(copy,'p',p.body,'body');
  if(p.items){
    const holder=put(copy,'div'),quote=put(copy,'blockquote');
    choose(holder,p.items,item=>note(quote,item.text))
  }
}
function number(node,value,unit){
  node.textContent=value;
  if(unit)put(node,'i',unit);
  const fraction=min(1,7/(String(value).length+(unit||'').length*.27));
  node.style.fontSize='calc(var(--large, clamp(54px,min(9.3vw,14svh),142px)) * '+fraction+')'
}
function calendar(c,series,selection,started){
  const {g,w,h,d}=surface(c);
  if(!w||h<=24)return;
  const offset=new Date(Date.UTC(series.year,0,1)).getUTCDay();
  const columns=Math.ceil((offset+series.levels.length)/7);
  const pitch=min(w/columns,(h-24)/7),size=round(pitch*.79*d)/d;
  const x0=(w-pitch*columns)/2,y0=(h-pitch*7-21)/2;
  const shades=['#ded9d8','#c1c6d8','#959fbd','#707da4','#505b83','#343c62'];
  const copper=['','#f0cba9','#e6a474','#d27b4d','#af5532','#84391f'];
  const {start,length}=selection;
  series.levels.forEach((level,i)=>{
    const col=floor((i+offset)/7),row=(i+offset)%7;
    const active=start!==undefined&&i>=start&&i<start+length;
    const progress=paused?1:ease((time-started+.05-col*.009)*1.65);
    const x=x0+(col+.5)*pitch-size/2;
    const y=y0+(row+.5)*pitch-size/2+(1-progress)*pitch*.5;
    const glow=paused?1:.96+.04*sin(.44*col+.68*row-time*1.5);
    g.globalAlpha=progress*(level<0?.55:level===0?.85:glow);
    g.fillStyle=active?copper[level]:shades[max(0,level)];
    g.beginPath();
    g.roundRect(round(x*d)/d,round(y*d)/d,size,size,size*.19);g.fill()
  });
  g.globalAlpha=1;
  g.font='italic '+min(17,max(10,pitch*.89))+'px Baskerville,Georgia,serif';
  g.textAlign='center';g.textBaseline='middle';g.fillStyle='#756661';
  for(let month=0;month<12;month++){
    const first=(Date.UTC(series.year,month,1)-Date.UTC(series.year,0,1))/86400000;
    const x=x0+pitch*(floor((first+offset)/7)+.5);
    g.fillText(digits(month+1),max(9,x),y0+pitch*7+14)
  }
}
function figures(a,p){
  const profile=p.profile;
  const series=profile?.calendar;
  const main=put(a,'div');
  function show(annual){
    paint=null;
    main.replaceChildren();
    const rows=annual?series.choices:profile?.facts||p.facts;
    const big=put(main,'div',null,'number');
    let entry=rows[0];
    if(annual){
      const c=put(main,'canvas',null,'activity'),start=time;
      c.setAttribute('role','img');c.setAttribute('aria-label',series.coverage+'。浅灰表示缺少记录，颜色越深用量越高。');
      paint=()=>calendar(c,series,entry,start)
    }else motif(main,p.art);
    const options=put(main,'div'),copy=put(main,'div',null,'note');
    const {buttons}=choose(options,rows,item=>{
      entry=item;
      number(big,item.value,item.unit);
      const detail=item.note||p.body;
      copy.hidden=!detail;
      if(detail)note(copy,detail);
      paint?.(0)
    },0,'statlist choices');
    buttons.forEach((b,i)=>{
      const item=rows[i];b.replaceChildren();
      const value=put(b,'span');put(value,'b',item.value);
      if(item.unit)put(value,'i',' '+item.unit);
      put(b,'span',item.label)
    });
    const source=annual?series.coverage:profile?.source;
    if(source)put(main,'small',source);
    paint?.(0)
  }
  if(series&&profile.facts.length){
    choose(a,[{label:series.year+' 年记录'},{label:'个人资料累计'}],(_,i)=>show(!i));
    a.append(main)
  }else show(!!series)
}
function bars(a,p){
  const high=max(...p.items.map(i=>i.value));
  const big=put(a,'div',null,'number'),holder=put(a,'div'),copy=put(a,'div',null,'note');
  const {buttons}=choose(holder,p.items,item=>{
    number(big,item.value.toLocaleString(),p.unit);
    note(copy,item.label+(item.note?'　'+item.note:''))
  },p.items.findIndex(item=>item.value===high),'bars');
  buttons.forEach((b,i)=>{
    const item=p.items[i];b.textContent='';
    b.setAttribute('aria-label',item.label+' '+item.value+' '+p.unit);
    b.style.setProperty('--ratio',item.value/(high||1));put(b,'i');put(b,'span',item.label)
  });
  if(p.body)put(a,'small',p.body)
}
const ids=['intro','home',...pages.map((_,i)=>'page-'+(i+1))];
const home=chapters.length>1?-1:-2;
const fromHash=()=>max(-2,ids.indexOf(location.hash.slice(1))-2);
function go(i){
  if(i===current)return;
  history.pushState(null,'','#'+ids[i+2]);render(i)
}
function render(i){
  if(i===-1&&home===-2)i=0;
  current=i;paint=null;entered=time;
  const p=pages[i],ch=p?.section;
  const view=i===-2?'intro':i===-1?'home':p.kind;
  host.dataset.view=view;
  const head=el('home'),back=el('back'),next=el('next'),dots=el('dots');
  head.textContent=ch?(home===-1?'←  目录':'←  序言'):i===-1?'←  序言':'';
  head.disabled=i===-2;head.onclick=()=>go(i===-1?-2:home);
  el('where').textContent=ch?digits(chapters.indexOf(ch)+1)+'  ─  '+ch.title:'';
  back.hidden=next.hidden=i<0;dots.replaceChildren();
  stage.replaceChildren();
  const a=put(stage,'article',null,view);
  if(i===-2)intro(a);
  else if(i===-1)menu(a);
  else{
    lastPage=i;
    back.textContent='←  '+(i>0?(pages[i-1].section===ch?'上一页':pages[i-1].chapter):home===-1?'目录':'序言');
    next.textContent=i+1===pages.length?(home===-1?'回到目录':'重读序言')+'  ↗':(pages[i+1].section===ch?'下一页':pages[i+1].chapter)+'  →';
    back.onclick=()=>go(i===0?home:i-1);
    next.onclick=()=>go(i+1===pages.length?home:i+1);
    if(ch.entries.length>1)ch.entries.forEach(j=>{
      const b=button(dots,i===j?'✦':'·',()=>go(j));b.ariaLabel=pages[j].title;
      if(i===j)b.setAttribute('aria-current','page')
    });
    if(['metrics','usage','chart'].includes(view)){
      if(p.lead)put(a,'small',p.lead);
      put(a,'p',p.title,'lead');
      if(view==='chart')bars(a,p);else figures(a,p)
    }else story(a,p)
  }
  stage.scrollTop=0;
  paint?.(0)
}
window.addEventListener('hashchange',()=>render(fromHash()));
window.addEventListener('resize',()=>paint?.(0));
document.addEventListener('keydown',e=>{
  if(album?.open||e.defaultPrevented||e.altKey||e.metaKey||e.ctrlKey)return;
  if(e.key==='Escape'&&current>=0)go(home);
  if(e.key==='ArrowRight')go(current===-2?(home===-1?-1:0):current+1<pages.length?current+1:home);
  if(e.key==='ArrowLeft'&&current>-2)go(current===0?home:current-1)
});
let finger;
stage.addEventListener('touchstart',e=>{finger=e.touches.length===1&&!e.target.closest('button')?e.touches[0]:null},{passive:true});
stage.addEventListener('touchend',e=>{
  if(!finger||current<0)return;
  const dx=e.changedTouches[0].clientX-finger.clientX,dy=e.changedTouches[0].clientY-finger.clientY;
  if(abs(dx)>max(44,abs(dy)*1.5))el(dx>0?'back':'next').click();
  finger=null
},{passive:true});
let last=0;
function tick(now){
  const dt=min(.08,(now-last)/1000);
  if(dt>=.032){
    last=now;
    if(!paused&&!album?.open){time+=dt;paint?.(dt)}
  }
  requestAnimationFrame(tick)
}
render(fromHash());requestAnimationFrame(tick);
