"use strict";
const $=id=>document.getElementById(id),mode=location.pathname==="/developer"?"developer":"preset",P=CafePresets;
let design=null,track=CafeRender.sample,dirty=false,frame=null,frameKey="",trackKey="",name="",pendingColor=null,drag=null,widthInput=null;
const hist=P.history(),clamp=(n,a,b)=>Math.max(a,Math.min(b,n));
const sample={id:"demo-short",title:"Midnight at the Cafe",artists:"Example Artist",album:"The Cafe Sessions",cover:"",playing:true};
function report(t,error=false){$("notice").textContent=t;$("notice").classList.toggle("error",error)}
function mark(){dirty=true;report("Unsaved draft — save to update OBS.");}
function activeTrack(){return mode==="preset"&&$("sample").checked?sample:track;}
function state(){return {preset:P.copy(design.preset),name};}
function updateHistory(){if(mode==="preset"){$("undo").disabled=!hist.canUndo;$("redo").disabled=!hist.canRedo;}}
function applyState(s){design.preset=P.copy(s.preset);name=s.name;mark();buildFields();catalogSelection();render();updateHistory();}
function edit(fn,rebuild=false){const before=state();fn();if(hist.record(before,state()))mark();if(rebuild)buildFields();catalogSelection();render();updateHistory();}
function undo(){const s=hist.undo(state());if(s)applyState(s);}
function redo(){const s=hist.redo(state());if(s)applyState(s);}
$("undo").onclick=undo;$("redo").onclick=redo;
addEventListener("keydown",e=>{if(mode!=="preset"||!design||!(e.ctrlKey||e.metaKey)||e.altKey)return;if(e.target.closest("input[type=text],textarea"))return;
 const k=e.key.toLowerCase();if(k==="z"||k==="y"){e.preventDefault();if(k==="y"||e.shiftKey)redo();else undo();}});
function field(parent,label,value,type,opts,change,live){
 const wrap=document.createElement("label");wrap.className="field"+(type==="checkbox"?" check":"");const caption=document.createElement("span");caption.textContent=label;
 const i=document.createElement(type==="select"?"select":"input");if(type!=="select")i.type=type;
 if(type==="select")for(const v of opts){const o=document.createElement("option");o.value=Array.isArray(v)?v[0]:v;o.textContent=Array.isArray(v)?v[1]:v;i.append(o);}
 if(type==="number"){i.min=opts[0];i.max=opts[1];i.step=1;}
 if(type==="text")i.maxLength=opts?.[0]||100;
 if(type==="checkbox")i.checked=value;else i.value=value;
 if(live)i.addEventListener("input",()=>live(i.value));
 i.addEventListener("change",()=>{let v=type==="checkbox"?i.checked:type==="number"?clamp(Math.round(Number(i.value)||0),Number(i.min),Number(i.max)):i.value;if(type==="number")i.value=v;change(v);});
 wrap.append(caption,i);parent.append(wrap);return i;
}
const f=(label,key,type,options=[],rebuild=false,parent=$("fields"))=>{
 const p=design.preset;
 if(type==="color")return field(parent,label,p[key],type,options,v=>{
  const before=pendingColor||state();design.preset[key]=v;pendingColor=null;if(hist.record(before,state()))mark();render();updateHistory();
 },v=>{if(!pendingColor)pendingColor=state();design.preset[key]=v;mark();render();});
 return field(parent,label,p[key],type,options,v=>edit(()=>{design.preset[key]=v},rebuild));
};
function section(t){const h=document.createElement("div");h.className="group-title";h.textContent=t;$("fields").append(h);}
function hint(t){const el=document.createElement("p");el.className="helper";el.textContent=t;$("fields").append(el);}
function pair(items){const el=document.createElement("div");el.className="pair";$("fields").append(el);for(const [label,key,type,opts,rebuild] of items)f(label,key,type,opts||[],rebuild||false,el);}
function buildFields(){
 const root=$("fields"),p=design.preset;root.replaceChildren();

 section("Dimensions");
 const m=P.metrics(p);widthInput=field(root,"Banner width (px)",m.width,"number",[40,2560],v=>edit(()=>setWidth(v),true));
 const height=document.createElement("p");height.id="autoHeight";height.className="helper";height.textContent="Height: "+m.height+" px · automatically calculated";root.append(height);
 pair([["Padding (px)","padding","number",[0,80],true],["Artwork gap (px)","gap","number",[0,80],true],["Text spacing (px)","lineGap","number",[0,30],true],["Corner radius (px)","radius","number",[0,500]]]);
 section("Elements");for(const [label,key] of [["Album artwork","showArt"],["Song title","showTitle"],["Artist(s)","showArtists"],["Album","showAlbum"],["Header label","showLabel"]])f(label,key,"checkbox",[],true);
 if(P.byId[p.id].layout!=="stack")f("Reduce width when artwork is hidden","collapseArt","checkbox",[],true);
 if(p.showArt){pair([["Artwork size (px)","artSize","number",[16,500],true],["Artwork radius (px)","artRadius","number",[0,250]]]);f("Artwork fallback","artBackground","color");f("Spinning circular artwork","spinArt","checkbox",[],true);if(p.spinArt){f("Rotation speed (RPM)","spinSpeed","number",[1,60]);f("Direction","spinDirection","select",[["clockwise","Clockwise"],["counterclockwise","Counterclockwise"]]);f("Centre hole","spinHole","checkbox");}}
 if(p.showLabel)f("Header label","label","text",[80]);
 section("Background and border");
 pair([["Gradient start","bgA","color"],["Gradient end","bgB","color"],["Gradient angle","angle","number",[0,360]],["Background opacity (%)","opacity","number",[0,100]],["Border colour","borderColor","color"],["Border width (px)","borderWidth","number",[0,16],true],["Accent colour","accent","color"]]);
 hint("Choose the same start and end colour for a solid background.");
 section("Typography");
 f("Font family (installed font)","font","text",[100]);
 const fonts=document.createElement("div");fonts.className="field";const fontSelect=document.createElement("select");for(const v of ["Segoe UI","Arial","Calibri","Consolas","Courier New","Georgia","Trebuchet MS","Tahoma","Verdana","Impact"]){const o=document.createElement("option");o.value=v;o.textContent=v;fontSelect.append(o);}fontSelect.value=p.font;const opt=document.createElement("option");opt.value="";opt.textContent="Choose a font…";fontSelect.prepend(opt);if(!Array.from(fontSelect.options).some(o=>o.value===p.font))fontSelect.value="";fontSelect.onchange=()=>{if(fontSelect.value)edit(()=>{p.font=fontSelect.value},true)};fonts.append(fontSelect);root.append(fonts);
 if(p.showTitle){pair([["Title colour","titleColor","color"],["Title max size","titleSize","number",[8,100],true]]);f("Title weight","weight","number",[100,900]);}
 if(p.showArtists)pair([["Artist colour","artistColor","color"],["Artist max size","artistSize","number",[8,100],true]]);
 if(p.showAlbum)pair([["Album colour","albumColor","color"],["Album max size","albumSize","number",[8,80],true]]);
 if(p.showLabel)pair([["Label colour","labelColor","color"],["Label size","labelSize","number",[8,50],true]]);
 f("Text overflow","overflow","select",[["shrink","Shrink to fit"],["clip","Hide overflow"],["marquee","Scroll and repeat"]],true);
 if(p.overflow==="marquee")f("Scroll speed (px/sec)","speed","number",[5,400]);
 section("Transitions");
 const effects=[["none","None"],["fade","Fade"],["blur","Blur"],["glitch","Glitch"],["slide","Slide"],["zoom","Zoom"],["pixelate","Pixelate (stylised)"]];
 for(const [label,key] of [["Reveal","transitionIn"],["Hide","transitionOut"],["Song change","transitionChange"]])f(label,key,"select",effects);
 f("Transition duration (ms)","transitionDuration","number",[100,2000]);
 for(const [label,key] of [["Preview reveal","transitionIn"],["Preview hide","transitionOut"],["Preview song change","transitionChange"]]){
 const test=document.createElement("button");test.textContent=label;test.onclick=async()=>{if(test.disabled)return;test.disabled=true;const el=$("presetFrame"),p=design.preset;try{if(key!=="transitionIn")await CafeTransitions.play(el,p[key],false,p.transitionDuration);if(key!=="transitionOut")await CafeTransitions.play(el,p[key],true,p.transitionDuration);else await new Promise(r=>setTimeout(r,500));}finally{CafeTransitions.cancel(el);test.disabled=false;}};root.append(test);}

}
function catalogSelection(){document.querySelectorAll(".preset-option").forEach(b=>b.classList.toggle("active",b.dataset.id===design.preset.id));}
function buildCatalog(){
 const root=$("catalog");root.replaceChildren();
 for(const t of P.catalog){
  const p=t.values,b=document.createElement("button"),thumb=document.createElement("div"),art=document.createElement("i"),txt=document.createElement("span"),caption=document.createElement("div"),theme=document.createElement("small");
  b.className="preset-option";b.dataset.id=t.id;thumb.className="preset-thumb "+t.layout;Object.assign(thumb.style,{background:"linear-gradient(110deg,"+p.bgA+","+p.bgB+")",color:p.titleColor,borderColor:p.borderColor,borderRadius:Math.min(24,p.radius)+"px",fontFamily:p.font});art.textContent="♫";art.style.background=p.artBackground;art.style.color=p.accent;art.style.borderRadius=Math.min(15,p.artRadius)+"px";txt.textContent="Midnight at the Cafe";thumb.append(art,txt);
  caption.className="preset-caption";caption.append(document.createTextNode(t.name));theme.textContent=t.theme;caption.append(theme);b.append(thumb,caption);b.onclick=()=>edit(()=>{design.preset=P.get(t.id);name=t.name+" custom";},true);root.append(b);
 }
 catalogSelection();
}
async function get(path){const r=await fetch(path,{cache:"no-store"});const d=await r.json();if(!r.ok)throw Error(d.error||"Unavailable");return d;}
async function savedList(){
 const root=$("saved");root.replaceChildren();
 try{const items=(await get("/api/styles")).custom.filter(r=>r.mode==="preset");if(!items.length){root.textContent="No saved designs yet.";return;}
 for(const r of items){const b=document.createElement("button"),t=document.createElement("small");b.className="saved-row";b.textContent=r.name;t.textContent=r.width+" × "+r.height;b.append(t);
 b.onclick=async()=>{try{const d=await get("/api/style?id="+encodeURIComponent(r.id));edit(()=>{design.preset=P.copy(d.preset);name=r.name;},true);report("Saved style loaded as draft. Save to replace it or choose a new filename.");}catch(e){report(e.message,true)}};root.append(b);}
 }catch(e){root.textContent="Unable to load saved designs.";}
}
function setWidth(v){P.setWidth(design.preset,v);}
const handle=$("widthHandle");
handle.addEventListener("pointerdown",e=>{
 if(!design||drag||e.button!==0)return;
 e.preventDefault();const m=P.metrics(design.preset),holder=$("previewHolder"),view=$("viewport"),rect=holder.getBoundingClientRect(),vr=view.getBoundingClientRect();
 drag={before:state(),pointer:e.pointerId,x:e.clientX,width:m.width,scale:rect.width/m.width};
 Object.assign(holder.style,{position:"absolute",left:(rect.left-vr.left+view.scrollLeft)+"px",top:(rect.top-vr.top+view.scrollTop)+"px"});
 handle.setPointerCapture(e.pointerId);
});
handle.addEventListener("pointermove",e=>{
 if(!drag||drag.pointer!==e.pointerId)return;
 setWidth(drag.width+(e.clientX-drag.x)/drag.scale);render();
 if(widthInput)widthInput.value=P.metrics(design.preset).width;
});
function finishDrag(e,cancel=false){
 if(!drag||drag.pointer!==e.pointerId)return;
 const before=drag.before;drag=null;
 Object.assign($("previewHolder").style,{position:"relative",left:"",top:""});
 if(cancel){design.preset=P.copy(before.preset);name=before.name;}
 else if(hist.record(before,state()))mark();
 buildFields();render();updateHistory();
}
handle.addEventListener("pointerup",e=>finishDrag(e));
handle.addEventListener("pointercancel",e=>finishDrag(e,true));
handle.addEventListener("lostpointercapture",e=>finishDrag(e,true));
handle.addEventListener("keydown",e=>{
 if(!design||!["ArrowLeft","ArrowRight"].includes(e.key))return;e.preventDefault();
 edit(()=>setWidth(P.metrics(design.preset).width+(e.key==="ArrowLeft"?-1:1)*(e.shiftKey?10:1)),true);
});
function fit(root,holder,width,height,view){
 const scale=drag?drag.scale:Math.max(.05,Math.min((view.clientWidth-44)/width,(view.clientHeight-44)/height,1.5));
 Object.assign(holder.style,{width:width*scale+"px",height:height*scale+"px"});
 Object.assign(root.style,{width:width+"px",height:height+"px",transform:"scale("+scale+")",transformOrigin:"top left"});
}
let renderTimer=null;
function render(){
 if(!design)return;
 if(mode==="developer"){fitDev();return;}
 const m=P.metrics(design.preset);$("presetName").textContent=P.byId[design.preset.id].name;$("sizeLabel").textContent=m.width+" × "+m.height+" px";
 handle.setAttribute("aria-valuenow",m.width);if($("autoHeight"))$("autoHeight").textContent="Height: "+m.height+" px · automatically calculated";
 fit($("presetFrame"),$("previewHolder"),m.width,m.height,$("viewport"));
 // Coalesce rapid colour-picker events rather than recreating dozens of frames.
 clearTimeout(renderTimer);renderTimer=setTimeout(()=>{
  const {width,...visual}=design.preset;const key=JSON.stringify(visual),t=activeTrack(),tk=JSON.stringify(t);
  if(!frame||frameKey!==key){frame=CafeRender.developerFrame($("presetFrame"),P.generate(design.preset,true));frameKey=key;trackKey="";}
  if(tk!==trackKey){frame.update(t);trackKey=tk;}
 },45);
}
$("reset").onclick=()=>edit(()=>{design.preset=P.get(design.preset.id);name=P.byId[design.preset.id].name+" custom";},true);
let manualSample=false;$("sample").onchange=()=>{manualSample=$("sample").checked;render();};addEventListener("resize",render);
function readCode(){if(mode==="developer")for(const k of ["html","css","js"])design.developer[k]=$(k).value;}
function loadCode(){for(const k of ["html","css","js"])$(k).value=design.developer[k];}
function developerFields(){
 const target=$("devDimensions");target.replaceChildren();
 for(const [k,label,range] of [["width","Width (px)",[40,2560]],["height","Height (px)",[32,1440]]])field(target,label,design.developerSize[k],"number",range,v=>{design.developerSize[k]=v;mark();fitDev();});
}
function fitDev(){if(!design||mode!=="developer")return;const view=$("devViewport"),d=design.developerSize,s=Math.max(.05,Math.min((view.clientWidth-44)/d.width,(view.clientHeight-44)/d.height,1));Object.assign($("devFrame").style,{width:d.width+"px",height:d.height+"px",zoom:s});}
function runPreview(){readCode();frame=CafeRender.developerFrame($("devFrame"),design.developer);frame.update(track);trackKey=JSON.stringify(track);fitDev();}
$("preview").onclick=runPreview;
$("generate").onclick=()=>{if(!confirm("Replace developer source with a copy of the selected template?"))return;design.developer=P.generate(design.preset);design.developerSize=P.metrics(design.preset);loadCode();developerFields();mark();runPreview();};
document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>{document.querySelectorAll("[data-tab]").forEach(x=>x.classList.toggle("selected",x===b));for(const k of ["html","css","js"])$(k).hidden=k!==b.dataset.tab;});
for(const k of ["html","css","js"])$(k).addEventListener("input",mark);
async function submit(path,value){const r=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(value)});const d=await r.json();if(!r.ok)throw Error(d.error||"Unable to save");return d;}
function draft(){readCode();return mode==="preset"?{...design,...P.metrics(design.preset),presetName:name,mode:"preset"}:{...design,...design.developerSize,mode:"developer"};}
$("save").onclick=async()=>{
 if(!design)return;const b=$("save");b.disabled=true;
 try{
  if(mode==="developer"&&!confirm("Activate custom HTML, CSS and JavaScript in OBS? Only run code you trust."))return;
  const captured=draft(),before=JSON.stringify(captured);
  report("Choose a filename in the Windows Save As dialog.");
  const recorded=await submit("/api/styles/save",{name:name||design.presetName||"My overlay",design:captured});
  if(recorded.cancelled){report("Save cancelled. Draft unchanged.");return;}
  if(before===JSON.stringify(draft())){design=recorded.design;name=recorded.name;dirty=false;report("Saved and active: "+recorded.name+" · "+design.width+" × "+design.height+" px");if(mode==="developer")runPreview();}
  else report("Saved style. Newer edits remain unsaved.");
  if(mode==="preset"){await savedList();render();}
 }catch(e){report(e.message,true)}finally{b.disabled=false;}
};
$("export").onclick=()=>{if(!design)return;const a=document.createElement("a"),url=URL.createObjectURL(new Blob([JSON.stringify(draft(),null,2)],{type:"application/json"}));a.href=url;a.download=(mode==="preset"?name.replace(/[^a-z0-9_-]+/gi,"-")||"overlay-template":"introvert-cafe-developer")+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
$("import").onclick=()=>$("file").click();
$("file").onchange=async()=>{const file=$("file").files[0];if(!file)return;try{if(file.size>800000)throw Error("Design file too large");const raw=JSON.parse(await file.text());const original=raw.design||raw;const d=await submit("/api/design/validate",original);
 if(mode==="preset"){if(!original.preset)throw Error("This is a legacy or Developer design. Import it through Developer.");edit(()=>{design.preset=P.copy(d.preset);name=raw.name||d.presetName||file.name.replace(/\.json$/i,"");},true);}
 else {design=d;frame=null;loadCode();developerFields();$("devFrame").replaceChildren();fitDev();mark();}
 report("Imported as a draft. Save to activate.");}catch(e){report(e.message,true)}finally{$("file").value="";}};
addEventListener("beforeunload",e=>{if(dirty){e.preventDefault();e.returnValue="";}});
async function refreshTrack(){try{const d=await get("/api/now-playing?preview=1");track=d.track||CafeRender.sample;if(mode==="preset"){if(!manualSample)$("sample").checked=!d.track||d.track.id==="demo";render();}else if(frame&&JSON.stringify(track)!==trackKey){frame.update(track);trackKey=JSON.stringify(track);}}catch{}finally{setTimeout(refreshTrack,1200);}}
(async()=>{try{design=await get("/api/design");
 $(mode==="preset"?"visualLink":"devLink").classList.add("active");
 if(mode==="preset"){$("basic").hidden=false;name=design.presetName||P.byId[design.preset.id].name+" custom";buildCatalog();buildFields();updateHistory();render();savedList();}
 else {$("developer").hidden=false;$("save").textContent="Save as & activate";developerFields();if(!design.developer.html&&!design.developer.css&&!design.developer.js){design.developer=design.mode==="visual"?CafeRender.generate(design):P.generate(design.preset);if(design.mode!=="visual")design.developerSize=P.metrics(design.preset);developerFields();}loadCode();runPreview();}
 report("Active in OBS: "+design.mode+" · Built-in templates are never overwritten.");refreshTrack();}catch(e){report(e.message,true)}})();
