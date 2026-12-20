"use strict";
window.CafeRender=(()=>{
 const typography=new Set(["title","artists","album","text"]);
 const logo="https://storage.googleapis.com/pr-newsroom-wp/1/2023/05/Spotify_Full_Logo_RGB_White.png";
 const sample={id:"demo",title:"Midnight at the Cafe — The Long Way Home",artists:"Example Artist, Guest Artist",album:"The Cafe Sessions",cover:"",link:"",playing:true};
 const px=n=>n+"px", rgba=(c,a)=>c+Math.round(a*2.55).toString(16).padStart(2,"0");
 function boxStyle(l){return {position:"absolute",left:px(l.x),top:px(l.y),width:px(l.w),height:px(l.h),boxSizing:"border-box",overflow:"hidden",opacity:l.opacity/100,
  backgroundColor:l.type==="block"?rgba(l.background,l.fill):"transparent",borderRadius:px(l.radius),border:l.border+"px solid "+l.borderColor,
  padding:px(l.padding),color:l.color,fontFamily:l.font,fontWeight:String(l.weight),fontStyle:l.italic?"italic":"normal",
  textShadow:l.shadow?"0 2px 4px #000":"none",display:"flex",alignItems:l.vertical==="top"?"flex-start":l.vertical==="bottom"?"flex-end":"center",justifyContent:l.align==="center"?"center":l.align==="right"?"flex-end":"flex-start"};}
 function textFit(box,span,l){
  span.getAnimations?.().forEach(a=>a.cancel());span.style.transform="";span.style.fontSize=px(l.size);
  const available=Math.max(0,box.clientWidth-2*l.padding),height=Math.max(0,box.clientHeight-2*l.padding);
  if(l.overflow==="shrink"){
   let min=Math.min(l.minSize,l.size),lo=min,hi=l.size;
   while(lo<hi){let mid=Math.ceil((lo+hi)/2);span.style.fontSize=px(mid);
    if(span.scrollWidth<=available&&span.offsetHeight<=height)lo=mid;else hi=mid-1;}
   span.style.fontSize=px(lo);
  }else if(l.overflow==="marquee"){
   const excess=span.scrollWidth-available;
   if(excess>0){box.style.justifyContent="flex-start";const duration=excess/l.speed*1000+2200;
    span.animate([{transform:"translateX(0)",offset:0},{transform:"translateX(0)",offset:1000/duration},
      {transform:"translateX(-"+excess+"px)",offset:1-1200/duration},{transform:"translateX(-"+excess+"px)",offset:1}],{duration,iterations:Infinity});}
  }
 }
 function picture(box,url,fit,placeholder){
  if(box.dataset.url===url)return;box.dataset.url=url;
  const gen=(box._gen||0)+1;box._gen=gen;
  if(!url){box.replaceChildren();const f=document.createElement("span");f.textContent=placeholder;f.style.fontSize="24px";box.append(f);return;}
  const image=new Image();image.alt="";Object.assign(image.style,{width:"100%",height:"100%",objectFit:fit,display:"block"});
  image.onload=()=>{if(box._gen===gen)box.replaceChildren(image)};
  image.onerror=()=>{if(box._gen===gen){box.dataset.url="";if(!box.firstChild){const f=document.createElement("span");f.textContent=placeholder;box.append(f)}}};
  image.src=url;
 }
 function create(root){
  let signature="",entries=[],lastTrackKey="";
  function render(d,t=sample,editing=false){
   const sig=JSON.stringify([d.width,d.height,d.layers,editing]);
   const rebuilt=sig!==signature;
   if(rebuilt){
    signature=sig;root.replaceChildren();entries=[];
    Object.assign(root.style,{width:px(d.width),height:px(d.height),position:"relative",overflow:"hidden"});
    d.layers.forEach(l=>{
     const box=document.createElement("div");box.dataset.layer=l.id;box.className="render-layer";
     Object.assign(box.style,boxStyle(l));box.style.display=l.visible?"flex":"none";
     if(l.type==="art")box.style.backgroundColor=l.background;
     let span=null;
     if(typography.has(l.type)){span=document.createElement("span");Object.assign(span.style,{whiteSpace:"nowrap",flex:"0 0 auto",lineHeight:"1",display:"block",fontSize:px(l.size)});box.append(span);}
     root.append(box);entries.push({l,box,span});
    });
   }
   const tk=JSON.stringify([t.id,t.title,t.artists,t.album,t.cover]);
   if(rebuilt||tk!==lastTrackKey){
    entries.forEach(({l,box,span})=>{
     if(span){const text=l.type==="text"?l.text:t[l.type]||"";if(rebuilt||span.textContent!==text){span.textContent=text;box.style.justifyContent=boxStyle(l).justifyContent;textFit(box,span,l);}}
     else if(l.type==="art")picture(box,t.cover||"",l.fit,"♫");
     else if(l.type==="spotify")picture(box,logo,"contain","Spotify");
    });
    lastTrackKey=tk;
   }
  }
  function reset(){signature="";lastTrackKey="";entries=[];root.replaceChildren();}
  return {render,reset};
 }
 // Generate a standalone, editable starting point from the visual layers.
 function generate(d){
  const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const cssName=k=>k.replace(/[A-Z]/g,m=>"-"+m.toLowerCase());
  let html='<main id="design">\n',css='html,body{margin:0;overflow:hidden;background:transparent}\n#design{position:relative;width:'+d.width+'px;height:'+d.height+'px;overflow:hidden}\n';
  d.layers.forEach(l=>{
   const id="layer-"+l.id,st=boxStyle(l);if(!l.visible)st.display="none";
   if(l.type==="art")st.backgroundColor=l.background;
   if(typography.has(l.type)){html+='  <div id="'+id+'"><span '+(l.type==="text"?'':'data-field="'+l.type+'" ')+'data-overflow="'+l.overflow+'" data-max="'+l.size+'" data-min="'+l.minSize+'" data-speed="'+l.speed+'">'+esc(l.type==="text"?l.text:"")+'</span></div>\n';
    css+="#"+id+" span{white-space:nowrap;flex:0 0 auto;font-size:"+l.size+"px;line-height:1}\n";
   }else if(l.type==="art")html+='  <div id="'+id+'"><img data-field="cover" style="width:100%;height:100%;object-fit:'+l.fit+'"></div>\n';
   else if(l.type==="spotify")html+='  <div id="'+id+'"><img alt="Spotify" src="'+logo+'" style="width:100%;height:100%;object-fit:contain"></div>\n';
   else html+='  <div id="'+id+'"></div>\n';
   css+="#"+id+"{"+Object.entries(st).map(([k,v])=>cssName(k)+":"+v).join(";")+"}\n";
  });
  return {html:html+"</main>",css,js:'// Runs when new playback metadata arrives.\nwindow.addEventListener("introvert-track", event => {\n  const track = event.detail;\n  // Custom code here.\n});'};
 }
 function developerFrame(root,dev){
  const frame=document.createElement("iframe");
  frame.setAttribute("sandbox","allow-scripts");frame.title="Custom overlay";Object.assign(frame.style,{border:"0",width:"100%",height:"100%",display:"block",background:"transparent"});
  // User code is deliberately isolated from the bridge APIs and editor origin.
  const boot=String.raw`let latest;function updateTrack(t){latest=t;window.track=t;
   document.querySelectorAll("[data-field]").forEach(el=>{const v=t[el.dataset.field]||"";if(el.tagName==="IMG"){if(v){if(el.getAttribute("src")!==v)el.src=v;el.hidden=false}else{el.removeAttribute("src");el.hidden=true}}else if(el.textContent!==v)el.textContent=v;});
   document.querySelectorAll("[data-overflow]").forEach(el=>{const box=el.parentElement,max=Number(el.dataset.max)||24,min=Math.min(max,Number(el.dataset.min)||1),avail=box.clientWidth-2*parseFloat(getComputedStyle(box).paddingLeft||0);const key=JSON.stringify([el.textContent,avail,max,min,el.dataset.overflow,el.dataset.speed]);if(el._fitKey===key)return;el._fitKey=key;el.getAnimations?.().forEach(a=>a.cancel());el.style.transform="";el.style.fontSize=max+"px";
    if(el.dataset.overflow==="shrink"){let n=max;while(n>min&&(el.scrollWidth>avail||el.offsetHeight>box.clientHeight))el.style.fontSize=(--n)+"px"}
    else if(el.dataset.overflow==="marquee"&&el.scrollWidth>avail&&el.animate){box.style.justifyContent="flex-start";let dist=el.scrollWidth-avail,d=dist/(Number(el.dataset.speed)||45)*1000+2200;el.animate([{transform:"translateX(0)",offset:0},{transform:"translateX(0)",offset:1000/d},{transform:"translateX(-"+dist+"px)",offset:1-1200/d},{transform:"translateX(-"+dist+"px)",offset:1}],{duration:d,iterations:Infinity});}
   });window.dispatchEvent(new CustomEvent("introvert-track",{detail:t}));}
   window.addEventListener("message",e=>{if(e.source!==parent||e.data?.type!=="introvert-track")return;updateTrack(e.data.track);});`;
  const script=s=>"<script>"+s.replace(/<\/script/gi,"<\\/script")+"</script>";
  frame.srcdoc='<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src https: data:; font-src https: data:; connect-src \'none\'; form-action \'none\'; base-uri \'none\'"><style>html,body{margin:0;overflow:hidden;background:transparent;font-family:Arial,sans-serif}'+dev.css+'</style>'+dev.html+script(boot)+script(dev.js);
  let track=null,loaded=false;frame.addEventListener("load",()=>{loaded=true;if(track)frame.contentWindow.postMessage({type:"introvert-track",track},"*")});
  root.replaceChildren(frame);return {update(t){track=t;if(loaded)frame.contentWindow.postMessage({type:"introvert-track",track:t},"*");}};
 }
 return {create,sample,generate,developerFrame};
})();
