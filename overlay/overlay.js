"use strict";
const card=document.getElementById("card"), params=new URLSearchParams(location.search);
const preview=params.get("preview")==="1",demo=params.get("demo")==="1",renderer=CafeRender.create(card);
const HIDE_GRACE_MS=4000,OFFLINE_GRACE_MS=8000;
let lastOK=null,missingSince=null,lastTrack=null,currentDesign=null,dev=null,devKey="",devTrackKey="";
function resize(){
 if(!currentDesign)return;const d=currentDesign;
 if(preview){const scale=Math.min(innerWidth/d.width,innerHeight/d.height,1);card.style.transform="scale("+scale+")";card.style.left=(innerWidth-d.width*scale)/2+"px";card.style.top=(innerHeight-d.height*scale)/2+"px";}
 else {const density=Math.min(4,Math.max(1,Number(params.get("density"))||1));card.style.transform="none";card.style.zoom=String(density);card.style.transformOrigin="top left";card.style.left="0";card.style.top="0";}
}
addEventListener("resize",resize);
let transitionBusy=false,desired=null,hideRequested=false;
function effect(d,key){return d?.mode==="preset"?d.preset?.[key]:"none";}
function animate(d,key,enter){return typeof CafeTransitions!=="undefined"?CafeTransitions.play(card,effect(d,key),enter,d?.preset?.transitionDuration):null;}
function sameSong(a,b){return a&&b&&(a.id===b.id||((String(a.id).startsWith("windows:")||String(b.id).startsWith("windows:"))&&a.title===b.title&&(a.artists===b.artists||a.artists.startsWith(b.artists+", ")||b.artists.startsWith(a.artists+", "))&&(!a.album||!b.album||a.album===b.album)));}
function hideCard(){
 missingSince=null;desired=null;hideRequested=true;
 if(transitionBusy)return;
 if(card.hidden){lastTrack=null;return;}
 const finish=()=>{if(hideRequested){card.hidden=true;lastTrack=null;}if(typeof CafeTransitions!=="undefined")CafeTransitions.cancel(card);transitionBusy=false;if(desired&&!hideRequested)processDesired();};
 const a=animate(currentDesign,"transitionOut",false);
 if(a){transitionBusy=true;a.then(finish);}else finish();
}
function processDesired(){
 if(transitionBusy||!desired)return;
 const {d,t}=desired;const old=lastTrack;const hidden=card.hidden;
 if(!hidden&&old&&!sameSong(old,t)&&effect(d,"transitionChange")!=="none"){
   const a=animate(d,"transitionChange",false);
   if(a){transitionBusy=true;a.then(()=>{if(hideRequested||!desired){transitionBusy=false;hideCard();return;}const latest=desired;renderNow(latest.d,latest.t);const b=animate(latest.d,"transitionChange",true);Promise.resolve(b).then(()=>{if(typeof CafeTransitions!=="undefined")CafeTransitions.cancel(card);transitionBusy=false;if(hideRequested)hideCard();else processDesired();});});return;}
 }
 renderNow(d,t);
 if(hidden){const a=animate(d,"transitionIn",true);if(a){transitionBusy=true;a.then(()=>{if(typeof CafeTransitions!=="undefined")CafeTransitions.cancel(card);transitionBusy=false;if(hideRequested)hideCard();else processDesired();});}}
}
function draw(data,now=Date.now()){
 if(!data?.design||!("track" in data))throw new Error("Incomplete response");
 let t=data.track;const d=data.design;currentDesign=d;
 if(!t){if(card.hidden)return;if(data.paused&&lastTrack?.playing&&!transitionBusy)renderNow(d,{...lastTrack,playing:false});if(missingSince===null)missingSince=now;if(now-missingSince>=HIDE_GRACE_MS)hideCard();return;}
 missingSince=null;hideRequested=false;desired={d,t};processDesired();
}
function renderNow(d,t){
 currentDesign=d;
 if(sameSong(lastTrack,t))
  t={...t,artists:(!t.artists||lastTrack.artists.startsWith(t.artists+", "))?lastTrack.artists:t.artists,album:t.album||lastTrack.album,cover:t.cover||lastTrack.cover,link:t.link||lastTrack.link};
 lastTrack=t;card.hidden=false;
 if(d.mode==="developer"||d.mode==="preset"){
  const k=JSON.stringify([d.mode,d.width,d.height,d.mode==="preset"?d.preset:d.developer]);
  if(k!==devKey||!dev){renderer.reset();dev=CafeRender.developerFrame(card,d.mode==="preset"?CafePresets.generate(d.preset):d.developer);devKey=k;devTrackKey="";}
  Object.assign(card.style,{width:d.width+"px",height:d.height+"px"});
  const tk=JSON.stringify(t);if(tk!==devTrackKey){dev.update(t);devTrackKey=tk;}
 }else {if(dev){dev=null;devKey="";renderer.reset();}renderer.render(d,t);}
 resize();
 if(preview&&window.parent!==window)window.parent.postMessage({type:"introvert-preview-ready"},"*");
}
function failed(now=Date.now()){if(lastOK!==null&&now-lastOK>=OFFLINE_GRACE_MS)hideCard();}
async function poll(){
 const ac=new AbortController(),timeout=setTimeout(()=>ac.abort(),2500);
 try{const r=await fetch("/api/now-playing"+(preview?"?preview=1":demo?"?demo=1":""),{cache:"no-store",signal:ac.signal});if(!r.ok)throw Error("Unavailable");draw(await r.json());lastOK=Date.now();}
 catch(e){failed()}finally{clearTimeout(timeout);setTimeout(poll,1000)}
}
poll();
