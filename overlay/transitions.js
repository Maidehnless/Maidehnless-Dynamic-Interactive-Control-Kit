"use strict";
(function(root){
 const active=new WeakMap();
 function frames(effect,enter){
  const normal={opacity:1,filter:"none",translate:"0 0",scale:"1",clipPath:"inset(0)"};
  const ends={fade:{opacity:0},blur:{opacity:0,filter:"blur(16px)"},slide:{opacity:0,translate:"-36px 0"},zoom:{opacity:0,scale:".88"},glitch:{opacity:0,clipPath:"inset(45% 0 45% 0)",translate:"14px 0",filter:"contrast(2) saturate(2)"},pixelate:{opacity:0,filter:"blur(5px) contrast(3)",clipPath:"inset(25% 0 25% 0)"}};
  const end={...normal,...ends[effect]};
  let f=[end,normal];
  if(effect==="glitch")f=[end,{...normal,opacity:.85,clipPath:"inset(10% 0 38% 0)",translate:"-8px 0"},{...normal,clipPath:"inset(32% 0 5% 0)",translate:"5px 0"},normal];
  if(effect==="pixelate")f=[end,{...normal,opacity:.6,filter:"blur(3px) contrast(2)"},normal];
  return enter?f:f.reverse();
 }
 function cancel(el){const old=active.get(el);if(old){old.cancel();active.delete(el);}}
 // Broadcast effects are explicit design choices, independent of desktop accessibility settings.
 let sequence=0;
 function cssFallback(el,f,duration,easing){
  const doc=el.ownerDocument||root.document;
  if(!doc?.head||!el.style)return null;
  const name="dickTransition"+(++sequence),sheet=doc.createElement("style");
  const kebab=k=>k.replace(/[A-Z]/g,m=>"-"+m.toLowerCase());
  sheet.textContent="@keyframes "+name+"{"+f.map((v,i)=>100*i/(f.length-1)+"%{"+Object.entries(v).map(([k,x])=>kebab(k)+":"+x).join(";")+"}").join("")+"}";
  doc.head.append(sheet);
  const previous=el.style.animation;
  let resolve,timer;const finished=new Promise(r=>{resolve=r;});
  el.style.animation=name+" "+duration+"ms "+easing+" both";
  timer=setTimeout(resolve,duration+30);
  return {finished,cancel(){clearTimeout(timer);el.style.animation=previous;sheet.remove();resolve();}};
 }
 function play(el,effect,enter,ms=350){
  cancel(el);
  if(!effect||effect==="none")return null;
  const f=frames(effect,enter),duration=Math.max(100,Math.min(2000,ms)),easing=effect==="glitch"||effect==="pixelate"?"steps(5,end)":"ease-in-out";
  let a=null;
  try{if(el.animate){a=el.animate(f,{duration,easing,fill:"both"});if(!a.finished){a.cancel();a=null;}}}catch{a=null;}
  if(!a)a=cssFallback(el,f,duration,easing);
  if(!a)return null;
  active.set(el,a);
  // Hold the final frame until the caller swaps content, hides or resets.
  return a.finished.catch(()=>{});
 }
 const api={frames,play,cancel};if(typeof module!=="undefined")module.exports=api;else root.CafeTransitions=api;
})(typeof window!=="undefined"?window:globalThis);
