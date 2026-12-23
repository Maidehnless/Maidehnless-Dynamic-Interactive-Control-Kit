const vm=require("node:vm"),fs=require("node:fs"),assert=require("node:assert/strict");
let client, events={}, menu, intervals=[],timers=[];
let clock=Date.now(); class MockDate extends Date { static now(){return clock;} }
const uri="spotify:track:4iV5W9uYEdYUVa79Axb7Rh";
class WS {
  static OPEN=1;static CONNECTING=0;
  constructor(url){assert.equal(url,"ws://127.0.0.1:8788");client=this;this.readyState=0;this.messages=[];}
  send(s){this.messages.push(JSON.parse(s))}
  close(){this.readyState=3;this.onclose?.({code:1000})}
}
let queued=[]; const api={Platform:{PlayerAPI:{addToQueue:async items=>{queued.push(items[0].uri);}}},GraphQL:{Definitions:{searchDesktop:"search",getTrack:"track"},Request:async (def,vars)=>{let track={uri,name:"Test Song",artists:{items:[{profile:{name:"Artist A"}}]}};return {data:def==="track"?{trackUnion:track}:{searchV2:{tracksV2:{items:[{item:{data:track}}]}}}};}},Player:{data:{item:{uri,metadata:{title:"Test Song",artist_name:"Artist A","artist_name:1":"Artist B",image_url:"spotify:image:"+"a".repeat(40)}}},isPlaying:()=>true,addEventListener:(name,cb)=>events[name]=cb},Menu:{Item:class{constructor(name,_,cb){menu={name,cb}}register(){}}},PopupModal:{}};
const ctx={Spicetify:api,WebSocket:WS,console:{info(){},warn(){}},setTimeout:(fn,ms)=>{const timer={fn,ms,active:true};timers.push(timer);return timer;},clearTimeout(t){if(t)t.active=false;},setInterval:fn=>intervals.push(fn),Date:MockDate};
vm.runInNewContext(fs.readFileSync("introvert-cafe-bridge.js","utf8").replace("__INTROVERT_CAFE_PAIRING_KEY__","a".repeat(64)),ctx);
assert.equal(menu.name,"D.I.C.K Overlay");client.readyState=1;client.onopen();
assert.equal(client.messages[0].type,"hello");
client.onmessage({data:JSON.stringify({type:"ready",version:1,settings:{width:786,requests_enabled:true}})});
assert.equal(client.messages[1].track.title,"Test Song");
assert.equal(client.messages[1].track.artists,"Artist A, Artist B");
api.Player.data.item.artists=[{name:"Artist A"}];delete api.Player.data.item.metadata["artist_name:1"];events.songchange();
assert.equal(client.messages.at(-1).track.artists,"Artist A, Artist B");
assert.equal(client.messages[1].track.cover,"https://i.scdn.co/image/"+"a".repeat(40));
api.Player.isPlaying=()=>false;events.onplaypause();
assert.equal(client.messages.at(-1).track.playing,false);
api.Player.data.item.uri="spotify:ad:1";events.songchange();
assert.equal(client.messages.at(-1).track,null);
api.Player.data.item.uri=uri;
(async()=>{
 const finish=()=>new Promise(resolve=>setImmediate(resolve));
 client.onmessage({data:JSON.stringify({type:"song_request",id:"1",kind:"search",value:"test song"})});
 await finish();
 assert.equal(client.messages.at(-1).status,"queued"); assert.equal(queued.length,1);
 client.onmessage({data:JSON.stringify({type:"song_request",id:"2",kind:"track",value:uri.split(":").pop()})});
 await finish(); assert.equal(client.messages.at(-1).status,"queued");assert.equal(queued.length,2);
 // Current-client regression: no searchDesktop definition; modal results are mixed.
 delete api.GraphQL.Definitions.searchDesktop;
 api.GraphQL.Definitions.searchModalResults={definitions:[{kind:"OperationDefinition",variableDefinitions:[{variable:{name:{value:"searchTerm"}}},{variable:{name:{value:"limit"}}}]}]};
 api.GraphQL.Request=async(def,vars)=>{
   const track={uri,name:"Test Song",artists:{items:[{profile:{name:"Artist A"}}]}};
   if(def==="track")return {data:{trackUnion:track}};
   assert.equal(vars.searchTerm,"test modal");
   assert.equal(vars.limit,10);
   assert.equal(vars.query,undefined);
   return {data:{searchModalResults:{items:[
     {item:{data:{uri:"spotify:playlist:"+uri.split(":").pop(),name:"Not a song"}}},
     {item:{data:{uri:uri.replace(/.$/,"x"),name:"Unplayable",playability:{playable:false}}}},
     {item:{data:track}}
   ]}}};
 };
 client.onmessage({data:JSON.stringify({type:"song_request",id:"modal",kind:"search",value:"test modal"})});
 await finish();assert.equal(client.messages.at(-1).status,"queued");assert.equal(queued.length,3);
 // URI-only search result resolves through the previously working direct-track lookup.
 api.GraphQL.Definitions.searchModalResults="modal";
 api.GraphQL.Request=async(def,vars)=>def==="track"?{data:{trackUnion:{uri,name:"Resolved",artists:[{name:"Artist"}]}}}:{data:{searchModalResults:{results:[{uri}]}}};
 client.onmessage({data:JSON.stringify({type:"song_request",id:"uri-only",kind:"search",value:"test modal"})});
 await finish();assert.equal(client.messages.at(-1).status,"queued");assert.equal(client.messages.at(-1).title,"Resolved");assert.equal(queued.length,4);
 // Unknown wrapper: resolve candidate only when title + artist match the search.
 api.GraphQL.Request=async(def,vars)=>def==="track"?{data:{trackUnion:{uri,name:"Admit It",artists:[{name:"Eazy Mac"}]}}}:{data:{newEnvelope:{rows:[{linkData:{trackUri:uri}}]}}};
 client.onmessage({data:JSON.stringify({type:"song_request",id:"unknown-wrapper",kind:"search",value:"Admit It Eazy Mac"})});
 await finish();assert.equal(client.messages.at(-1).status,"queued");assert.equal(queued.length,5);
 api.GraphQL.Request=async(def,vars)=>def==="track"?{data:{trackUnion:{uri,name:"Unrelated",artists:[{name:"Artist"}]}}}:{data:{newEnvelope:{rows:[{linkData:{trackUri:uri},token:"private-secret",email:"secret-address",title:"private-value"}]}}};
 client.onmessage({data:JSON.stringify({type:"song_request",id:"unknown-no-match",kind:"search",value:"Admit It Eazy Mac"})});
 await finish();assert.equal(client.messages.at(-1).status,"rejected");assert.equal(queued.length,5);
 const diag=client.messages.at(-1).search_diagnostic;
 assert.match(diag,/newEnvelope/);assert.match(diag,/track URI/);assert.doesNotMatch(diag,/private-secret|secret-address|private-value|spotify:track:/);
 // Actual user diagnostic: searchV2.topResultsV2.itemsV2[].item.data.
 // Non-track entities must be ignored; selecting the first playable track follows Spotify ranking.
 api.GraphQL.Request=async(def,vars)=>{
   assert.equal(def,"modal");
   assert.equal(vars.searchTerm,"Admit It Eazy Mac");
   const row=data=>({item:{__typename:"SearchResultItem",data},matchedFields:[]});
   return {data:{searchV2:{topResultsV2:{itemsV2:[
     row({__typename:"Artist",uri:"spotify:artist:"+uri.split(":").pop(),profile:{name:"Eazy Mac"}}),
     row({__typename:"Track",uri:uri.replace(/.$/,"x"),name:"Unavailable",playability:{playable:false}}),
     row({__typename:"Track",uri,name:"Admit It",albumOfTrack:{coverArt:{sources:[{url:"https://example.invalid/test"}]}},artists:{items:[{profile:{name:"Eazy Mac"}}]}}),
     row({__typename:"Album",uri:"spotify:album:"+uri.split(":").pop(),name:"An album"}),
     row({__typename:"Track",uri:uri.replace(/.$/,"z"),name:"Lower-ranked song",artists:{items:[]}})
   ]}}}};
 };
 client.onmessage({data:JSON.stringify({type:"song_request",id:"confirmed-itemsV2",kind:"search",value:"Admit It Eazy Mac"})});
 await finish();assert.equal(client.messages.at(-1).status,"queued");assert.equal(client.messages.at(-1).title,"Admit It");assert.equal(client.messages.at(-1).artists,"Eazy Mac");assert.equal(queued.at(-1),uri);assert.equal(queued.length,6);
 // Also support tracks-only itemsV2, preferring them to mixed results.
 api.GraphQL.Request=async()=>({data:{searchV2:{tracksV2:{itemsV2:[{item:{data:{uri,name:"Tracks-only",artists:[{name:"Eazy Mac"}]}}}]},topResultsV2:{itemsV2:[{item:{data:{uri:uri.replace(/.$/,"z"),name:"Lower-ranked"}}}]}}}});
 client.onmessage({data:JSON.stringify({type:"song_request",id:"track-itemsV2",kind:"search",value:"Tracks-only"})});
 await finish();assert.equal(client.messages.at(-1).status,"queued");assert.equal(client.messages.at(-1).title,"Tracks-only");assert.equal(queued.at(-1),uri);assert.equal(queued.length,7);
 delete api.GraphQL.Definitions.searchModalResults;
 client.onmessage({data:JSON.stringify({type:"song_request",id:"unavailable",kind:"search",value:"test"})});
 await finish();assert.equal(client.messages.at(-1).status,"rejected");assert.match(client.messages.at(-1).message,/Open Spotify Search once/);assert.equal(queued.length,7);
 api.GraphQL.Definitions.searchTracks="tracks";
 api.GraphQL.Request=async()=>({errors:[{message:"refused"}]});
 client.onmessage({data:JSON.stringify({type:"song_request",id:"refused",kind:"search",value:"test"})});
 await finish();assert.equal(client.messages.at(-1).status,"rejected");assert.equal(queued.length,7);
 api.GraphQL.Request=async()=>({data:{trackUnion:{uri,name:"Resolved",artists:[{name:"Artist"}]}}});
 api.Platform.PlayerAPI.addToQueue=async()=>{throw new Error("test refusal")};
 client.onmessage({data:JSON.stringify({type:"song_request",id:"3",kind:"track",value:uri.split(":").pop()})});
 await finish();assert.equal(client.messages.at(-1).status,"uncertain");
 client.onmessage({data:JSON.stringify({type:"settings",ok:true,settings:{requests_enabled:false}})});
 client.onmessage({data:JSON.stringify({type:"song_request",id:"4",kind:"search",value:"test"})});
 await finish();assert.equal(client.messages.at(-1).status,"rejected");
 // Regression: a never-resolving Spotify queue call must time out and release queueBusy.
 client.onmessage({data:JSON.stringify({type:"ready",version:1,request_diagnostics:true,settings:{requests_enabled:true}})});
 api.Platform.PlayerAPI.addToQueue=()=>new Promise(()=>{});
 client.onmessage({data:JSON.stringify({type:"song_request",id:"hung",kind:"track",value:uri.split(":").pop()})});
 await finish();assert.equal(client.messages.at(-1).stage,"queue");
 const timeout=timers.findLast(t=>t.active&&t.ms===7500);assert(timeout);timeout.fn();
 await finish();assert.equal(client.messages.at(-1).status,"uncertain");assert.match(client.messages.at(-1).message,/timed out/);
 assert(client.messages.some(m=>m.id==="hung"&&m.stage==="queue_timeout"));
 api.Platform.PlayerAPI.addToQueue=async()=>{};
 client.onmessage({data:JSON.stringify({type:"song_request",id:"after-hung",kind:"track",value:uri.split(":").pop()})});
 await finish();assert.equal(client.messages.at(-1).status,"queued");
 client.onmessage({data:JSON.stringify({type:"ready",version:1,heartbeat_timeout_ms:90000,settings:{requests_enabled:true}})});
 clock+=16000;intervals[0]();
 assert.equal(client.readyState,1);assert.equal(client.messages.at(-2).type,"heartbeat");assert.equal(client.messages.at(-1).type,"snapshot");
 client.onmessage({data:JSON.stringify({type:"heartbeat_ack"})});
 clock+=80000;intervals[0]();assert.equal(client.readyState,1);
 client.onmessage({data:JSON.stringify({type:"song_request",id:"expired",kind:"track",value:uri.split(":").pop(),expires_at_ms:clock-1})});
 await finish();assert.equal(client.messages.at(-1).status,"rejected");assert.match(client.messages.at(-1).message,/expired/);
 clock+=11000;intervals[0]();assert.equal(client.readyState,3);
 console.log("Delayed heartbeat survived; expired request rejected; genuinely stale socket closed.");
 console.log("Hung queue operation timed out; subsequent request succeeded.");
 console.log("Mocked metadata, legacy search, modal search, URI-only, unavailable search, refusals, direct track, and queue failure passed");
})().catch(e=>{console.error(e);process.exitCode=1});
