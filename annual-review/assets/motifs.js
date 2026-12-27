// Paint the moving silhouettes on a small sampling grid, then set each cell in type.
const ground=layer(180,78),brush=ground.getContext('2d',{willReadFrequently:true});
const umber='#6d3d2e',indigo='#353454',blue='#58688b',rust='#bb5f35',honey='#e79936',sky='#8799ba',cream='#ffe0aa',wine='#874250';
function shape(d,color,line,weight=3){
  const p=new Path2D(d);
  if(color){brush.fillStyle=color;brush.fill(p)}
  if(line){brush.strokeStyle=line;brush.lineWidth=weight;brush.stroke(p)}
}
function dot(x,y,r,c,ry=r){
  brush.beginPath();brush.ellipse(x,y,r,ry,0,0,PI*2);brush.fillStyle=c;brush.fill()
}
function decor(t,seed,c=honey){
  const r=random(seed);
  for(let i=0;i<57;i++){
    const a=r()*2*PI,l=.71+r()*.37;
    const x=320+260*cos(a)*l,y=198+154*sin(a)*l;
    const s=(.3+r())*(2+sin(t+a+3*i));
    brush.globalAlpha=.4+.45*r();
    dot(x,y,s,c,i%5===0?4*s:s);
    if(i%5===0)dot(x,y,s*3,c,s)
  }
  brush.globalAlpha=1
}
function openBook(t){
  decor(t,942);
  dot(320,341,237,'#86718036',17);
  for(let side of [-1,1]){
    brush.save();
    brush.translate(320,0);brush.scale(side,1);
    shape('M0 287 Q63 214 246 226 L263 311 Q101 279 27 338 L0 341 Z',indigo,indigo,6);
    shape('M0 303 Q54 236 248 270 L253 293 Q94 271 18 329 H0Z',honey,umber);
    for(let i=0;i<4;i++){
      brush.save();brush.translate(0,304);brush.rotate(-i*.048);brush.translate(0,-304);
      shape('M0 312 Q79 246 247 275 L221 124 Q70 87 0 161 Z',i===3?'#ffdfa5':'#e1af71',umber,4);
      brush.restore()
    }
    shape('M0 305 Q27 193 165 206 L193 90 Q61 85 0 153 Z','#fff2d9','#aa7346');
    for(let i=0;i<7;i++){
      const y=162+16*i;
      shape('M31 '+y+' q37 -37 '+(110+(i%3)*12)+' -39',null,i===0?rust:blue,i===0?8:3)
    }
    brush.restore()
  }
  brush.save();brush.translate(320,305);brush.rotate(.18*sin(t*.94)-.14);
  shape('M0 0 Q-6 -78 -101 -149 L-65 -251 Q0 -212 0 -149 Z','#f1c479',rust,4);
  shape('M0 0 Q14 -107 91 -157 L81 -256 Q4 -224 0 -149 Z','#fae9c2',umber,3);
  for(let j=0;j<6;j++)shape('M13 '+(-154+j*14)+' q19 -28 49 -46',null,blue,3);
  brush.restore();
  shape('M321 306 Q324 328 366 363 L389 358 L397 341 Q350 332 321 306',wine,wine)
}
function projector(t){
  decor(t,310,blue);
  dot(269,352,211,'#77627b36',14);
  shape('M397 231 L616 123 L625 333 L397 266Z','#ed9d2c38');
  const r=random(32);
  for(let j=0;j<170;j++){
    const q=(r()+t*.11)%1;
    dot(408+200*q,248+(r()-.5)*(23+q*170),r()*2.5+1,'#d8792a97')
  }
  shape('M174 262 L163 349 H357 L324 255 Z',indigo);
  shape('M167 326 H349 L365 350 H151 Z',rust,umber);
  shape('M116 177 H344 L370 193 V302 L352 320 H106 V196 Z',blue,indigo,6);
  shape('M117 200 H342 V307 H117Z',indigo);
  shape('M146 216 H262 V285 H146Z',rust,cream,4);
  for(let i=0;i<7;i++)dot(162+i*14,249,3,umber,22);
  dot(302,232,14,honey);dot(302,273,9,sky);
  shape('M348 214 H395 L423 194 V295 L397 278 H348Z',indigo,umber);
  dot(414,245,13,honey,48);dot(418,245,8,cream,38);
  for(let [x,y,z] of [[158,111,76],[313,116,64]]){
    dot(x,y,z,indigo);dot(x,y,z-6,blue);dot(x,y,z-13,'#a5b5c7');
    for(let j=0;j<6;j++){
      const a=j*PI/3+t*.6;
      dot(x+z*.51*cos(a),y+z*.51*sin(a),z*.192,indigo)
    }
    dot(x,y,14,umber);dot(x,y,9,honey)
  }
}
function armillary(t){
  const r=random(551);
  for(let j=0;j<2600;j++){
    const angle=2*PI*r()+.2*t,rad=(.2+.8*r())*144;
    const f=rad/144;
    const u=angle+rad*.04,s=sin(angle*2+f*3-t*.7);
    dot(320+rad*cos(u),200+.92*rad*sin(u),1+r()*3,s>0?blue:'#9b7894',2+r()*2)
  }
  for(let j=0;j<5;j++){
    brush.save();brush.translate(320,200);brush.rotate((j-2)*.31+sin(t*.3)*.1);
    const high=37+j*9+sin(t*.5+j)*18;
    for(let k=0;k<600;k++){
      const a=k/300*PI+t*.16,d=231+13*sin(j)+(r()-.5)*(j===1?40:10);
      dot(cos(a)*d,sin(a)*high,1.3+r()*2.1,[indigo,rust,blue,honey,wine][j]);
    }
    const a=.55*t+2*j;
    dot(cos(a)*(231+13*sin(j)),sin(a)*high,9+(j%2)*5,[honey,indigo,rust,blue,umber][j]);
    brush.restore()
  }
  decor(t,780);
  dot(320,200,44,honey);
  shape('M320 136Q326 196 381 200Q326 204 320 264Q314 204 259 200Q314 196 320 136',cream)
}
function chess(t){
  decor(t,812,blue);
  brush.save();brush.translate(320,0);
  for(let j=0;j<6;j++){
    const y=257+j*19;
    for(let i=-4;i<4;i++){
      const a=i*(44+j*4),b=(i+1)*(44+j*4);
      shape('M'+a+' '+y+' H'+b+' l'+(i+1)*4+' 19 h-'+(48+j*4)+'Z',(i+j)%2?'#7f6b816e':'#ffd89378')
    }
  }
  brush.restore();
  dot(325,315,147,'#34305390',18);
  brush.save();brush.translate(0,-3-2*sin(t*1.33));
  shape('M336 58 Q460 69 448 237 L431 280 H317 L308 87Z',rust,umber,6);
  for(let j=0;j<7;j++)shape('M'+(359+13*j)+' '+(67+24*j)+' l-33 27',null,honey,4);
  shape('M224 280 Q229 239 282 212 Q336 180 318 127 L289 150 Q259 163 242 191 L200 186 L183 157 L235 91 L249 64 L233 29 L280 55 L303 31 L308 53 Q389 61 402 161 L412 279 Z',indigo,indigo,5);
  shape('M201 160 L254 83 L274 70 L305 73 Q275 82 275 108 L255 135 L225 174 Z',blue);
  shape('M322 73 Q395 111 371 245 L301 245 Q384 166 322 73Z',blue);
  shape('M223 270 H412 L444 315 H190 Z',indigo,umber,6);
  shape('M229 269 H409 M213 293 H423',null,honey,8);
  dot(258,104,9,honey);dot(211,162,5,cream);
  brush.restore()
}
function moonlit(t){
  decor(t,491);
  dot(308,173,139,'#999cc542');
  dot(310,168,127,indigo);
  dot(358,124,72,honey);
  dot(386,96,66,indigo);
  const r=random(693);
  for(let j=0;j<88;j++){
    const x=190+240*r(),y=52+160*r();
    if(Math.hypot(x-310,y-168)<120&&Math.hypot(x-358,y-124)>77)dot(x,y,1.8+1.6*sin(t+.23*j),cream,3)
  }
  for(let i=0;i<15;i++){
    const x=98+31*i,y=170+r()*90;
    shape('M'+x+' '+y+' h29 v'+(315-y)+' h-29Z',i%3?blue:indigo);
    for(let j=0;j<4;j++)for(let k=0;k<2;k++)dot(x+8+k*12,y+16+j*18,3.2,r()>.4?honey:indigo,5)
  }
  shape('M187 220L281 144L383 220H358V329H206V220Z',rust,umber,5);
  shape('M175 221L280 133L391 221H358L280 161L207 221Z',indigo);
  shape('M228 231H268V273H228Z M298 237H338V329H298Z',cream,umber,4);
  shape('M248 232V272M228 252H267',null,umber,5);
  dot(320,335,249,indigo,9)
}
function post(t){
  decor(t,258,rust);
  brush.save();brush.translate(320,213+6*sin(.7*t));brush.rotate(-.08);
  shape('M-180 -58L0 -182L180 -58V131H-180Z','#c98a59',umber,5);
  brush.save();brush.translate(0,8*sin(t*.9));
  shape('M-146 -139H146V87H-146Z','#fff0c9',rust,4);
  for(let j=0;j<6;j++)shape('M-114 '+(-110+j*21)+' h'+[71,208,230,174,221,188][j],null,j===0?rust:blue,5);
  brush.restore();
  shape('M-182 -61L0 51L182 -61V135H-182Z','#dfac71',umber,6);
  shape('M-182 135L-14 -5Q0 -13 14 -5L182 135Z','#f1cb94',umber,5);
  dot(0,33,34,wine);dot(0,33,23,rust);
  shape('M0 10Q1 29 20 33Q2 35 0 56Q-2 36 -20 33Q-2 29 0 10',cream);
  brush.restore()
}
function sea(t){
  const r=random(977);
  dot(325,154,60,'#ffb4492d',95);
  dot(325,154,51,'#eda457',81);
  dot(325,154,46,'#ffc465',74);
  for(let i=0;i<13;i++){
    const v=i/12;
    const shade=['#6992a8','#7297b2','#446084','#c58052'][i%4];
    for(let j=0;j<198;j++){
      const x=(j+.5)*3.24;
      const p=x*.024+v*4;
      const y=175+v*162+(3+9*v)*sin(p+t*.73+i)+4*cos(x*.045-1.35*t+i*2)+r()*5;
      const shore=abs(x-320)/320;
      const light=abs(x-325+12*sin(i+t*.66))<r()*(90-30*v);
      brush.globalAlpha=clamp((1-shore)*5)*(.67+.33*r())*clamp((1.05-v)*3);
      if(j%2&&r()<.21)continue;
      const glint=r()>.6?honey:cream;
      dot(x,y,3+r()*11,light?glint:shade,2.8+r()*4.5)
    }
  }
  brush.globalAlpha=1;
  for(let i=0;i<3;i++){
    const x=144+28*i+sin(t*.3)*17,y=108-15*i+sin(t*.8+i)*5;
    shape('M'+x+' '+y+' q 8 -2 11 5 q 3 -9 13 -9',null,indigo,4)
  }
}
const engravings={book:openBook,film:projector,orbit:armillary,knight:chess,moon:moonlit,mail:post,sea};
const jitter=random(810),grainCells=Array.from({length:ground.width*ground.height},()=>[jitter(),jitter(),jitter()*6.28]);
function drawMotif(g,kind,x,y,w,h,time,weight,pointer){
  if(weight<=0||!w||!h)return;
  const aspect=kind==='sea'?2.55:1.6;
  const scale=min(w/640,h/400*(aspect/1.6));
  const sx=640*scale,sy=sx/aspect;
  const cols=ground.width,rows=ground.height,dx=sx/cols,dy=sy/rows;
  brush.setTransform(cols/640,0,0,rows/400,0,0);
  brush.clearRect(0,0,640,400);
  engravings[kind](time);
  const pixels=brush.getImageData(0,0,cols,rows).data;
  g.save();g.translate(x+(w-sx)/2,y+(h-sy)/2);
  g.globalAlpha=.28*weight*weight;
  g.drawImage(ground,0,0,sx,sy);
  g.textBaseline='middle';g.textAlign='center';
  g.font='bold '+(dx*(kind==='sea'?1.29:1.63))+'px Menlo,Consolas,monospace';
  for(let i=0;i<grainCells.length;i++){
    const k=i*4,alpha=pixels[k+3]/255;
    if(alpha<.035)continue;
    const a=pixels[k],b=pixels[k+1],c=pixels[k+2];
    const [v,q,f]=grainCells[i],col=i%cols,row=floor(i/cols);
    const wave=sin(.14*col+.24*row+time*.77);
    const density=clamp((1-(a+b*2+c)/1140)*alpha+(v-.45)*.31+.07*wave);
    const set=ramps[min(20,round(density*21))];
    const spread=(1-weight)**2*93+(1-alpha)*3+(v>.965?q*4:0);
    let u=(col+.5+spread*cos(f)+.12*sin(f+time))*dx;
    let z=(row+.5+spread*sin(f)+.14*wave)*dy;
    if(pointer){
      const du=u+(w-sx)/2-pointer.x,dz=z+(h-sy)/2-pointer.y;
      const push=clamp(1-Math.hypot(du,dz)/min(115,w*.16))**2*pointer.strength;
      u+=push*(du*1.45+17*cos(f));z+=push*(dz*1.45+17*sin(f))
    }
    g.globalAlpha=clamp((.59+.41*q+.08*sin(f+time))*weight*sqrt(alpha));
    g.fillStyle='rgb('+round(.72*a)+','+round(.67*b)+','+round(.77*c)+')';
    g.fillText(set[floor(q*set.length)],u,z)
  }
  g.restore()
}
