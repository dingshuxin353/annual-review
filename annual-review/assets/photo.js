// The colour wash and the type are sampled at different resolutions.
// Small changes in light stay visible even when a face spans only a few rows.
function typesetPhoto(image,cols,rows,w,h){
  const print=layer(w,h),g=print.getContext('2d'),rnd=random(2905);
  const dx=w/cols;
  const light=(data,i)=>.26*data[i]+.63*data[i+1]+.11*data[i+2];
  function sample(width,height){
    const c=layer(width,height),p=c.getContext('2d');
    p.imageSmoothingQuality='high';
    p.drawImage(image,0,0,width,height);
    return {c,p,pixels:p.getImageData(0,0,width,height)}
  }
  const base=sample(cols,rows).pixels.data;
  const wash=sample(4*cols,6*rows);
  const paint=wash.pixels.data;
  for(let i=0;i<paint.length;i+=4){
    const u=(i/4%wash.c.width+.5)/wash.c.width,v=(floor(i/4/wash.c.width)+.5)/wash.c.height;
    const r=paint[i],green=paint[i+1],b=paint[i+2];
    const l=light(paint,i);
    const detail=.42*(l-light(base,4*(floor(v*rows)*cols+floor(u*cols))));
    paint[i]=r+.15*(r-l)+7+detail;
    paint[i+1]=green+.15*(green-l)+3+detail;
    paint[i+2]=b+.13*(b-l)+16*(1-l/255)+detail;
    paint[i+3]=255*ease((brushEdge(u,v)-.01)/.17)*(.77-.13*l/255)
  }
  wash.p.putImageData(wash.pixels,0,0);
  g.drawImage(wash.c,0,0,w,h);
  const stride=2*cols;
  function letters(scale,cells){
    const across=cols*scale,down=rows*scale;
    const grey=i=>light(cells,i);
    g.font='600 '+dx*1.56/scale+'px "SFMono-Regular",Menlo,Consolas,"Liberation Mono",monospace';
    g.textAlign='center';g.textBaseline='middle';
    for(let y=0;y<down;y++)for(let x=0;x<across;x++){
      if(fine[floor(y/scale)*cols+floor(x/scale)]!==(scale===2))continue;
      const u=(x+.5)/across,v=(y+.5)/down,i=4*(y*across+x);
      const fade=ease((brushEdge(u,v)+.02)/.16);
      if(rnd()>fade**.62)continue;
      const l=grey(i),near=x&&x<across-1&&y&&y<down-1?
        (grey(i-4)+grey(i+4)+grey(i-across*4)+grey(i+across*4))*.25:l;
      const depth=clamp((252-l+.65*(near-l))/229+.08*(rnd()-.5));
      const chars=ramps[round((ramps.length-1)*depth**.93)];
      const ink=inkFor(l,(cells[i]-cells[i+2])*.35,(2*cells[i+1]-cells[i]-cells[i+2])*.13,rnd());
      g.fillStyle=inks[ink];
      g.globalAlpha=fade**.45*(.34+.65*depth**.64)*(scale===2 ? .79 : 1);
      const loose=(1-fade)*dx*2;
      g.fillText(chars[floor(rnd()*chars.length)],u*w+loose*(rnd()-.5),v*h+loose*(rnd()-.5))
    }
  }
  // Split high-contrast cells into four smaller glyphs to keep eyes and contours legible.
  const detail=sample(stride,2*rows).pixels.data;
  const contrast=Array.from({length:cols*rows},(_,index)=>{
    const i=(floor(index/cols)*stride+index%cols)*8;
    const a=light(detail,i),b=light(detail,i+4),c=light(detail,i+stride*4),d=light(detail,i+stride*4+4);
    return max(a,b,c,d)-min(a,b,c,d)
  });
  const fine=contrast.map((range,i)=>{
    if(range>24)return true;
    const x=i%cols,near=(x ? contrast[i-1] : 0)+(x<cols-1 ? contrast[i+1] : 0);
    return near+(contrast[i-cols]||0)+(contrast[i+cols]||0)>106
  });
  letters(1,base);
  letters(2,detail);
  return print
}

function loadPhoto(photo){
  const img=new Image();
  return new Promise((resolve,reject)=>{
    img.onload=()=>resolve(img);
    img.onerror=()=>reject(new Error('无法读取所选照片'));
    img.src=photo.src
  })
}
async function photoSource(photo,protect){
  const img=await loadPhoto(photo);
  const ratio=min(1,1920/max(img.naturalWidth,img.naturalHeight));
  const w=round(img.naturalWidth*ratio),h=round(img.naturalHeight*ratio);
  const c=layer(w,h),g=c.getContext('2d');
  g.drawImage(img,0,0,w,h);
  if(protect){
    for(const [x,y,sw,sh] of photo.masks){
      const sample=layer(5,5);
      sample.getContext('2d').drawImage(c,x*w,y*h,w*sw,h*sh,0,0,5,5);
      g.imageSmoothingEnabled=false;
      g.drawImage(sample,floor(x*w),floor(y*h),Math.ceil(sw*w)+1,Math.ceil(sh*h)+1)
    }
  }
  return c
}
function asType(c,width){
  const cols=min(131,max(46,round(width/7.8))),h=round(c.height*width/c.width);
  const rows=max(1,round(h/width*cols*.67));
  return typesetPhoto(c,cols,rows,width,h)
}
async function mountPhoto(node,photo,protect){
  const b=button(node,'');b.className='portrait';b.ariaLabel=photo.alt;b.setAttribute('aria-pressed','false');
  const source=await photoSource(photo,protect);
  if(!b.isConnected)return;
  const art=asType(source,min(1280,source.width,round(1600*source.width/source.height)));
  const frame=put(b,'span');frame.style.aspectRatio=source.width+'/'+source.height;
  frame.style.width='min(100%, '+(source.width/source.height*52)+'svh)';
  frame.append(source,art);
  b.onclick=()=>b.setAttribute('aria-pressed',b.getAttribute('aria-pressed')!=='true');
  b.onpointerleave=e=>{if(e.pointerType==='mouse')b.setAttribute('aria-pressed','false')};
}
