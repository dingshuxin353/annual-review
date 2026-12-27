function random(seed){
  return ()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
}
const rng=random(735);
const noiseField=Float32Array.from({length:256*256},()=>rng()-.5);
function noise(x,y){
  const X=floor(x),Y=floor(y),tx=ease(x-X),ty=ease(y-Y);
  const i=(Y&255)*256,j=((Y+1)&255)*256,a=X&255,b=(X+1)&255;
  return mix(mix(noiseField[i+a],noiseField[i+b],tx),mix(noiseField[j+a],noiseField[j+b],tx),ty);
}
function layer(w,h){
  const c=document.createElement('canvas');c.width=w;c.height=h;return c
}
function brushEdge(u,v){
  const x=abs(2*u-1),y=abs(2*v-1);
  const d=1-pow(pow(x,5.8)+pow(y,5.8),1/5.8);
  const rough=.095*noise(u*12,v*7)+.066*noise(u*39,v*22)+.043*noise(u*119,v*69);
  return d+rough*min(1,d*12)
}
function inkFor(l,w,g,rand){
  if(g>3&&l<176) return g>6?9:8;
  if(l<45)return rand<.80?0:1;
  if(w>22)return l>159?7:l>110?6:l>70?5:3;
  if(w>12)return l>151?5:l>93?4:2;
  if(w<0)return l<132?10:11;
  if(l>194)return w>5?14:11;
  if(l>144)return rand<.65?12:13;
  return rand<.43?1:2
}
const ramps=['.',"',",'·:',':-','~;','=+','/\\','ij!','lt1','rvc','nu2','zsx','oae','06q','pbd','HKN','&8','%$','#B','MW','@'];
const inks=['#232135','#312235','#442c36','#573734','#754134','#965320','#bc7527','#d5932f','#536044','#3d5544','#41516a','#596d87','#715b78','#90776e','#b89478'];
