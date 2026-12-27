// Print on a fixed page. Preview size, display scale and animation time cannot change the layout.
const postcards=(()=>{
  const W=1080,H=1440,cx=W/2;
  const css=getComputedStyle(document.documentElement);
  const serif=css.getPropertyValue('--song'),roman=css.getPropertyValue('--roman');
  const ink='#302835',sepia='#9c4e25',muted='#695e62',navy='#3b4769';
  const linen='#fffaf1',peach='#ffe0bd',lilac='#e1e0f2',mist='#d6e8f2';
  const twinkle=new Path2D('M0 -11 Q.95 -1.1 9 0 Q1 .85 0 11 Q-.95 1 -9 0 Q-1 -1 0 -11');

  function star(g,x,y,r,color,rays=false){
    g.save();g.translate(x,y);g.scale(r/11,r/11);g.fillStyle=color;g.fill(twinkle);
    if(rays){
      g.strokeStyle=color;g.lineWidth=.92;g.beginPath();
      for(let i=0;i<24;i++){
        g.moveTo(0,14);g.lineTo(0,i%3?17:22);g.rotate(PI/12)
      }
      g.stroke()
    }
    g.restore()
  }
  function rule(g,x,y,end,color){
    g.fillStyle=color;g.fillRect(x,y,end-x,1.5)
  }
  function paper(g,a,b){
    g.fillStyle=linen;g.fillRect(0,0,W,H);
    for(const [x,y,color] of [[880,50,a],[135,1350,b]]){
      const light=g.createRadialGradient(x,y,0,x,y,1050);
      light.addColorStop(0,color);light.addColorStop(1,color+'00');
      g.fillStyle=light;g.fillRect(0,0,W,H)
    }
    const tile=layer(256,256),pen=tile.getContext('2d'),rnd=random(732);
    const grain=pen.createImageData(256,256);
    for(let i=0;i<grain.data.length;i+=4)grain.data[i+3]=rnd()*10;
    pen.putImageData(grain,0,0);
    g.fillStyle=g.createPattern(tile,'repeat');g.fillRect(0,0,W,H)
  }
  function printer(g,caption){
    // Center on the printed ink, including the raised digits in italic type.
    return (str,y,size,opts={})=>{
      const {x=cx,color=ink,align='center',font=serif,style='',limit=946}=opts;
      g.font=(style+' '+size+'px '+font).trim();
      g.textAlign=align;g.textBaseline='alphabetic';g.fillStyle=color;
      const box=g.measureText(str);
      g.fillText(str,x,y+(box.actualBoundingBoxAscent-box.actualBoundingBoxDescent)/2,limit);
      caption.push(str)
    }
  }

  function paragraph(g,write,text,center,largest,smallest,maxLines,color){
    let rows,size=largest;
    const characters=Array.from(text.replace(/\s+/g,' '));
    for(;size>=smallest;size-=2){
      g.font=size+'px '+serif;
      const width=g.measureText(characters.join('')).width;
      const count=Math.ceil(width/875);
      const goal=count>1?min(888,width/count+size*.7):890;
      rows=[''];
      for(const c of characters){
        const i=rows.length-1;
        if(rows[i]&&g.measureText(rows[i]+c).width>goal&&!/[，。；！？、”）」]/.test(c))rows.push(c);
        else rows[i]+=c
      }
      if(rows.length<=maxLines||size<=smallest)break
    }
    rows.forEach((row,i)=>write(row.trim(),center+(i-(rows.length-1)/2)*size*1.45,size,{color,limit:924}))
  }
  async function print(i,image){
    const card=book.cards[i],caption=[];
    const canvas=layer(W,H),g=canvas.getContext('2d');
    const write=printer(g,caption);
    paper(g,...[[peach,lilac],[mist,peach],[lilac,mist]][i%3]);
    write(String(book.year),85,37,{x:80,align:'left',font:roman,style:'italic',color:sepia});
    write(card.title,85,30,{color:sepia,limit:610});
    write(digits(i+1)+' / '+digits(book.cards.length),85,29,{x:1000,align:'right',font:roman,style:'italic',color:sepia});
    rule(g,80,143,1000,'#9c4e2559');
    const [hero,...rest]=card.facts||[];
    function figure(fact,x,y,size,limit){
      const unit=fact.unit?.trim()||'';
      const fontSize=/[\u3400-\u9fff]/.test(fact.value)?size*.74:size;
      g.font='italic '+fontSize+'px '+roman;
      const digits=g.measureText(fact.value).width;
      const small=max(25,round(size*.3));
      g.font=small+'px '+serif;
      const suffix=unit?g.measureText(unit).width+size*.14:0;
      const scale=min(1,limit/(digits+suffix));
      const left=x-(digits+suffix)*scale/2;
      write(fact.value,y,fontSize*scale,{x:left,align:'left',font:roman,style:'italic',color:navy,limit});
      if(unit)write(unit,y+scale*(fontSize-small)*.32,small*scale,{x:x*2-left,align:'right',color:navy,limit})
    }
    paragraph(g,write,card.headline,319,72,42,3,ink);
    const bottom=hero?792:1040;
    if(card.photo){
      const source=image||await photoSource(card.photo,true);
      const width=min(930,round(1100*source.width/source.height));
      const frame=asType(source,width),scale=min(930/frame.width,(bottom-455)/frame.height);
      const w=frame.width*scale,h=frame.height*scale;
      g.drawImage(frame,cx-w/2,(bottom+455-h)/2,w,h);
      caption.push(card.photo.alt)
    }else drawMotif(g,card.art,60,455,W-120,bottom-455,1.8,1);
    if(hero){
      figure(hero,cx,rest.length?863:894,rest.length?128:168,878);
      write(hero.label,rest.length?961:1010,33,{color:sepia});
      const gap=920/rest.length;
      rest.forEach((fact,k)=>{
        const x=80+(k+.5)*gap;
        figure(fact,x,1042,50,gap-18);
        write(fact.label,1098,28,{color:muted,x,limit:gap-16})
      })
    }
    paragraph(g,write,card.caption,hero?1220:1180,37,31,3,ink);
    rule(g,80,1333,1000,'#9c4e2559');
    if(card.source){
      write(card.source,1379,21,{x:80,align:'left',color:muted,limit:670});
      write(book.signature,1379,24,{x:1000,align:'right',color:sepia,limit:213})
    }else{
      star(g,cx-194,1378,12,sepia,true);
      star(g,cx+194,1378,12,sepia,true);
      write(book.signature,1378,26,{color:sepia,limit:300})
    }
    return {name:digits(i+1)+'.jpg',description:caption.join('，'),jpeg:canvas.toDataURL('image/jpeg',.94).split(',')[1]}
  }
  return {titles:book.cards.map(c=>c.title),print}
})();

