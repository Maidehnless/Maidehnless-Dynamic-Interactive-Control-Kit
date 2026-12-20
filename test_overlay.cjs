"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
class E {
 constructor(tag){this.tagName=tag?.toUpperCase();this.style={};this.dataset={};this.children=[];this.hidden=true;this.textContent="";this.animations=[];this.events={};}
 append(...e){for(const n of e){n.parentElement=this;this.children.push(n);}}
 replaceChildren(...e){this.children=[];this.append(...e);}
 get firstChild(){return this.children[0];}
 get clientWidth(){return parseFloat(this.style.width)||100;}
 get clientHeight(){return parseFloat(this.style.height)||40;}
 get scrollWidth(){return this.textContent.length*(parseFloat(this.style.fontSize)||16)*.6;}
 get offsetHeight(){return (parseFloat(this.style.fontSize)||16);}
 getAnimations(){return this.animations;}
 animate(frames,opts){const a={frames,opts,cancel(){}};this.animations.push(a);return a;}
 setAttribute(k,v){this[k]=v;}
 addEventListener(k,f){this.events[k]=f;}
}
const images=[];class Img extends E{constructor(){super("img");images.push(this)}}
const card=new E("main"),ctx=vm.createContext({window:{},document:{createElement:t=>new E(t),getElementById:()=>card},Image:Img,URLSearchParams,location:{search:""},addEventListener(){},innerWidth:640,innerHeight:144,console,Date});
vm.runInContext(fs.readFileSync("overlay/renderer.js","utf8"),ctx);ctx.CafeRender=ctx.window.CafeRender;
const title={id:"title",type:"title",name:"Title",visible:true,x:0,y:0,w:100,h:30,color:"#ffffff",background:"#000000",opacity:100,fill:100,radius:0,border:0,borderColor:"#ffffff",font:"Arial",size:30,minSize:1,weight:600,align:"left",vertical:"center",overflow:"shrink",speed:45,padding:0,fit:"contain",text:"",italic:false,shadow:false};
const d={mode:"visual",width:640,height:144,layers:[title,{...title,id:"art",type:"art",x:100},{...title,id:"album",type:"album",visible:false}],developer:{html:"",css:"",js:""}};
ctx.d=d;ctx.track={id:"one",title:"This is a very long song title",artists:"A",album:"Album",cover:"https://test/a",playing:true};
vm.runInContext(fs.readFileSync("overlay/overlay.js","utf8").replace(/\npoll\(\);\s*$/,""),ctx);
function draw(t,n){ctx.t=t;ctx.n=n;vm.runInContext("draw({design:d,track:t},n);lastOK=n",ctx);}
function fail(n){ctx.n=n;vm.runInContext("failed(n)",ctx);}
draw(ctx.track,0);assert(!card.hidden);assert.equal(card.children.length,3);
const first=card.children[0];assert(parseFloat(first.firstChild.style.fontSize)<30);assert.equal(card.children[2].style.display,"none");
draw(null,1000);draw(null,4000);assert(!card.hidden);
draw({...ctx.track,cover:""},4100);assert(!card.hidden);assert.equal(card.children[0],first);
draw({...ctx.track,title:"Hi"},4200);assert.equal(first.firstChild.style.fontSize,"30px");
ctx.d.layers[0].overflow="marquee";draw({...ctx.track,title:"A very long song that must scroll"},4300);assert(card.children[0].firstChild.animations.length);
draw(null,5000);draw(null,9000);assert(card.hidden);
draw(ctx.track,10000);assert(!card.hidden);fail(18000);assert(card.hidden);
const generated=ctx.CafeRender.generate(d);assert(generated.html.includes('data-field="title"'));assert(generated.css.includes("font-size:30px"));
const dev=ctx.CafeRender.developerFrame(card,generated);assert.equal(card.firstChild.sandbox,"allow-scripts");assert(card.firstChild.srcdoc.includes("connect-src 'none'"));dev.update(ctx.track);
console.log("Overlay DOM mocks passed: geometry, hidden layers, font cap, shrink, marquee, grace periods, developer sandbox.");
(async()=>{
 // Drive the live overlay polling state machine with explicit transition completions.
 ctx.CafePresets=require("./overlay/presets.js");
 ctx.CafeTransitions=require("./overlay/transitions.js");
 const pending=[],played=[];
 card.animate=(frames,opts)=>{
   played.push({frames,opts});
   let resolve;const finished=new Promise(r=>resolve=r);
   pending.push(resolve);
   return {finished,cancel(){resolve();}};
 };
 const settle=async()=>{pending.shift()?.();await new Promise(r=>setImmediate(r));};
 ctx.d={mode:"preset",width:500,height:120,preset:ctx.CafePresets.get("record")};
 // Reset previous test state; first visible song must reveal.
 vm.runInContext("card.hidden=true;lastTrack=null;desired=null;hideRequested=false;transitionBusy=false",ctx);
 draw(ctx.track,20000);assert.equal(played.length,1);assert.equal(played[0].frames[0].opacity,0);
 await settle();assert(!card.hidden);
 draw({...ctx.track,artists:"A, B"},21000);assert.equal(played.length,1);
 const second={...ctx.track,id:"two",title:"New song"};
 draw(second,22000);assert.equal(played.length,2);assert.equal(played[1].frames.at(-1).opacity,0);
 await settle();assert.equal(played.length,3);assert.equal(played[2].frames[0].opacity,0);
 await settle();
 draw(null,23000);draw(null,27000);assert.equal(played.length,4);assert(!card.hidden);
 await settle();assert(card.hidden);
 draw(second,28000);assert.equal(played.length,5);await settle();assert(!card.hidden);
 console.log("Live overlay transition state: reveal, metadata stability, song change, hide and resume passed.");
})().catch(e=>{console.error(e);process.exitCode=1;});
