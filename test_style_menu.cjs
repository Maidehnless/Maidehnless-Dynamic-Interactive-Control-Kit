const assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs");
let client,menu,root,handlers={};
class El {
 constructor(tag){this.tagName=tag;this.children=[];this.style={};this.isConnected=true;this.value="";}
 append(...args){this.children.push(...args);}
 replaceChildren(...args){this.children=args;}
 set textContent(v){this.text=v;}
 get textContent(){return this.text;}
}
class WS{static OPEN=1;static CONNECTING=0;constructor(){client=this;this.readyState=0;this.messages=[];}send(s){this.messages.push(JSON.parse(s));}close(){}}
const api={Player:{data:{},addEventListener(){}},Menu:{Item:class{constructor(n,_,cb){menu=cb;}register(){}}},PopupModal:{display({content}){root=content;}}};
const ctx={Spicetify:api,WebSocket:WS,document:{createElement:t=>new El(t)},window:{addEventListener:(n,cb)=>handlers[n]=cb,removeEventListener(){}},setTimeout:()=>1,clearTimeout(){},setInterval:()=>1,console:{info(){},warn(){}},Date};
vm.runInNewContext(fs.readFileSync("introvert-cafe-bridge.js","utf8").replace("__INTROVERT_CAFE_PAIRING_KEY__","a".repeat(64)),ctx);
client.readyState=1;client.onopen();
const receive=m=>client.onmessage({data:JSON.stringify(m)});
receive({type:"ready",version:1,settings:{}});
menu();assert.equal(client.messages.at(-1).type,"styles");
const find=(e,t)=>e.tagName===t?e:e.children.map(c=>find(c,t)).find(Boolean);
const select=find(root,"select");const base={type:"styles",ok:true,active:"template:amber",width:500,height:118,templates:[{id:"template:amber",name:"Amber",mode:"preset"}],custom:[{id:"custom:My cafe",name:"My cafe",mode:"preset"}]};
receive(base);assert.equal(select.value,"template:amber");assert.equal(select.children[0].label,"Custom designs");assert.equal(select.children[1].label,"Presets");
select.value="custom:My cafe";select.onchange();assert.equal(client.messages.at(-1).type,"select_style");
receive({...base,selected:true,active:"custom:My cafe"});assert.equal(select.value,"custom:My cafe");assert.equal(select.disabled,false);
receive({...base,active:"custom:New cafe",custom:[...base.custom,{id:"custom:New cafe",name:"New cafe",mode:"preset"}]});
assert.equal(select.value,"custom:New cafe");assert.equal(select.children[0].children.length,2);
console.log("Spotify style menu: grouping, selection, save refresh, no editor launch passed.");
const findAll=(e,pred)=>[...(pred(e)?[e]:[]),...e.children.flatMap(c=>findAll(c,pred))];
const obs={state:"connected",message:"Synchronised · 1 source",synced:true,desired:[500,118],config:{enabled:true,port:4455,source:"Now Playing"},hasPassword:true,sources:[{name:"Now Playing",width:500,height:118}]};
receive({...base,obs});
const panel=find(root,"details"),source=find(panel,"select"),port=findAll(panel,e=>e.type==="number")[0],pass=findAll(panel,e=>e.type==="password")[0],save=findAll(panel,e=>e.tagName==="button"&&e.textContent==="Save OBS settings")[0];
assert.equal(source.value,"Now Playing");assert.equal(port.value,"4455");assert.equal(pass.value,"");assert.match(pass.placeholder,/Saved password/);
assert.equal(findAll(panel,e=>String(e.textContent).includes("Synchronised · 1 source")).length,1);
port.value="4456";port.oninput();pass.value="new test password";pass.oninput();
receive({...base,obs});assert.equal(port.value,"4456");assert.equal(pass.value,"new test password");
save.onclick();assert.equal(client.messages.at(-1).type,"obs_config");assert.equal(client.messages.at(-1).config.port,4456);
receive({type:"obs_config",ok:true,obs:{...obs,config:{...obs.config,port:4456}}});
assert.equal(pass.value,"");assert.equal(port.value,"4456");assert.equal(client.messages.at(-1).type,"styles");
console.log("Spotify OBS integration controls: discovery, status, protected password input, dirty settings, save confirmation passed.");
assert.equal(client.messages.at(-2).config.keepPosition,true);
const keep=findAll(panel,e=>e.tagName==="label"&&e.children.some(c=>c.textContent==="Preserve banner centre and keep on canvas"))[0].children[0];
keep.checked=false;keep.onchange();save.onclick();assert.equal(client.messages.at(-1).config.keepPosition,false);
receive({type:"obs_config",ok:true,obs:{...obs,config:{...obs.config,keepPosition:false}}});
assert.equal(keep.checked,false);console.log("Centre preservation toggle passed.");

const link=find(root,"a");
assert.equal(link.href,"https://github.com/Maidehnless/Maidehnless-Dynamic-Interactive-Control-Kit");
assert.equal(link.target,"_blank");
receive({type:"ready",version:1,request_diagnostics:true,settings:{}});
let prevented=false;link.onclick({preventDefault(){prevented=true}});
assert(prevented);assert.equal(client.messages.at(-1).type,"open_repository");
console.log("Repository footer link passed.");
