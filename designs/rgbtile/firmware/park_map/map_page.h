// map_page.h: the page http://<any park>/map. It asks its park for /map.json every 2 s and draws it.
#pragma once
static const char MAP_PAGE[] PROGMEM = R"=====(<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Park map</title><style>
body{margin:0;background:#101418;color:#e8ecef;font:16px system-ui,sans-serif;text-align:center}h1{font-size:20px;margin:16px 0 4px}p{margin:4px 16px;color:#a9b3bb}svg{display:block;margin:12px auto;max-width:94vw;max-height:74vh}a{color:#e8ecef}#w{color:#ff8a6b;font-weight:600}
</style></head><body><h1>Park map</h1><p id="t">Looking for parks...</p><p id="w"></p><svg id="m" viewBox="0 0 10 10"></svg><p id="u"></p><script>
const N='http://www.w3.org/2000/svg',$=i=>document.getElementById(i);
function el(p,t,a,s){const e=document.createElementNS(N,t);for(const k in a)e.setAttribute(k,a[k]);if(s)e.textContent=s;p.appendChild(e);return e}
function draw(d){const m=$('m'),P=d.parks.filter(p=>p.x>=0),W=d.parks.filter(p=>!(p.x>=0));m.textContent='';
const w=Math.max(0,...P.map(p=>p.x))+1,h=Math.max(0,...P.map(p=>p.y))+1;m.setAttribute('viewBox',`-24 -24 ${w*100+48} ${h*100+48}`);m.setAttribute('width',Math.min(w*150+30,1200));
for(const p of P){const g=el(m,'a',{href:'http://'+p.ip+'/'}),x=p.x*100,y=p.y*100;
el(g,'rect',{x:x+3,y:y+3,width:94,height:94,rx:8,fill:p.hot?'#8c2b1f':p.id==d.me?'#2f6f4f':'#26323b',stroke:'#5d707d','stroke-width':1.5});
const f=p.name.length>12?Math.max(6,150/p.name.length):12;el(g,'text',{x:x+50,y:y+54,fill:'#fff','font-size':f,'text-anchor':'middle'},p.name);
el(g,'circle',{cx:x+50+38*[0,1,0,-1][p.turn],cy:y+50+38*[-1,0,1,0][p.turn],r:3,fill:'#a9b3bb'});
if(p.charger)el(m,'text',{x:x+50+60*[0,1,0,-1][p.turn],y:y+54+58*[-1,0,1,0][p.turn],fill:'#ffd257','font-size':10,'text-anchor':'middle'},'USB');
p.sides.forEach((s,k)=>{const q=(k+p.turn)%4,a=[0,1,0,-1][q],b=[-1,0,1,0][q];if(s==3)el(m,'text',{x:x+50+a*42,y:y+50+b*42+4,fill:'#ff8a6b','font-size':12,'text-anchor':'middle'},'?');
if(p.bad>>k&1)el(m,'rect',{x:x+50+a*50-7,y:y+50+b*50-7,width:14,height:14,fill:'#ff4d3a'});else if(s==2)el(m,'circle',{cx:x+50+a*50,cy:y+50+b*50,r:3.5,fill:'#6fd39b'})})}
$('t').textContent=P.length+(P.length==1?' park':' parks')+' on the map. Tap one to open it.'+(d.odd?' Two parks disagree about their places: push the joints together.':'');
$('w').textContent=d.warning||'';$('u').textContent=W.length?'Not placed yet: '+W.map(p=>p.name+(p.bad?' (bad contact)':'')).join(', '):''}
async function go(){try{draw(await(await fetch('/map.json')).json())}catch(e){$('t').textContent='No answer from this park, trying again.'}setTimeout(go,2000)}go()
</script></body></html>)=====";
