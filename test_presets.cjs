const assert=require("node:assert/strict"),P=require("./overlay/presets.js");
const p=P.get("amber"),a=P.metrics(p);
assert.equal(a.width,500);
p.showArt=false;const b=P.metrics(p);assert.equal(b.width,a.width-p.artSize-p.gap);
p.collapseArt=false;assert.equal(P.metrics(p).width,500);
p.showAlbum=false;const c=P.metrics(p).height;p.titleSize+=20;assert(P.metrics(p).height>c);
const original=P.get("amber");assert.equal(original.titleSize,20);
const h=P.history(),s={preset:original,name:"original"},t={preset:{...original,bgA:"#ffffff"},name:"custom"};
assert(h.record(s,t));assert.equal(h.undo(t).preset.bgA,original.bgA);assert.equal(h.redo(s).preset.bgA,"#ffffff");
h.undo(t);h.record(s,{...s,name:"new"});assert(!h.canRedo);
for(const template of P.catalog){const q=P.get(template.id),m=P.metrics(q),code=P.generate(q);assert(m.width>=40&&m.height>=32);assert(code.css.includes("width:"+m.width+"px"));assert(code.html.includes('data-field="title"'));assert(code.html.includes('data-field="cover"'));}
console.log("Preset responsive-sizing, immutable defaults, HTML generator and undo/redo passed ("+P.catalog.length+" templates).");
for(const template of P.catalog){
 const p=P.get(template.id); const initial=P.metrics(p);
 P.setWidth(p,Math.min(2500,initial.width+100));
 assert.equal(P.metrics(p).width,initial.width+100);
 const preview=P.generate(p,true);assert.match(preview.css,/\.banner\{width:100%;height:100%/);
 assert.match(preview.js,/addEventListener\("resize"/);
}

const record=P.get("record"),disc=P.generate(record);
assert.match(disc.html,/class="art spinning hole"><div class="disc">/);
assert.match(disc.css,/\.art\.spinning \.disc\{animation:dick-disc-spin/);
assert.match(disc.css,/\.banner\.paused \.art\.spinning \.disc\{animation-play-state:paused/);
assert(!disc.css.includes("prefers-reduced-motion"));
assert.match(P.generate({...record,spinDirection:"counterclockwise",spinSpeed:33}).css,/animation-direction:reverse/);
assert(!P.generate({...record,spinArt:false}).html.includes("art spinning"));
