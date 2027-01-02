// map_page.h: the page http://<any park>/map. It asks its park for /map.json every 2 s, draws it, and sends whole-set commands straight to each park on the map.
#pragma once
static const char MAP_PAGE[] PROGMEM = R"=====(<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Park map</title><style>
body{margin:0;background:#101418;color:#e8ecef;font:16px system-ui,sans-serif;text-align:center}h1{font-size:20px;margin:16px 0 4px}p{margin:4px 16px;color:#a9b3bb}svg{display:block;margin:12px auto;max-width:94vw;max-height:60vh}#w{color:#ff8a6b;font-weight:600}g{cursor:pointer}
button,input[type=text]{font:inherit;color:#e8ecef;background:#26323b;border:1px solid #5d707d;border-radius:8px;padding:10px 14px;margin:4px;min-height:44px}button:disabled{opacity:.4}label{display:block;margin:8px 16px;color:#a9b3bb}input[type=range]{width:min(320px,70vw);height:36px;vertical-align:middle}.r{margin:8px}
dialog{background:#1a2127;color:#e8ecef;border:1px solid #5d707d;border-radius:12px;max-width:340px}dialog::backdrop{background:#000a}
</style></head><body><h1>Park map</h1><p id="t">Looking for parks...</p><p id="w" role="alert"></p><svg id="m" viewBox="0 0 10 10"></svg><p id="u"></p>
<div class="r"><button id="on">All on</button><button id="off">All off</button><button id="keep">Keep this look</button></div><label>Brightness of all parks <input id="b" type="range" min="1" max="255" value="128"></label>
<div class="r"><button id="re">Restart the others</button><button id="cut">Others off</button></div><div class="r" id="pb" hidden><p>Choose a 4 digit PIN. It locks the settings, and this park then passes your Wi-Fi and the PIN to new parks joined to it.</p><input id="pn" type="text" inputmode="numeric" maxlength="4" aria-label="PIN" placeholder="PIN"><button id="ps">Set PIN</button></div><p id="s" role="status"></p>
<dialog id="d"><h1 id="dn"></h1><p id="di"></p><button id="dopen">Open</button><button id="dfind">Find it</button><br><input id="dname" type="text" maxlength="23" aria-label="New name" placeholder="Empty: original name"><input id="dpin" type="text" inputmode="numeric" maxlength="4" autocomplete="off" aria-label="PIN" placeholder="PIN"><button id="dset">Rename</button><br><button id="dx">Close</button></dialog><script>
const N='http://www.w3.org/2000/svg',$=i=>document.getElementById(i);let D=null,P=[],sel=null;
function el(p,t,a,s){const e=document.createElementNS(N,t);for(const k in a)e.setAttribute(k,a[k]);if(s)e.textContent=s;p.appendChild(e);return e}
const nm=p=>p.name=='WLED'||!p.name?'WLED-'+p.id:p.name;
function draw(d){D=d;const m=$('m'),W=d.parks.filter(p=>!(p.x>=0)),G=[],I=new Set(d.parks.map(p=>p.id));P=d.parks.filter(p=>p.x>=0);m.textContent='';
if(d.up>60)for(const p of P)p.sides.forEach((s,k)=>{const q=(k+p.turn)%4;if(s==2&&!I.has(p.next[k])&&!G.some(g=>g.id==p.next[k]))G.push({id:p.next[k],x:p.x+[0,1,0,-1][q],y:p.y+[-1,0,1,0][q]})});
const X=[...P,...G],x0=Math.min(0,...X.map(p=>p.x)),y0=Math.min(0,...X.map(p=>p.y)),w=Math.max(0,...X.map(p=>p.x))+1-x0,h=Math.max(0,...X.map(p=>p.y))+1-y0;
m.setAttribute('viewBox',`${x0*100-24} ${y0*100-24} ${w*100+48} ${h*100+48}`);m.setAttribute('width',Math.min(w*150+30,1200));
for(const g of G){el(m,'rect',{x:g.x*100+5,y:g.y*100+5,width:90,height:90,rx:8,fill:'none',stroke:'#ffd257','stroke-width':1.5,'stroke-dasharray':'6 5'});el(m,'text',{x:g.x*100+50,y:g.y*100+54,fill:'#ffd257','font-size':11,'text-anchor':'middle'},'WLED-'+g.id)}
for(const p of P){const g=el(m,'g',{tabindex:0,role:'button'}),x=p.x*100,y=p.y*100,n=nm(p);g.onclick=()=>menu(p);g.onkeydown=e=>{if(e.key=='Enter')menu(p)};
el(g,'rect',{x:x+3,y:y+3,width:94,height:94,rx:8,fill:p.hot?'#8c2b1f':p.id==d.me?'#2f6f4f':'#26323b',stroke:'#5d707d','stroke-width':1.5});
el(g,'text',{x:x+50,y:y+54,fill:'#fff','font-size':n.length>9?Math.max(6,115/n.length):12,'text-anchor':'middle'},n);
if(p.rssi&&p.rssi<-78)el(g,'text',{x:x+50,y:y+70,fill:'#ffd257','font-size':8,'text-anchor':'middle'},'weak Wi-Fi');
el(g,'circle',{cx:x+50+38*[0,1,0,-1][p.turn],cy:y+50+38*[-1,0,1,0][p.turn],r:3,fill:'#a9b3bb'});
if(p.charger)el(m,'text',{x:x+50+60*[0,1,0,-1][p.turn],y:y+54+58*[-1,0,1,0][p.turn],fill:'#ffd257','font-size':10,'text-anchor':'middle'},'USB');
p.sides.forEach((s,k)=>{const q=(k+p.turn)%4,a=[0,1,0,-1][q],b=[-1,0,1,0][q];if(s==3)el(m,'text',{x:x+50+a*42,y:y+50+b*42+4,fill:'#ff8a6b','font-size':12,'text-anchor':'middle'},'?');
if(p.bad>>k&1)el(m,'rect',{x:x+50+a*50-7,y:y+50+b*50-7,width:14,height:14,fill:'#ff4d3a'});else if(s==2)el(m,'circle',{cx:x+50+a*50,cy:y+50+b*50,r:3.5,fill:I.has(p.next[k])?'#6fd39b':'#ffd257'})})}
$('t').textContent=P.length+(P.length==1?' park':' parks')+' on the map. Tap one.'+(d.odd?' Two parks disagree about their places: push the joints together.':'')+(d.held==2?' The others are switched off.':'');
$('w').textContent=d.warning||'';$('pb').hidden=d.pin;if(d.pin&&d.asks)say('Passing the Wi-Fi to a new park. This takes about a minute for each step away from this park.');$('u').textContent=(G.length?'Joined, but not heard over Wi-Fi: '+G.map(g=>'WLED-'+g.id).join(', ')+'. Set up its Wi-Fi. If all parks say this, the router blocks messages between devices (guest network or client isolation). ':'')+(W.length?'Not placed yet: '+W.map(p=>nm(p)+' at '+p.ip+(p.bad?' (bad contact)':'')).join(', '):'');
const c=P.find(p=>p.charger);$('re').disabled=!c||d.held>0;$('cut').disabled=!c;$('cut').textContent=d.held?'Others on':'Others off'}
const say=t=>{$('s').textContent=t};
async function all(o,t){if(!P.length)return;say('Sending...');const r=await Promise.allSettled(P.map(p=>fetch('http://'+p.ip+'/json/state',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(o),signal:T(6000)}).then(a=>{if(!a.ok)throw 0})));
const f=P.filter((p,i)=>r[i]&&r[i].status!='fulfilled');say(f.length?'No answer from '+f.map(nm).join(', ')+'. Try again.':t)}
const T=m=>{const c=new AbortController;setTimeout(()=>c.abort(),m);return c.signal};
const post=(p,u)=>fetch('http://'+p.ip+u,{method:'POST',signal:T(6000)}).then(r=>{if(!r.ok)throw r.status});
$('on').onclick=()=>all({on:true},'All parks are on.');$('off').onclick=()=>all({on:false},'All parks are off.');$('b').onchange=e=>all({on:true,bri:+e.target.value},'Brightness sent.');
$('keep').onclick=()=>{if(confirm('Every park starts with the look it has now whenever its power comes on. Save?'))all({psave:1,n:'At power-on',ib:true,sb:true,bootps:1},'Saved in every park.')};
async function others(w,t){const c=P.find(p=>p.charger);if(!c)return;try{await post(c,'/map/others?do='+w);say(t);if(c.id!=D.me&&w=='off')location.href='http://'+c.ip+'/map'}catch(e){say('The park with the charger did not answer.')}}
$('re').onclick=()=>{if(confirm('Switch off all parks except the one with the charger for 2 seconds?'))others('restart','The others are starting again. This takes about a minute.')};
$('cut').onclick=()=>D.held?others('on','The others are starting again. This takes about a minute.'):confirm('Switch off all parks except the one with the charger? They stay off until you press Others on here, or the charger is unplugged.')&&others('off','The others are off.');
function menu(p){sel=p;$('dn').textContent=nm(p);$('di').textContent='WLED-'+p.id+', '+p.ip+(p.rssi?', Wi-Fi '+p.rssi+' dBm':'')+', park firmware '+(p.version||'old');$('dname').value=p.name=='WLED'?'':p.name;$('dpin').hidden=!D.pin;$('d').showModal()}
$('ps').onclick=()=>fetch('/map/pin',{method:'POST',body:new URLSearchParams({n:$('pn').value})}).then(r=>say(r.ok?'PIN set. Write it down.':'Use 4 digits, not 0000.'),()=>say('No answer.'));
$('dx').onclick=()=>$('d').close();$('dopen').onclick=()=>{location.href='http://'+sel.ip+'/'};$('dfind').onclick=()=>{post(sel,'/map/find').then(()=>say(nm(sel)+' blinks white for 5 seconds.'),()=>say('No answer.'));$('d').close()};
$('dset').onclick=()=>{const n=$('dname').value.trim(),c=$('dpin').value,b=new URLSearchParams({n});if(c)b.set('c',c);fetch('http://'+sel.ip+'/map/name',{method:'POST',body:b,signal:T(6000)}).then(r=>say(r.ok?'Renamed.':r.status==401?'Not renamed: enter your 4 digit PIN. After a wrong one, wait 3 seconds.':n?'Not renamed: use up to 23 letters.':'This park has no original name. Type one.'),()=>say('No answer.'));$('d').close()};
async function go(){try{draw(await(await fetch('/map.json',{signal:T(6000)})).json())}catch(e){$('t').textContent='No answer from this park, trying again.'}setTimeout(go,2000)}go()
</script></body></html>)=====";
