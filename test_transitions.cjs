const assert=require("node:assert/strict"),T=require("./overlay/transitions.js");
(async()=>{
 for(const name of ["fade","blur","glitch","slide","zoom","pixelate"]){
  let f=T.frames(name,true),r=T.frames(name,false);
  assert.equal(f[0].opacity,0);assert.equal(f.at(-1).opacity,1);assert.deepEqual(f,[...r].reverse());
 }
 globalThis.matchMedia=()=>({matches:true}); // desktop motion preference must not disable broadcast effects
 let calls=0;const el={animate(f,opts){calls++;assert.equal(opts.duration,350);assert.equal(opts.fill,"both");return {finished:Promise.resolve(),cancel(){}}}};
 await T.play(el,"fade",true,350);await T.play(el,"glitch",false,350);assert.equal(calls,2);
 assert.equal(T.play(el,"none",true),null);
 const sheet={remove(){this.removed=true}},fallback={style:{animation:""},ownerDocument:{head:{append(s){assert.equal(s,sheet)}},createElement(){return sheet}}};
 const done=T.play(fallback,"fade",false,100);assert(done);assert.match(sheet.textContent,/@keyframes dickTransition/);await done;assert.match(fallback.style.animation,/both/);T.cancel(fallback);assert(sheet.removed);assert.equal(fallback.style.animation,"");
console.log("Transition keyframes, reverse direction, none and completion passed.");
})();
