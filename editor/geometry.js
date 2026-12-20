"use strict";
(function(root){
 const clamp=(v,a,b)=>Math.max(a,Math.min(b,v)),int=x=>Math.round(x),isText=l=>["title","artists","album","text"].includes(l.type);
 function normalize(l){if(isText(l)){l.h=l.size+2*(l.padding+l.border);l.minSize=Math.min(l.minSize,l.size);}if(l.type==="art")l.w=l.h=clamp(l.w,1,1440);return l;}
 const snap=(x,enabled)=>enabled?Math.round(x/10)*10:Math.round(x);
 function resize(l,corner,dx,dy,grid){
  let o={...l},left=corner.includes("l"),top=corner.includes("t");
  if(isText(o)){o.w=clamp(snap(l.w+(left?-dx:dx),grid),1,2560);o.x=clamp(left?l.x+l.w-o.w:l.x,-2560,2560);return normalize(o);}
  if(o.type==="art"){
   const delta=((left?-dx:dx)+(top?-dy:dy))/2;
   o.w=o.h=clamp(snap(l.w+delta,grid),1,1440);
  }else{
   o.w=clamp(snap(l.w+(left?-dx:dx),grid),1,2560);
   o.h=clamp(snap(l.h+(top?-dy:dy),grid),1,1440);
  }
  o.x=clamp(left?l.x+l.w-o.w:l.x,-2560,2560);o.y=clamp(top?l.y+l.h-o.h:l.y,-1440,1440);return o;
 }
 function scaleGroup(d,corner,dx,dy,grid){
  const p=d.preview,left=corner.includes("l"),top=corner.includes("t"),w=d.width,h=d.height;
  let f=1+((left?-dx:dx)*w+(top?-dy:dy)*h)/(w*w+h*h);
  let low=Math.max(40/w,32/h),high=Math.min(2560/w,1440/h);
  for(const l of d.layers){
   for(const [k,max] of [["w",l.type==="art"?1440:2560],["h",1440],["size",300],["minSize",300],["radius",720],["border",100],["padding",200],["speed",400],["x",2560],["y",1440]]){
    if(l[k])high=Math.min(high,max/Math.abs(l[k]));
   }
  }
  if(grid)f=snap(w*f,true)/w;
  f=clamp(f,Math.min(low,high),high);
  const width=clamp(int(w*f),40,2560),height=clamp(int(h*f),32,1440);
  const layers=d.layers.map(l=>{
   const o={...l};for(const k of ["x","y","w","h","size","minSize","radius","border","padding","speed"])o[k]=int(l[k]*f);
   for(const k of ["w","h","size","minSize"])o[k]=Math.max(1,o[k]);
   o.speed=clamp(o.speed,5,400);return normalize(o);
  });
  return {...d,width,height,layers,preview:{...p,x:clamp(left?p.x+w-width:p.x,-7680,7680),y:clamp(top?p.y+h-height:p.y,-4320,4320)}};
 }
 const api={clamp,isText,normalize,resize,scaleGroup,snap};if(typeof module!=="undefined")module.exports=api;else root.CafeGeometry=api;
})(typeof window!=="undefined"?window:globalThis);
