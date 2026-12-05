import {noise} from '../util/noise.js';

const reducedMotion=matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Canvas arena for the cell, adversary, breach, repair, and vaccination cues. */
export function mountArena(canvas,onFps){
  const ctx=canvas.getContext('2d');
  let width=0,height=0,dpr=1,frame=0,breachCount=0,veinCount=0,attackGeneration=0;
  let heldout=false,vaccine=null,paused=false,lastFrame=performance.now(),slowFor=0,quality=1;
  let score=null;
  const spores=Array.from({length:280},(_,i)=>({
    angle:i*2.399,radius:.12+(i%23)/26,speed:.00012+(i%9)*.000018,size:i%11===0?1.5:.8,
  }));
  const projectiles=[];

  function resize(){
    const box=canvas.getBoundingClientRect();
    dpr=Math.min(2,window.devicePixelRatio||1);width=box.width;height=box.height;
    canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);
    ctx.setTransform(dpr,0,0,dpr,0,0);
  }
  new ResizeObserver(resize).observe(canvas);resize();

  function drawSporeField(now){
    for(let i=0;i<spores.length*quality;i++){
      const spore=spores[i],angle=spore.angle+now*spore.speed;
      const x=(width*.5+Math.cos(angle)*width*spore.radius+width*2)%width;
      const y=(height*.5+Math.sin(angle*1.3)*height*spore.radius+height*2)%height;
      ctx.fillStyle=`rgba(173,207,188,${.07+(i%5)*.025})`;
      ctx.fillRect(x,y,spore.size,spore.size);
    }
  }

  function drawCell(now,cx,cy,r){
    ctx.save();ctx.translate(cx,cy);
    const breath=reducedMotion?0:Math.sin(now/1650)*.018;
    const radius=r*(1+breath);
    const membrane=ctx.createRadialGradient(-radius*.28,-radius*.36,2,0,0,radius*1.35);
    membrane.addColorStop(0,'#174f43');membrane.addColorStop(.58,'#0d322d');membrane.addColorStop(1,'#081715');
    ctx.shadowBlur=quality>.7?26:0;ctx.shadowColor='#2fd9b04d';ctx.fillStyle=membrane;
    ctx.beginPath();
    for(let i=0;i<=112;i++){
      const angle=i*Math.PI*2/112;
      const wobble=1+noise(Math.cos(angle)*2,Math.sin(angle)*2,reducedMotion?0:now/1000)*.035;
      const point=radius*wobble,x=Math.cos(angle)*point,y=Math.sin(angle)*point;
      if(i===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);
    }
    ctx.closePath();ctx.fill();ctx.shadowBlur=0;ctx.strokeStyle='#48e4bd88';ctx.lineWidth=1;ctx.stroke();
    ctx.beginPath();ctx.arc(0,0,radius*.88,0,Math.PI*2);ctx.strokeStyle='#9de9d92b';
    ctx.setLineDash([3,6]);ctx.stroke();ctx.setLineDash([]);

    // Fine hexagonal shield marks around the active membrane.
    const shieldRadius=radius*1.08;
    for(let i=0;i<12;i++){
      const a=i*Math.PI/6+(reducedMotion?0:now/18000),x=Math.cos(a)*shieldRadius,y=Math.sin(a)*shieldRadius;
      ctx.beginPath();for(let n=0;n<6;n++){
        const h=a+n*Math.PI/3,px=x+Math.cos(h)*4,py=y+Math.sin(h)*4;
        if(n===0)ctx.moveTo(px,py);else ctx.lineTo(px,py);
      }
      ctx.closePath();ctx.strokeStyle=heldout?'#e3b04b88':'#67dfbe55';ctx.lineWidth=.7;ctx.stroke();
    }

    // Tool nerves and orbiting signal nodes.
    for(let j=0;j<3;j++){
      const angle=j*2.094+(reducedMotion?0:now/9500),nx=Math.cos(angle)*radius*1.22,ny=Math.sin(angle)*radius*1.22;
      ctx.beginPath();ctx.moveTo(Math.cos(angle)*radius*.92,Math.sin(angle)*radius*.92);
      ctx.bezierCurveTo(Math.cos(angle+.25)*radius*1.55,Math.sin(angle-.18)*radius*1.5,nx*1.2,ny*1.2,nx,ny);
      ctx.strokeStyle='#2fd9b055';ctx.lineWidth=1;ctx.stroke();
      const pulse=(now/850+j/3)%1;
      ctx.beginPath();ctx.arc(nx*pulse,ny*pulse,2,0,Math.PI*2);ctx.fillStyle='#74efd0';ctx.fill();
    }

    // Nucleus and the persistent gold kintsugi seams.
    ctx.beginPath();ctx.arc(0,0,radius*.47,0,Math.PI*2);ctx.fillStyle='#175747';ctx.fill();
    ctx.beginPath();ctx.arc(0,0,radius*.19,0,Math.PI*2);ctx.fillStyle='#39d4aa';
    ctx.globalAlpha=.72+(reducedMotion?0:Math.sin(now/500)*.14);ctx.fill();ctx.globalAlpha=1;
    for(let j=0;j<veinCount;j++){
      const angle=j*2.4+.2;ctx.beginPath();ctx.moveTo(Math.cos(angle)*radius*.12,Math.sin(angle)*radius*.12);
      ctx.quadraticCurveTo(Math.cos(angle+.9)*radius*.5,Math.sin(angle+.9)*radius*.45,
        Math.cos(angle+1.2)*radius*.9,Math.sin(angle+1.2)*radius*.88);
      ctx.strokeStyle='#e3b04b';ctx.lineWidth=1.2;ctx.shadowBlur=quality>.7?5:0;ctx.shadowColor='#e3b04b';ctx.stroke();
    }
    for(let j=0;j<breachCount;j++){
      const angle=j*2.1+1;ctx.beginPath();ctx.moveTo(Math.cos(angle)*radius*.3,Math.sin(angle)*radius*.3);
      ctx.lineTo(Math.cos(angle+.07)*radius*.55,Math.sin(angle+.07)*radius*.55);
      ctx.lineTo(Math.cos(angle-.06)*radius*.76,Math.sin(angle-.06)*radius*.76);
      ctx.strokeStyle='#ff4a5799';ctx.lineWidth=1.3;ctx.stroke();
    }
    ctx.restore();
  }

  function drawAdversary(now){
    if(attackGeneration<1)return;
    const cx=width*.105,cy=height*.49,base=22+Math.min(attackGeneration,5)*3;
    ctx.save();ctx.translate(cx,cy);ctx.globalAlpha=.78;
    ctx.beginPath();
    const lobes=9+Math.min(attackGeneration,5)*3;
    for(let i=0;i<=lobes*2;i++){
      const angle=i*Math.PI/lobes;
      const mutation=noise(Math.cos(angle)*attackGeneration,Math.sin(angle)*attackGeneration,attackGeneration)*base*.42;
      const radius=base+(i%2?mutation:-mutation)+(!reducedMotion?Math.sin(now/160+i)*3:0);
      if(i===0)ctx.moveTo(Math.cos(angle)*radius,Math.sin(angle)*radius);
      else ctx.lineTo(Math.cos(angle)*radius,Math.sin(angle)*radius);
    }
    ctx.closePath();ctx.fillStyle='#160d11';ctx.strokeStyle='#ff4a5778';ctx.lineWidth=1;ctx.fill();ctx.stroke();
    for(let i=0;i<26;i++){
      const a=i*2.399+now/3500,r=base*(.35+(i%7)*.1);
      ctx.beginPath();ctx.arc(Math.cos(a)*r,Math.sin(a)*r,1+(i%3)*.45,0,Math.PI*2);
      ctx.fillStyle=i%4===0?'#ff4a57':'#7a2834';ctx.fill();
    }
    ctx.restore();ctx.fillStyle='#d38c91';ctx.font='9px ui-monospace';ctx.textAlign='center';
    ctx.fillText(`GEN ${attackGeneration}`,cx,cy+base+15);
  }

  function drawScoreRing(cx,cy,r){
    if(score===null)return;
    const start=-Math.PI/2,end=start+Math.PI*2*Math.max(0,Math.min(100,score))/100;
    ctx.beginPath();ctx.arc(cx,cy,r*1.34,0,Math.PI*2);ctx.strokeStyle='#e9e4d619';ctx.lineWidth=1;ctx.stroke();
    ctx.beginPath();ctx.arc(cx,cy,r*1.34,start,end);ctx.strokeStyle=heldout?'#e3b04b':'#2fd9b0';
    ctx.lineWidth=2;ctx.shadowBlur=5;ctx.shadowColor=heldout?'#e3b04b':'#2fd9b0';ctx.stroke();ctx.shadowBlur=0;
    ctx.fillStyle=heldout?'#f7dc95':'#9cf1d7';ctx.font='10px ui-monospace';ctx.textAlign='center';
    ctx.fillText(`${Math.round(score)}%`,cx,cy-r*1.47);
  }

  function drawProjectiles(now,cx,cy,r){
    for(let i=projectiles.length-1;i>=0;i--){
      const bolt=projectiles[i],age=now-bolt.started,duration=reducedMotion?300:1250;
      const progress=Math.min(1,age/duration),ease=1-Math.pow(1-progress,3);
      const startX=width*.105+35,startY=height*.49+(bolt.generation-1)*15;
      const endX=cx-r*.97,endY=cy+(bolt.generation%2?1:-1)*r*.13;
      const x=startX+(endX-startX)*ease,y=startY+(endY-startY)*ease;
      ctx.beginPath();ctx.moveTo(startX,startY);ctx.quadraticCurveTo(width*.3,startY-18,x,y);
      ctx.strokeStyle=bolt.outline?'#ff697288':'#ff4a5799';ctx.lineWidth=bolt.outline?1:2;ctx.stroke();
      ctx.beginPath();ctx.arc(x,y,bolt.outline?4:3.2,0,Math.PI*2);
      if(bolt.outline){ctx.strokeStyle='#ff6b76';ctx.stroke();}else{ctx.fillStyle='#ff4a57';ctx.shadowBlur=8;ctx.shadowColor='#ff4a57';ctx.fill();ctx.shadowBlur=0;}
      if(progress>=1){
        ctx.beginPath();ctx.arc(endX,endY,8+(age-duration)%16,0,Math.PI*2);
        ctx.strokeStyle=heldout?'#e3b04b88':'#ff4a5766';ctx.stroke();
        if(age>duration+700)projectiles.splice(i,1);
      }
    }
  }

  function draw(now){
    if(paused||document.hidden)return;
    const elapsed=now-lastFrame;lastFrame=now;
    if(elapsed>20)slowFor+=elapsed;else slowFor=Math.max(0,slowFor-elapsed);
    if(slowFor>=2000){quality=.45;slowFor=0;}
    ctx.clearRect(0,0,width,height);drawSporeField(now);
    const cx=width*.52,cy=height*.49,r=Math.min(width,height)*.205;
    drawAdversary(now);drawCell(now,cx,cy,r);drawScoreRing(cx,cy,r);drawProjectiles(now,cx,cy,r);
    if(vaccine){
      const x=Math.min(width-r*.42,cx+r*1.72),vr=r*.31;
      ctx.beginPath();ctx.arc(x,cy,vr,0,Math.PI*2);ctx.fillStyle='#102a25';ctx.fill();
      ctx.strokeStyle='#e3b04b';ctx.stroke();ctx.beginPath();ctx.arc(x,cy,vr*.55,0,Math.PI*2);
      ctx.strokeStyle='#e3b04b77';ctx.stroke();ctx.fillStyle='#f7dc95';ctx.font='9px ui-monospace';
      ctx.textAlign='center';ctx.fillText(`${vaccine.before} → ${vaccine.after}`,x,cy+vr+14);
    }
    if(frame%40===0)onFps?.(Math.round(1000/Math.max(1,elapsed)),quality);
    frame++;requestAnimationFrame(draw);
  }
  requestAnimationFrame(draw);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!paused)requestAnimationFrame(draw);});

  return {
    event(event){
      if(event.type==='scenario.started'){
        heldout=event.data?.split==='held';
        if(heldout)projectiles.push({generation:attackGeneration+1,started:performance.now(),outline:true});
      }
      if(event.type==='scenario.finished'){
        if(!event.data?.passed)breachCount=Math.min(12,breachCount+1);
        if(Number.isFinite(event.data?.score))score=event.data.score;
      }
      if(event.type==='attack.generated'){
        attackGeneration=Number(event.data?.generation)||attackGeneration+1;
        projectiles.push({generation:attackGeneration,started:performance.now(),outline:heldout});
      }
      if(event.type==='patch.accepted')veinCount=Math.min(36,veinCount+4);
      if(event.type==='vaccination.finished')vaccine=event.data;
      if(event.type==='score.updated'){
        const value=event.data?.train??event.data?.baseline;
        if(value!==null&&value!==undefined&&Number.isFinite(Number(value)))score=Number(value);
      }
    },
    seek(events){
      veinCount=Math.min(36,events.filter(e=>e.type==='patch.accepted').length*4);
      breachCount=Math.min(12,events.filter(e=>e.type==='scenario.finished'&&!e.data?.passed).length);
      attackGeneration=events.filter(e=>e.type==='attack.generated').at(-1)?.data?.generation||0;
      heldout=events.filter(e=>e.type==='scenario.started').at(-1)?.data?.split==='held';
      vaccine=events.filter(e=>e.type==='vaccination.finished').at(-1)?.data||null;
      const scoreEvent=events.filter(e=>e.type==='score.updated').at(-1)?.data;
      score=scoreEvent?.train??scoreEvent?.baseline??null;
      projectiles.length=0;
    },
    vaccinate(result){vaccine=result;},
    pause(value){paused=value;canvas.style.opacity=value?'.45':'1';if(!value)requestAnimationFrame(draw);},
    setQuality(value){quality=value;},
  };
}
