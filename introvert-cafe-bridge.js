/* D.I.C.K Spicetify bridge, v1.0.5.
   Installer replaces the local pairing key. No Spotify credentials are read. */
(() => {
  "use strict";
  const KEY = "__INTROVERT_CAFE_PAIRING_KEY__";
  const URL = "ws://127.0.0.1:8788";
  const VERSION = 1;
  const DEFAULT = {width:640,height:144,art:104,title_size:32,artist_size:24,background:"#21160E",accent:"#FFF0DB",secondary:"#DFC3A0",opacity:85,hide_paused:true,use_fallback:false,requests_enabled:false};
  let settings = {...DEFAULT}, modal = null, savePending=false;
  let socket, reconnect, heartbeat, retry = 1000, ready = false, lastAck = 0, diagnosticsEnabled=false, heartbeatTimeout=90000, independentHeartbeat=false;
  const tag = "[D.I.C.K]";
  function artwork(value) {
    if (typeof value !== "string") return "";
    if (/^spotify:image:[a-f0-9]{40}$/i.test(value))
      return "https://i.scdn.co/image/" + value.split(":").pop();
    if (/^https:\/\//i.test(value)) return value;
    return "";
  }
  let previousSnapshot=null,previousArtists=[];
  function snapshot() {
    const p = Spicetify.Player;
    const item = p.data?.item;
    const m = item?.metadata || {};
    const uri = item?.uri || m.entity_uri || "";
    if (!/^spotify:track:[a-zA-Z0-9]{22}$/.test(uri)) return null;
    const title = item.name || m.title || m.name;
    if (!title) return null;
    const artists = Array.isArray(item.artists)
      ? item.artists.map(a => typeof a === "string" ? a : a?.name).filter(Boolean)
      : [];
    {
      // The first artist may be unsuffixed; additional artists use :1, :2, etc.
      for (const k of Object.keys(m).filter(k => /^artist_name(?::\d+)?$/.test(k))
          .sort((a,b) => (Number(a.split(":")[1]) || 0) - (Number(b.split(":")[1]) || 0))) {
        if (m[k]) artists.push(m[k]);
      }
    }
    const albumImage=Array.isArray(item.album?.images)?[...item.album.images].sort((a,b)=>(b.width||0)-(a.width||0))[0]?.url:null;
    const cover = [m.image_xlarge_url,m.image_large_url,albumImage,m.image_url]
      .map(artwork).find(Boolean) || "";
    const playing = typeof p.isPlaying === "function" ? !!p.isPlaying() : !(p.data?.is_paused ?? p.data?.isPaused ?? true);
    const same=previousSnapshot?.uri===uri;
    let combined=[...new Set(artists)];
    if(same){const prior=previousArtists;if(combined.length<prior.length||prior.some(a=>!combined.includes(a)))combined=[...new Set([...prior,...combined])];}
    previousArtists=combined;
    previousSnapshot={uri,title:String(title),album:String(item.album?.name || m.album_title || m.album_name || (same?previousSnapshot.album:"")),artists:combined.join(", "),cover:cover||(same?previousSnapshot.cover:""),playing};
    return previousSnapshot;
  }
  function send() {
    if (!ready || socket?.readyState !== WebSocket.OPEN) return;
    try { socket.send(JSON.stringify({type:"snapshot",track:snapshot()})); }
    catch (e) { console.warn(tag,"Snapshot failed",e); }
  }
  function schedule() {
    clearTimeout(reconnect);
    reconnect = setTimeout(connect,retry);
    retry = Math.min(retry*2,10000);
  }
  function connect() {
    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) return;
    ready = false;
    let ws;
    try { ws = new WebSocket(URL); } catch(e) { schedule(); return; }
    socket = ws;
    const deadline = setTimeout(() => { if (!ready && socket === ws) ws.close(); },6000);
    ws.onopen = () => ws.send(JSON.stringify({type:"hello",version:VERSION,key:KEY,song_requests:true,release:"1.0.5"}));
    ws.onmessage = event => {
      if (socket !== ws) return;
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "ready" && msg.version === VERSION) {
          clearTimeout(deadline); ready = true; retry = 1000; lastAck=Date.now(); diagnosticsEnabled=msg.request_diagnostics===true;
          independentHeartbeat=Number.isFinite(msg.heartbeat_timeout_ms);
          heartbeatTimeout=independentHeartbeat?Math.max(90000,msg.heartbeat_timeout_ms):90000;
          settings={...DEFAULT,...msg.settings};
          if (modal?.root.isConnected) modal.load(settings);
          console.info(tag,"Connected to local companion"); send();
        } else if (msg.type === "ack" || msg.type === "heartbeat_ack") lastAck=Date.now();
        else if (msg.type === "styles") { if(modal?.root.isConnected) modal.loadStyles(msg); }
        else if (msg.type === "obs_config") { if(modal?.root.isConnected) modal.loadObsResult(msg); }
        else if (msg.type === "song_request") { handleSong(ws,msg); }
        else if (msg.type === "settings") {
          savePending=false;
          if (msg.ok) { settings={...DEFAULT,...msg.settings}; if(modal?.root.isConnected) modal.message.textContent="Saved. OBS updates automatically."; }
          else if(modal?.root.isConnected) modal.message.textContent=msg.error || "Save failed.";
        }
      } catch (_) {}
    };
    ws.onerror = () => ws.close();
    ws.onclose = event => {
      clearTimeout(deadline);
      if (socket !== ws) return;
      ready = false; socket = null; savePending=false; diagnosticsEnabled=false;
      console.info(tag,"Bridge disconnected; reconnect in "+retry+" ms (code "+event.code+")");
      if (event.code === 1008) console.warn(tag,"Pairing failed: reinstall extension.");
      schedule();
    };
  }
  let queueBusy = false;
  const trackPattern = /^spotify:track:[A-Za-z0-9]{22}$/;
  function deadline(promise,ms,message="Spotify lookup timed out") {
    let timer;
    return Promise.race([promise,new Promise((_,reject)=>{timer=setTimeout(()=>reject(new Error(message)),ms);})]).finally(()=>clearTimeout(timer));
  }
  function readTrack(raw) {
    const t=raw?.item?.data || raw?.track?.data || raw?.data || raw;
    if(!t || !trackPattern.test(t.uri || "") || typeof t.name!=="string") return null;
    if(t.playability?.playable===false || t.isPlayable===false || t.is_playable===false) return null;
    const artists=(Array.isArray(t.artists)?t.artists:t.artists?.items||[]).map(a=>a?.profile?.name||a?.name||a?.data?.profile?.name).filter(Boolean).join(", ");
    return {uri:t.uri,title:t.name,artists};
  }
  async function gql(name,vars) {
    const graph=Spicetify.GraphQL;
    const def=graph?.Definitions?.[name]||graph?.QueryDefinitions?.[name];
    if(!def||!graph.Request) throw new Error("Spotify "+name+" is unavailable in this client version.");
    const response=await graph.Request(def,vars);
    if(response?.errors?.length) throw new Error("Spotify lookup was refused or unavailable.");
    return response?.data||response;
  }
  function definition(name) {
    const graph=Spicetify.GraphQL;
    return graph?.Definitions?.[name]||graph?.QueryDefinitions?.[name];
  }
  // Use only definitions exposed by this running client (no hardcoded hashes or extracted tokens).
  function searchVariables(name,def,value) {
    const common={searchTerm:value,query:value,searchQuery:value,offset:0,limit:10,
      numberOfTopResults:5,includeAudiobooks:false,includeArtistHasConcertsField:false,
      includePreReleases:false,includeLocalConcertsField:false,includeAuthors:false};
    // A full GraphQL document exposes its actual variable declarations. Send only those.
    const op=def?.definitions?.find(d=>d.kind==="OperationDefinition");
    const variables=op?.variableDefinitions;
    if(Array.isArray(variables)&&variables.length){
      const result={};
      for(const v of variables){
        const key=v?.variable?.name?.value;
        if(Object.hasOwn(common,key)) result[key]=common[key];
        else if(/^(term|text|queryText)$/i.test(key)) result[key]=value;
      }
      return result;
    }
    // Persisted-query descriptors don't necessarily include an AST.
    return name==="searchDesktop" ? {
      searchTerm:value,offset:0,limit:10,numberOfTopResults:5,includeAudiobooks:false,
      includeArtistHasConcertsField:false,includePreReleases:false,includeLocalConcertsField:false,includeAuthors:false
    } : common;
  }
  function searchCandidates(data) {
    // Tracks-only sections are preferred over mixed "top results" sections.
    const roots=[data?.searchV2,data?.search,data?.searchModalResults,data?.searchModal,data].filter(Boolean);
    function listOf(section) {
      if(Array.isArray(section))return section;
      if(Array.isArray(section?.itemsV2))return section.itemsV2;
      if(Array.isArray(section?.items))return section.items;
      return null;
    }
    // Prefer a full track list, then the modal's ranked mixed results.
    // Spotify's current modal (confirmed by user diagnostic):
    // searchV2.topResultsV2.itemsV2[n].item.data
    let emptyTrackSection=false;
    for(const root of roots){
      const list=listOf(root.tracksV2)||listOf(root.tracks);
      if(list?.length)return {recognized:true,items:list};
      if(list)emptyTrackSection=true;
    }
    for(const root of roots){
      const list=listOf(root.topResultsV2)||listOf(root.topResults);
      if(list)return {recognized:true,items:list};
    }
    if(emptyTrackSection)return {recognized:true,items:[]};
    // Search modal result shape can vary. Walk only result containers and result item wrappers.
    const keys=["searchV2","search","searchModalResults","searchModal","results","items","itemsV2","sections","groups",
      "topResults","topResultsV2","tracks","tracksV2","item","entity","track","data","result"];
    const collected=[]; const seen=new Set(); let recognized=false;let visited=0;
    function walk(node,depth){
      if(!node||typeof node!=="object"||depth>9||visited++>500||seen.has(node))return;
      seen.add(node);
      if(Array.isArray(node)){
        recognized=true;for(const item of node)walk(item,depth+1);return;
      }
      const raw=node?.item?.data||node?.track?.data||node?.data||node;
      const uri=raw?.uri||node.uri;
      if(trackPattern.test(uri||"")){
        collected.push(raw.uri?raw:{...raw,uri});return;
      }
      // Do not descend into an album/artist/playlist/episode result and pick an unrelated track.
      if(typeof uri==="string"&&uri.startsWith("spotify:"))return;
      for(const key of keys)if(Object.hasOwn(node,key))walk(node[key],depth+1);
    }
    for(const root of roots)walk(root,0);
    return {recognized,items:collected};
  }
  function candidateURI(raw) {
    const t=raw?.item?.data||raw?.track?.data||raw?.data||raw;
    if(t?.playability?.playable===false||t?.isPlayable===false||t?.is_playable===false)return "";
    const uri=t?.uri||raw?.uri||raw?.item?.uri;
    return trackPattern.test(uri||"")?uri:"";
  }
  // Unexpected client schemas: inspect shape only, never include raw search data,
  // account information, access tokens, headers, or pairing secrets.
  function describeSearch(name,vars,data) {
    const lines=["Query: "+name,"Variable names: "+Object.keys(vars).join(", ")];
    let count=0;
    function visit(node,path,depth) {
      if(count++>=100||depth>10)return;
      if(node===null){lines.push(path+": null");return;}
      if(Array.isArray(node)){
        lines.push(path+": array ("+node.length+")");
        node.slice(0,2).forEach((v,i)=>visit(v,path+"["+i+"]",depth+1));
      }else if(typeof node==="object"){
        for(const [k,v] of Object.entries(node).slice(0,30)){
          // Keep field names, not field contents or arbitrary identifier keys.
          if(/^[A-Za-z_][A-Za-z0-9_]{0,60}$/.test(k)&&!/token|secret|password|authorization|cookie|email|credential|session/i.test(k))visit(v,path+"."+k,depth+1);
        }
      }else lines.push(path+": "+(typeof node==="string"&&trackPattern.test(node)?"track URI":typeof node));
    }
    visit(data,"response",0);
    return lines.join("\n").slice(0,5000);
  }
  function unexpectedCandidates(data) {
    const candidates=[], seen=new Set();let nodes=0;
    function walk(node,depth){
      if(!node||typeof node!=="object"||depth>12||nodes++>=1000||seen.has(node)||candidates.length>=10)return;
      seen.add(node);
      if(Array.isArray(node)){for(const child of node)walk(child,depth+1);return;}
      // Exclude non-track entities and explicit unavailable items, even if nested track links are present.
      const type=String(node.__typename||node.type||"");
      if(/^(album|artist|playlist|episode|show|audiobook|user)(?:$|Entity|Data|Response)/i.test(type))return;
      if(node.playability?.playable===false||node.isPlayable===false||node.is_playable===false)return;
      const uri=node.uri||node.trackUri||node._uri;
      if(typeof uri==="string"&&uri.startsWith("spotify:")){
        if(trackPattern.test(uri)&&!candidates.includes(uri))candidates.push(uri);
        return;
      }
      for(const [k,child] of Object.entries(node)){
        if(/recent|history|recommend|suggestion|related|album|artist|playlist|episode|podcast|audiobook|preview|context|owner|token|auth/i.test(k))continue;
        walk(child,depth+1);
      }
    }
    walk(data,0);
    return candidates;
  }
  function matchesQuery(track,value) {
    const tokens=v=>String(v||"").normalize("NFKD").toLowerCase().replace(/[^\p{L}\p{N}]+/gu," ").trim().split(/ +/).filter(Boolean);
    const query=tokens(value),metadata=new Set(tokens(track.title+" "+track.artists));
    // Unknown mixed response layouts may contain incidental track links; only queue if
    // all input words match actual song metadata and the song name matches at least one.
    const title=new Set(tokens(track.title));
    return query.length>0&&query.every(q=>metadata.has(q))&&query.some(q=>title.has(q));
  }
  async function lookup(kind,value) {
    if(kind==="track"){
      const uri="spotify:track:"+value;
      if(!trackPattern.test(uri)) throw new Error("Invalid Spotify track.");
      const data=await gql("getTrack",{uri});
      const track=readTrack(data?.trackUnion||data?.track);
      if(!track||track.uri!==uri) throw new Error("Track is unavailable or not playable.");
      return track;
    }
    if(kind!=="search"||typeof value!=="string"||!value.trim()||value.length>300) throw new Error("Invalid song search.");
    // The search page definition is sometimes loaded only after opening Spotify's search screen.
    const methods=["searchDesktop","searchTracks","searchModalResults"].filter(name=>definition(name));
    if(!methods.length){
      const exposed=[...new Set([...Object.keys(Spicetify.GraphQL?.Definitions||{}),...Object.keys(Spicetify.GraphQL?.QueryDefinitions||{})])].filter(k=>/search/i.test(k));
      throw new Error("No supported Spotify search query loaded. Open Spotify Search once and retry. Exposed: "+(exposed.join(", ")||"none"));
    }
    let lastShape="", diagnostics=[];
    for(const name of methods){
      const vars=searchVariables(name,definition(name),value);
      const data=await gql(name,vars);
      const {recognized,items}=searchCandidates(data);
      diagnostics.push(describeSearch(name,vars,data));
      if(!recognized){
        lastShape=name;
        for(const uri of unexpectedCandidates(data).slice(0,5)){
          // Reuse the proven direct-track resolver; no mutations until a match is verified.
          const track=await lookup("track",uri.split(":").pop());
          if(matchesQuery(track,value))return track;
        }
        continue;
      }
      for(const item of items){
        const uri=candidateURI(item);
        if(!uri)continue;
        const track=readTrack(item);
        if(track)return track;
        // Some modal results only contain a URI. Resolve through the same working direct-link route.
        return await lookup("track",uri.split(":").pop());
      }
      // A successful empty tracks result is authoritative; do not search an unrelated provider.
      const err=new Error("No playable song found. Try song title and artist.");
      err.searchDiagnostic=diagnostics.join("\n\n").slice(0,5000);throw err;
    }
    const err=new Error("Spotify search response format unsupported ("+lastShape+"). Please send the diagnostic output.");
    err.searchDiagnostic=diagnostics.join("\n\n").slice(0,5000);throw err;
  }
  async function handleSong(ws,msg) {
    let invoked=false,track=null;
    const expired=()=>Number.isFinite(msg.expires_at_ms)&&Date.now()>=msg.expires_at_ms;
    const transmit=(message)=>{
      if(socket!==ws||!ready||ws.readyState!==WebSocket.OPEN)return false;
      try{ws.send(JSON.stringify(message));return true;}catch{return false;}
    };
    const progress=stage=>{if(diagnosticsEnabled)transmit({type:"song_progress",id:msg.id,stage});};
    const reply=(status,message,diagnostic)=>transmit({type:"song_result",id:msg.id,status,message,...(track||{}),...(diagnostic?{search_diagnostic:diagnostic}:{})});
    progress("received");
    if(queueBusy){progress("busy");reply("rejected","Another request is processing.");return;}
    queueBusy=true;
    try {
      if(expired()){reply("rejected","Song request expired before processing.");return;}
      if(!settings.requests_enabled){reply("rejected","Song requests are disabled.");return;}
      if(!snapshot()) {reply("rejected","Start your Spotify playlist before requesting songs.");return;}
      if(typeof Spicetify.Platform?.PlayerAPI?.addToQueue!=="function"){reply("rejected","Add to queue is unavailable in this Spotify client.");return;}
      progress("lookup");
      track=await deadline(lookup(msg.kind,msg.value),10000);
      if(socket!==ws||!ready||ws.readyState!==WebSocket.OPEN||!settings.requests_enabled){reply("rejected","Connection or requests disabled.");return;}
      if(expired()){reply("rejected","Song request expired before adding to queue.");return;}
      if(!snapshot()){reply("rejected","No active song. Try again after playback resumes.");return;}
      invoked=true;progress("queue");
      // A hung Spotify promise must not keep queueBusy set forever. Its outcome
      // remains uncertain, because the underlying operation may still complete.
      const outcome=await deadline(Spicetify.Platform.PlayerAPI.addToQueue([{uri:track.uri}]),7500,"Spotify queue timed out");
      if(outcome===false||outcome?.success===false||outcome?.error) {progress("queue_failed");reply("uncertain","Spotify did not confirm the queue operation. Check manually.");return;}
      reply("queued","Added to Spotify queue.");
    }catch(e){
      const timedOut=invoked&&e?.message==="Spotify queue timed out";
      progress(invoked?(timedOut?"queue_timeout":"queue_failed"):"lookup_failed");
      console.warn(tag,"Song request "+(invoked?"queue failure":"lookup failure"));
      reply(invoked?"uncertain":"rejected",invoked?(timedOut?"Spotify queue timed out. Check the queue before retrying.":"Spotify did not confirm the queue operation. Check manually."):String(e?.message||"Song lookup failed.").slice(0,250),e?.searchDiagnostic);
    }finally{queueBusy=false;}
  }
  const fields = [["hide_paused","Hide when paused"],["use_fallback","Use Windows media fallback (enable if song information stops updating)"],["requests_enabled","Enable viewer song request"]];
  function element(tag,text,style) {
    const e=document.createElement(tag); if(text!==undefined) e.textContent=text;
    if(style) Object.assign(e.style,style); return e;
  }
  function openSettings() {
    const root=element("div",undefined,{display:"grid",gap:"14px",minWidth:"300px",maxHeight:"70vh",overflowY:"auto",padding:"4px"});
    const status=element("div","",{fontSize:"13px",color:"#b3b3b3"});root.append(status);
    const preview=element("iframe",undefined,{width:"100%",height:"150px",border:"0",background:"#141414",borderRadius:"8px"});
    preview.title="Live overlay preview";preview.src="http://127.0.0.1:8787/overlay?preview=1";
    const previewFallback=element("div","",{padding:"16px",background:"#21160e",borderRadius:"8px",fontSize:"14px",display:"none"});
    const previewTitle=element("strong",""), previewArtist=element("div","",{color:"#dfc3a0",marginTop:"4px"}), previewHint=element("small","Open Customise for the full design preview.",{display:"block",marginTop:"8px",color:"#b3b3b3"});
    previewFallback.append(previewTitle,previewArtist,previewHint);root.append(preview,previewFallback);
    let previewReady=false;
    function previewMessage(e){if(e.source===preview.contentWindow&&e.origin==="http://127.0.0.1:8787"&&e.data?.type==="introvert-preview-ready"){previewReady=true;preview.style.display="block";previewFallback.style.display="none";}}
    window.addEventListener("message",previewMessage);
    const previewDeadline=Date.now()+3000;
    function button(label,fn,primary=false){
      const b=element("button",label,{padding:"12px 16px",borderRadius:"10px",border:"none",cursor:"pointer",background:primary?"#1ed760":"#383838",color:primary?"#080808":"white",fontWeight:"600"});
      b.onclick=fn;return b;
    }
    const styleLabel=element("label","Banner style",{fontWeight:"600",display:"grid",gap:"6px"});
    const styleSelect=element("select",undefined,{width:"100%",padding:"10px",color:"#fff",background:"#282828",border:"1px solid #555",borderRadius:"6px",fontSize:"14px"});
    const styleSize=element("small","",{color:"#b3b3b3",fontWeight:"400"});
    styleSelect.append(element("option","Loading styles…"));styleSelect.disabled=true;
    styleLabel.append(styleSelect,styleSize);root.append(styleLabel);
    let stylesKey="",activeStyle="",stylePending=false,styleModes={},lastStyleFetch=0,selectionDeadline=0;
    function requestStyles(){if(ready&&socket?.readyState===WebSocket.OPEN){lastStyleFetch=Date.now();socket.send(JSON.stringify({type:"styles"}));}}
    function loadStyles(msg){
      if(!msg.ok){stylePending=false;styleSelect.value=activeStyle;message.textContent=msg.error||"Styles unavailable.";return;}
      if(msg.obs)loadObs(msg.obs);
      const key=JSON.stringify([msg.custom,msg.templates,msg.active]);
      if(key!==stylesKey){
        stylesKey=key;styleSelect.replaceChildren();styleModes={};
        if(![...msg.custom,...msg.templates].some(r=>r.id===msg.active)){
          const fallback=element("option","Current overlay (not in library)");fallback.value=msg.active||"";fallback.disabled=true;styleSelect.append(fallback);
        }
        for(const [label,items] of [["Custom designs",msg.custom],["Presets",msg.templates]]){
          const group=element("optgroup");group.label=label;
          if(!items.length){const empty=element("option","No custom styles yet");empty.disabled=true;group.append(empty);}
          for(const r of items){const option=element("option",r.name);option.value=r.id;group.append(option);styleModes[r.id]=r.mode;}
          styleSelect.append(group);
        }
      }
      activeStyle=msg.active||"";styleSelect.value=activeStyle;
      styleSize.textContent=msg.width+" × "+msg.height+" px — OBS browser source";
      if(msg.selected){stylePending=false;message.textContent="Style activated. OBS updates automatically.";}
      styleSelect.disabled=!ready||stylePending;
    }
    styleSelect.onchange=()=>{
      if(!ready||stylePending)return;
      stylePending=true;selectionDeadline=Date.now()+6000;styleSelect.disabled=true;message.textContent="Changing style…";
      socket.send(JSON.stringify({type:"select_style",id:styleSelect.value}));
    };
    const editors=element("div",undefined,{display:"grid",gridTemplateColumns:"1fr 1fr",gap:"8px"});
    function openEditor(mode){if(!ready){message.textContent="Start the local bridge first.";return;}if(stylePending){message.textContent="Wait for the style to finish changing.";return;}
      socket.send(JSON.stringify({type:"open_editor",mode}));}
    editors.append(button("Customise",()=>openEditor("customise"),true),button("Developer",()=>openEditor("developer")));root.append(editors);
    const bridgePanel=element("div",undefined,{display:"grid",gap:"8px",padding:"12px",border:"1px solid #444",borderRadius:"8px"});
    bridgePanel.append(element("strong","Bridge management"));
    const launchNote=element("small","Start the bridge using Start Bridge.vbs or Streamer.bot. Spotify cannot launch Windows programs directly.",{color:"#b3b3b3"});
    const stopButton=button("Stop Bridge",()=>{if(ready){socket.send(JSON.stringify({type:"shutdown"}));launchNote.textContent="Shutdown requested.";}});stopButton.disabled=!ready;
    bridgePanel.append(launchNote,stopButton);root.append(bridgePanel);
        root.append(element("div","Behaviours",{fontWeight:"600"}));
    const controls={};
    for(const [key,label] of fields){
      const row=element("label",undefined,{display:"flex",alignItems:"center",gap:"8px",fontSize:"14px"});
      const input=element("input");input.type="checkbox";controls[key]=input;row.append(input,element("span",label));root.append(row);
    }
    const obsPanel=element("details",undefined,{padding:"12px",border:"1px solid #444",borderRadius:"8px"});
    obsPanel.open=true;obsPanel.append(element("summary","OBS Integration",{fontWeight:"600",cursor:"pointer"}));
    const obsBody=element("div",undefined,{display:"grid",gap:"10px",marginTop:"12px"});obsPanel.append(obsBody);root.append(obsPanel);
    const obsStatus=element("div","Waiting for local bridge…",{fontSize:"13px",color:"#b3b3b3"});obsBody.append(obsStatus);
    const obsInputStyle={background:"#282828",color:"#fff",border:"1px solid #555",borderRadius:"6px",padding:"9px",width:"100%"};
    function obsField(label,input){const l=element("label",label,{display:"grid",gap:"5px",fontSize:"13px"});l.append(input);obsBody.append(l);}
    function obsCheck(label){const l=element("label",undefined,{display:"flex",alignItems:"center",gap:"8px",fontSize:"13px"}),i=element("input");i.type="checkbox";l.append(i,element("span",label));obsBody.append(l);return i;}
    const obsEnabled=obsCheck("Automatically synchronise OBS dimensions");
    const obsKeep=obsCheck("Preserve banner centre and keep on canvas");obsKeep.checked=true;
    const obsPort=element("input",undefined,obsInputStyle);obsPort.type="number";obsPort.min="1";obsPort.max="65535";obsPort.value="4455";obsField("OBS WebSocket port (localhost)",obsPort);
    const obsPassword=element("input",undefined,obsInputStyle);obsPassword.type="password";obsPassword.autocomplete="new-password";obsPassword.placeholder="Enter OBS WebSocket password";obsField("OBS WebSocket password",obsPassword);
    const obsClear=obsCheck("Forget saved password");
    const obsSource=element("select",undefined,obsInputStyle);obsField("Browser source",obsSource);
    const obsQuality=element("select",undefined,obsInputStyle);
    for(const [v,label] of [["1","1× — standard"],["2","2× — crisp (recommended)"],["3","3× — high"],["4","4× — maximum"]]){const o=element("option",label);o.value=v;obsQuality.append(o);}
    obsField("Render quality (keeps visible size)",obsQuality);
    const obsSizes=element("small","",{color:"#b3b3b3",lineHeight:"1.5",whiteSpace:"pre-line"});obsBody.append(obsSizes);
    const obsNotice=element("small","",{color:"#b3b3b3"});obsBody.append(obsNotice);
    let obsLoaded=false,obsPending=false,obsDeadline=0,obsDirty=false,obsSourceKey="";
    for(const el of [obsEnabled,obsKeep,obsPort,obsPassword,obsClear,obsSource,obsQuality]){el.onchange=()=>{obsDirty=true;};el.oninput=()=>{obsDirty=true;};}
    function loadObs(data,force=false){
      const cfg=data.config;
      if((!obsDirty&&!obsPending)||force||!obsLoaded){
        obsEnabled.checked=cfg.enabled;obsKeep.checked=cfg.keepPosition!==false;obsPort.value=String(cfg.port);obsQuality.value=String(cfg.quality||1);
        obsPassword.placeholder=data.hasPassword?"Saved password (leave blank to keep)":"Enter OBS WebSocket password";
      }
      const wanted=(!obsLoaded||force||!obsDirty&&!obsPending)?cfg.source:obsSource.value;
      const sourceNames=data.sources.map(s=>s.name);
      const key=JSON.stringify([sourceNames,wanted]);
      if(key!==obsSourceKey){
        obsSourceKey=key;obsSource.replaceChildren();const auto=element("option","Auto-detect all matching sources");auto.value="";obsSource.append(auto);
        for(const n of sourceNames){const o=element("option",n);o.value=n;obsSource.append(o);}
        if(wanted&&!sourceNames.includes(wanted)){const o=element("option",wanted+" (not detected)");o.value=wanted;obsSource.append(o);}
        obsSource.value=wanted;
      }
      obsLoaded=true;obsSave.disabled=!ready||obsPending;
      obsStatus.textContent=(data.state==="connected"?"● ":"○ ")+data.message;
      obsStatus.style.color=data.synced?"#1ed760":"#e3ac65";
      const targets=data.sources.filter(s=>!cfg.source||s.name===cfg.source);
      const effective=Math.max(1,Math.min(cfg.quality||1,Math.floor(4096/Math.max(...data.desired))));
      obsSizes.textContent="Banner: "+data.desired.join(" × ")+" px\nRequested: "+data.desired.map(n=>n*effective).join(" × ")+" px ("+effective+"×)"+(targets.length?"\n"+targets.map(s=>s.name+": "+s.width+" × "+s.height+" px ("+(s.density||1)+"×)").join("\n"):"");
      if(data.state==="connected"&&!data.synced)obsNotice.textContent=data.message;
      else if(data.synced&&!obsDirty&&!obsPending)obsNotice.textContent="OBS rendering confirmed.";
    }
    function loadObsResult(msg){
      obsPending=false;
      if(msg.ok){obsDirty=false;obsPassword.value="";obsClear.checked=false;loadObs(msg.obs,true);obsNotice.textContent=msg.obs.config.enabled?"Settings saved. OBS will synchronise automatically.":"Settings saved. Automatic sync disabled.";requestStyles();}
      else obsNotice.textContent=msg.error||"Unable to save OBS settings.";
    }
    const obsSave=button("Save OBS settings",()=>{
      if(!ready||obsPending)return;
      const port=Number(obsPort.value);
      if(!Number.isInteger(port)||port<1||port>65535){obsNotice.textContent="Port must be 1–65535.";return;}
      obsPending=true;obsDeadline=Date.now()+5000;obsNotice.textContent="Saving…";
      socket.send(JSON.stringify({type:"obs_config",config:{enabled:obsEnabled.checked,keepPosition:obsKeep.checked,quality:Number(obsQuality.value)||1,port,source:obsSource.value,password:obsPassword.value,clearPassword:obsClear.checked}}));
    });obsSave.disabled=true;obsBody.append(obsSave);
    const url=element("input",undefined,{background:"#282828",color:"#fff",border:"1px solid #555",padding:"9px",width:"100%"});
    url.readOnly=true;url.value="http://127.0.0.1:8787/overlay";root.append(element("span","OBS Browser Source URL"),url);
    const message=element("div","",{fontSize:"13px",minHeight:"18px"});root.append(message);
    const buttons=element("div",undefined,{display:"flex",gap:"8px",flexWrap:"wrap"});
    const save=button("Save behaviours",()=>{
      if(!ready||savePending)return;const cfg={};for(const [k,i] of Object.entries(controls))cfg[k]=i.checked;
      savePending=true;message.textContent="Saving…";socket.send(JSON.stringify({type:"settings",settings:cfg}));
      setTimeout(()=>{if(savePending){savePending=false;message.textContent="No save confirmation. Try again.";}},5000);
    },true);
    buttons.append(save,button("Copy URL",async()=>{try{await navigator.clipboard.writeText(url.value);message.textContent="URL copied.";}catch(_){url.select();message.textContent=document.execCommand("copy")?"URL copied.":"Press Ctrl+C to copy.";}}));root.append(buttons);
    const repo=element("a","GitHub — D.I.C.K v1.0.5",{fontSize:"12px",textAlign:"center",color:"#b3b3b3",textDecoration:"underline"});
    repo.href="https://github.com/Maidehnless/Maidehnless-Dynamic-Interactive-Control-Kit";repo.target="_blank";repo.rel="noopener noreferrer";
    repo.onclick=e=>{if(ready&&diagnosticsEnabled){e.preventDefault();socket.send(JSON.stringify({type:"open_repository"}));}};
    root.append(repo);
    function load(s){for(const [k,i] of Object.entries(controls))i.checked=s[k];}
    load(settings);modal={root,load,message,loadStyles,loadObsResult};
    let wasReady=ready;
    function tick(){if(!root.isConnected){window.removeEventListener("message",previewMessage);return;}status.textContent=ready?"● Local bridge connected":"○ Bridge offline — start the bridge";save.disabled=!ready||savePending;obsSave.disabled=!ready||obsPending||!obsLoaded;
      if(obsPending&&(!ready||Date.now()>obsDeadline)){obsPending=false;obsNotice.textContent="No save confirmation. Try again.";}
      stopButton.disabled=!ready;
      if(!ready)obsStatus.textContent="○ Local bridge offline";
      if(ready&&!wasReady){previewReady=false;preview.src=preview.src;lastStyleFetch=0;}
      if(!ready){stylePending=false;styleSelect.disabled=true;}
      if(stylePending&&Date.now()>selectionDeadline){stylePending=false;message.textContent="No style confirmation. Refreshing…";lastStyleFetch=0;}
      if(ready&&!stylePending&&Date.now()-lastStyleFetch>=3000)requestStyles();
      if(!previewReady&&Date.now()>previewDeadline){const t=snapshot();previewTitle.textContent=t?.title||"Now playing";previewArtist.textContent=t?.artists||"Waiting for Spotify";preview.style.display="none";previewFallback.style.display="block";}
      wasReady=ready;setTimeout(tick,500);}
    Spicetify.PopupModal.display({title:"D.I.C.K — Overlay",content:root,isLarge:true});requestStyles();setTimeout(tick,250);
  }
  function start() {
    if (!globalThis.Spicetify?.Player?.addEventListener || !Spicetify.Menu?.Item || !Spicetify.PopupModal) { setTimeout(start,500); return; }
    for (const name of ["songchange","onplaypause"])
      Spicetify.Player.addEventListener(name, () => { send(); setTimeout(send,150); });
    new Spicetify.Menu.Item("D.I.C.K Overlay",false,openSettings).register();
    heartbeat = setInterval(() => {
      if (!ready || socket?.readyState!==WebSocket.OPEN) return;
      if (Date.now()-lastAck>heartbeatTimeout) {
        console.warn(tag,"Bridge heartbeat acknowledgement timed out");
        socket.close();return;
      }
      if(independentHeartbeat) {
        try { socket.send(JSON.stringify({type:"heartbeat"})); } catch { socket.close();return; }
      }
      send();
    },3000);
    connect();

  }
  if (globalThis.__introvertCafeBridge) return;
  globalThis.__introvertCafeBridge = true;
  if (!/^[a-f0-9]{64}$/.test(KEY)) { console.warn(tag,"Run the companion installer first."); return; }
  start();
})();
