'use strict';
const el=id=>document.getElementById(id);
const book=JSON.parse(el('book').textContent);
el('book').remove();
const {sin,cos,abs,sqrt,round,floor,min,max,pow,exp,PI}=Math;
const clamp=x=>min(1,max(0,x)),mix=(a,b,t)=>a+(b-a)*t;
const ease=t=>(t=clamp(t),t*t*(3-2*t));
const digits=n=>String(n).padStart(2,'0');
const album=el('album');
function put(node,kind,txt,cls){
  const tag=document.createElement(kind);
  if(cls)tag.className=cls;
  if(txt!=null)tag.textContent=txt;
  node.append(tag);
  return tag
}
function button(node,txt,fn){
  const b=put(node,'button',txt);
  b.type='button';
  if(fn)b.onclick=fn;
  return b
}
function surface(canvas){
  const d=min(2.5,window.devicePixelRatio||1),w=canvas.clientWidth,h=canvas.clientHeight;
  if(canvas.width!==round(w*d)||canvas.height!==round(h*d)){
    canvas.width=round(w*d);canvas.height=round(h*d)
  }
  const g=canvas.getContext('2d');
  g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,w,h);
  return {g,w,h,d}
}
