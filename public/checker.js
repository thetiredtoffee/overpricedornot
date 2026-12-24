{
const $=i=>document.getElementById(i), F=['ask','type','floor','sqm','lease'];
const small=/^(of|the)$/i, MON='Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
const EXP={AVE:'Avenue',ST:'Street',RD:'Road',CRES:'Crescent',DR:'Drive',CL:'Close',CTRL:'Central',PK:'Park',NTH:'North',STH:'South',BT:'Bukit',LOR:'Lorong',JLN:'Jalan',PL:'Place',TER:'Terrace',GDNS:'Gardens',HTS:'Heights',UPP:'Upper',TG:'Tanjong',KG:'Kampong',"C'WEALTH":'Commonwealth'};
const nice=s=>s.split(' ').map((w,i)=>i===0&&w==='ST.'?'St.':EXP[w]||w.toLowerCase().replace(/(^|[\/-])[a-z]/g,c=>c.toUpperCase())).join(' ');
const ty=s=>s==='EXECUTIVE'?'Executive':s==='MULTI-GENERATION'?'Multi-generation':s[0]+'-room';
const money=v=>'S$'+Math.round(v).toLocaleString('en-SG'), k=v=>money(Math.round(v/1000)*1000);
const mon=m=>MON[+m.slice(5)-1]+' '+m.slice(0,4);
const uniq=a=>[...new Set(a)], mode=a=>{const c={};let b=a[0];a.forEach(x=>{c[x]=(c[x]||0)+1;if(c[x]>c[b])b=x});return b};
const byNum=new Intl.Collator('en',{numeric:true}).compare;
const q=(a,p)=>{const h=p*(a.length-1),l=Math.floor(h);return a[l]+(a[Math.ceil(h)]-a[l])*(h-l)};
let D=[],E={},P=[],S=[],L={},at={},res=null,hold=null,reach='';
const fill=(id,vals,lab,keep)=>{const e=$(id);e.replaceChildren(...vals.map(v=>new Option(lab(v),v)));if(vals.includes(keep))e.value=keep};
const val=i=>$(i).value, n=i=>+val(i).replace(/[^\d.]/g,'');
const words=s=>s.toLowerCase().replace(/[^a-z0-9' ]+/g,' ').split(' ').filter(w=>w&&!/^(blk|block|singapore)$/.test(w)).map(w=>w.replace(/^s(?=\d{6}$)/,''));
// Straight-line metres between two [latitude, longitude] points. Flat-earth maths is close enough across Singapore.
const metres=(a,b)=>Math.hypot((a[0]-b[0])*110574,(a[1]-b[1])*111290);
const far=m=>m<995?Math.max(10,Math.round(m/10)*10)+'\u00a0m':+(m/1000).toFixed(2)+'\u00a0km';
// Where the flat is. For a whole street, the middle of its blocks.
function spot(){
  if(at.block)return L[at.block+'|'+at.street];
  const l=P.filter(p=>p.street===at.street&&p.town===at.town).map(p=>L[p.block+'|'+p.street]).filter(Boolean);
  return l.length?[0,1].map(i=>l.reduce((t,p)=>t+p[i],0)/l.length):undefined;
}
const place=p=>(p.block?p.block+' ':'')+nice(p.street);
const local=()=>D.filter(d=>d.street===at.street&&d.town===at.town&&(!at.block||d.block===at.block));
// Flat types in this block with no recent sale: The last sale, or a stand-in if there has never been one
const quiet=()=>at.block&&E[at.block+'|'+at.street]||[];
function details(typed){
  if(!typed){
    const t=local().map(d=>d.type),e=quiet(),old=e.reduce((a,b)=>b.last>a.last||b.last===a.last&&b.type==='4 ROOM'?b:a,e[0]),v=uniq([...t,...e.map(d=>d.type)]).sort();
    fill('type',v,s=>ty(s).replace(/-[rg]/,m=>m.toUpperCase()),v.includes(val('type'))?val('type'):t.length?mode(t):old.type);
  }
  const t=local().filter(d=>d.type===val('type')),e=quiet().find(d=>d.type===val('type'));
  if(t.length){$('sqm').value=mode(t.map(d=>d.sqm));$('lease').value=mode(t.map(d=>d.lease))}
  else if(e){$('sqm').value=e.sqm;$('lease').value=e.lease}
}
// Same steps as the tested method: Block, then 500 m, then 1 km. At least 5 sales, or no answer.
let memo={};
function check(){
  const a={ask:n('ask'),town:at.town,street:at.street,block:at.block,type:val('type'),sqm:n('sqm'),floor:n('floor'),lease:n('lease')};
  if(!a.ask||!a.sqm||!a.floor||!a.lease)return{a,missing:true};
  const key=[a.town,a.street,a.block,a.type,a.sqm,a.floor,a.lease,reach].join('|');
  if(memo.key!==key)memo={key,...similar(a)};
  return memo.s?judge(memo,a):{...memo,a,few:true};
}
function judge(m,a){
  const gap=a.ask-m.mid,pc=gap/m.mid;
  return{...m,a,gap,pc,band:a.ask>m.hi&&pc>.05?'above':a.ask<m.lo&&pc<-.05?'below':'usual'};
}
function similar(a){
  const here=spot(),sz=(d,x)=>Math.abs(d.sqm-a.sqm)<=x,p=D.filter(d=>d.type===a.type&&sz(d,8)),alike=p.filter(d=>Math.abs(d.lease-a.lease)<=7);
  const away=here?alike.flatMap(d=>{const l=L[d.block+'|'+d.street],m=l?metres(here,l):Infinity;return m<=1000?[{...d,away:m}]:[]}):[];
  const own=a.block?p.filter(d=>d.street===a.street&&d.block===a.block&&sz(d,5)):alike.filter(d=>d.street===a.street&&d.town===a.town);
  const sets={own,500:away.filter(d=>d.away<=500),1000:away},enough=k=>sets[k]?.length>=5;
  const count={own:own.length,500:sets[500].length,1000:away.length},tier=enough(reach)?reach:['own','500','1000'].find(enough);
  if(!tier)return{count};
  const s=sets[tier].map(d=>({...d,adj:d.price/d.sqm*a.sqm*(1+.005*(a.floor-d.storey-1))})),v=s.map(d=>d.adj).sort((x,y)=>x-y);
  return{s,count,tier,lo:q(v,.1),mid:q(v,.5),hi:q(v,.9)};
}
const WITHIN={500:'within 500 m',1000:'within 1 km'};
// Which sales to compare with. A choice with fewer than 5 sales can't be picked.
function choices(r){
  $('reach').hidden=!r.count;if(!r.count)return;
  $('own').textContent=r.a.block?'This Block':'This Street';
  document.querySelectorAll('#reach input').forEach(i=>{
    const c=r.count[i.value];i.disabled=c<5;i.checked=i.value===r.tier;
    i.parentNode.querySelector('small').textContent=c+(c===1?' sale':' sales');
  });
}
function show(){
  span=null;scene();
  const r=res=check(),ok=!!r.s;
  note(r);choices(r);near();
  $('chart').style.display=ok?'':'none';$('two').hidden=$('step').hidden=!ok;
  if(!ok){
    $('verdict').textContent=r.missing?'Fill In the Rest of the Flat':'Not Enough Sales to Tell';
    $('why').textContent=r.missing?'The price, size, floor and lease year are all needed.':'Fewer than 5 similar flats sold '+(spot()?'within 1 km':'in this block')+' since '+mon(D.at(-1).month)+'. Any answer would be a guess.';
    return;
  }
  answer();
  $('count').textContent=r.s.length+' Similar Sales';
  const from=r.a.block?'Block '+r.a.block:'the middle of '+nice(r.a.street),few=r.count.own<5;
  $('how').textContent=(r.tier==='own'?r.a.block?'All in Block '+r.a.block+'.':'All on '+nice(r.a.street)+'.':(few?'Too few '+(r.a.block?'in Block '+r.a.block:'on this street')+' alone, so this uses sales ':'Sales ')+WITHIN[r.tier]+' of '+(few&&r.a.block?'it':from)+'.')+
    ' Same flat type, similar size'+(r.tier==='own'&&r.a.block?'':' and lease')+', sold since '+mon(D.at(-1).month)+'. The price line above evens out floor and size.';
  rows();draw();
}
// Say so when this flat type has no recent sale in the block, and when the size and lease are stand-ins
function note(r){
  const e=quiet().find(d=>d.type===r.a.type),el=$('note');el.hidden=!e;if(!e)return;
  const flat=ty(e.type)+' flat',yr=new Date().getFullYear(),from=WITHIN[r.tier],b=document.createElement('b');
  if(e.last){
    b.textContent='No recent '+flat+' sale in Block '+e.block+'.';
    el.replaceChildren(b,' The last one was in '+mon(e.last)+(r.s?', so this uses '+flat+'s '+from+'.':'.'));return;
  }
  b.textContent='No '+flat+' in Block '+e.block+' has been resold since 2017'+(r.s?', so this is a stand-in.':'.');
  const fresh=e.lease&&e.lease>yr-4;
  el.replaceChildren(b,(r.s?' It uses '+flat+'s sold '+from+(r.tier==='1000'?', which is a rougher guide than usual.':'.'):'')+(e.sqm&&e.lease?' The size and lease year are estimates, so check them against the listing.':' Fill in the size and lease year from the listing.')+
    (fresh?' The block was finished around '+(e.lease-1)+'. Most flats can\u2019t be resold in their first 5 years, so check that this one can be sold yet.':r.s&&e.lease>yr-10?' Newer blocks like this often sell for a little more than the estimate.':''));
}
// The words that depend on the asking price
function answer(){
  const r=res,p=Math.abs(Math.round(r.pc*100)),dir=r.gap>=0?'more':'less';
  $('verdict').textContent=r.band==='above'?'Yes. It\u2019s '+k(r.gap)+' above similar flats':r.band==='below'?'No. It\u2019s '+k(-r.gap)+' below similar flats':'No. It\u2019s in the usual range';
  const b=document.createElement('b');b.textContent=k(r.lo)+' to '+k(r.hi);
  $('why').replaceChildren('Flats like this usually go for ',b,'. The asking price is '+(p?p+'% '+dir+' than':'about the same as')+' the middle of those sales.');
  worth();
}
// What the records can't show: The buyer puts their own price on it.
const plus=i=>+val(i).replace(/\D/g,'');
function worth(){
  const r=res;if(!r?.s)return;
  const under=r.s.filter(d=>d.adj<r.a.ask).length,all=r.s.length;
  $('wh').textContent=r.band==='above'?'Is It Worth the Extra?':r.band==='below'?'Why Is It Cheaper?':'Is It Worth It to You?';
  $('wp').textContent=(under===all?'All '+all+' similar flats':under===0?'None of the '+all+' similar flats':under+' of the '+all+' similar flats')+' sold for less than this, after evening out floor and size. '+
    (r.band==='above'?'So this one should be nicer than most of them.':r.band==='below'?'Find out why before you celebrate.':'So it should be about as nice as a typical one.')+' Put your own price on what the records can\u2019t show.';
  const x=r.mid+plus('reno')+plus('view')-plus('fix'),g=x-r.a.ask,none=!plus('reno')&&!plus('view')&&!plus('fix');
  $('yours').textContent=none?'With nothing added, a typical one goes for about '+k(r.mid)+'.':'It\u2019s worth about '+k(x)+' to you. '+(Math.abs(g)<1000?'That matches the asking price.':g<0?'The asking price is '+k(-g)+' more than that.':'The asking price is '+k(g)+' less than that.');
}
// Nearest first when the sales come from around the block, newest first within it
const SORT={near:(a,b)=>a.away-b.away,new:()=>0,low:(a,b)=>a.storey-b.storey,high:(a,b)=>b.storey-a.storey,less:(a,b)=>a.price-b.price,most:(a,b)=>b.price-a.price};
function rows(){
  const wide=res.s[0].away!==undefined,o=$('sort');
  o.querySelector('[value=near]').hidden=!wide;
  if(!o.value||!wide&&o.value==='near')o.value=wide?'near':'new';
  $('rows').replaceChildren(...[...res.s].sort(SORT[o.value]).map(d=>{
    const price=el('td',money(d.price)),when=el('span',(wide?', ':'')+mon(d.month).replace(' ','\u00a0')),sqm=d.sqm+'\u00a0sqm';
    price.className='n';when.className='when';
    return el('tr',el('td',mon(d.month)),el('td','Blk '+d.block+(wide?' '+nice(d.street):', '+sqm),
      el('small',wide?sqm+', '+(d.away?far(d.away)+'\u00a0away':'same\u00a0block'):'',when)),el('td',d.storey+' to '+(d.storey+2)),price)}));
  $('sales').scrollTop=0;trim($('sales'));
}
// Each sale is a dot on the price line. The ring is the asking price and can be dragged.
const HINT=matchMedia('(pointer:coarse)').matches?'Each dot is one sale. Slide a finger across the dots or use the arrows to see each one. Drag the ring to try another price.':'Each dot is one sale. Point at a dot or use the arrows to see it, or drag the ring to try another price.';
let pts=[],base=0,chosen=-1,sweep=false,scale=null,span=null;
function draw(){
  if(!res?.s)return;
  const w=$('chart').clientWidth;if(!w)return;
  const r=res,v=r.s.map(d=>d.adj);
  if(!span){let lo=Math.min(...v,r.a.ask),hi=Math.max(...v,r.a.ask);const m=(hi-lo||r.mid*.1)*.07;span=[lo-m,hi+m]}
  const[lo,hi]=span;scale={lo,hi,w};
  const x=z=>(z-lo)/(hi-lo)*w;
  let R=v.length>150?3.5:v.length>60?5:8,top;
  do{const c={};top=0;v.forEach(z=>{const i=Math.round(x(z)/(2*R+1));c[i]=(c[i]||0)+1;top=Math.max(top,c[i])});if(top*(2*R+1)<=150)break;R-=.5}while(R>1.5);
  const y=58+Math.max(top*(2*R+1),34)+20,n={};base=y;
  pts=r.s.map(d=>{const c=Math.round(x(d.adj)/(2*R+1));n[c]=(n[c]||0)+1;return{d,x:c*(2*R+1),y:y-15-(n[c]-.5)*(2*R+1)}}).sort((a,b)=>a.d.adj-b.d.adj);
  const a=x(r.lo),b=x(r.hi),wide=b-a>190,mid=Math.min(Math.max((a+b)/2,96),w-96);
  $('chart').setAttribute('viewBox',`0 0 ${w} ${b-a>380?y+44:y+66}`);$('chart').setAttribute('height',b-a>380?y+44:y+66);
  $('chart').innerHTML=pts.map(p=>`<circle cx="${p.x}" cy="${p.y}" r="${R}" fill="var(${p.d.adj>=r.lo&&p.d.adj<=r.hi?'--teal':'--dot'})"/>`).join('')+
  `<circle id="hit" r="${R+4}" fill="none" stroke="var(--ink)" stroke-width="2.5" visibility="hidden"/>
  <path d="M6 ${y}H${w-6}" stroke="var(--hair)" stroke-width="12" stroke-linecap="round"/><path d="M${a} ${y}H${b}" stroke="var(--teal)" stroke-width="12" stroke-linecap="round"/>`+
  (wide?`<text class="end" x="${a-6}" y="${y+34}">${k(r.lo)}</text><text class="end" x="${b+6}" y="${y+34}" text-anchor="end">${k(r.hi)}</text>`:`<text class="end" x="${mid}" y="${y+34}" text-anchor="middle">${k(r.lo)} to ${k(r.hi)}</text>`)+
  `<text x="${mid}" y="${b-a>380?y+34:y+56}" text-anchor="middle">Usual Range</text>
  <g class="knob" tabindex="0" role="slider" aria-label="Asking price" aria-valuemin="${Math.round(lo)}" aria-valuemax="${Math.round(hi)}">
  <circle cx="0" cy="${y}" r="34" fill="transparent"/><path d="M0 36V${y-14}" stroke="var(--ink)" stroke-width="2.5"/><circle class="ring" cx="0" cy="${y}" r="13" fill="var(--paper)" stroke="var(--ink)" stroke-width="6"/>
  <g class="tag"><rect y="4" height="34" rx="5" fill="var(--ink)"/><text class="big" y="28" text-anchor="middle"></text></g></g>`;
  spotlight(-1);slide(x(r.a.ask));
}
// Moves the ring without redrawing anything else
function slide(X){
  const g=chart.querySelector('.knob'),t=g.querySelector('.tag'),box=t.firstElementChild,txt=t.lastElementChild,tag=money(res.a.ask),bw=tag.length*9.6+26;
  g.setAttribute('transform',`translate(${X.toFixed(2)} 0)`);
  t.setAttribute('transform',`translate(${(Math.min(Math.max(X,bw/2),scale.w-bw/2)-X).toFixed(2)} 0)`);
  if(txt.textContent!==tag){txt.textContent=tag;box.setAttribute('x',-bw/2);box.setAttribute('width',bw);g.setAttribute('aria-valuenow',res.a.ask);g.setAttribute('aria-valuetext',tag)}
}
const chart=$('chart'),at$=v=>(v-scale.lo)/(scale.hi-scale.lo)*scale.w;
const setAsk=v=>{$('ask').value=v.toLocaleString('en-SG');res=judge(memo,{...res.a,ask:v});answer()};
const round=v=>Math.max(1000,Math.round(v/1000)*1000);
function step(){
  if(!hold)return;hold.frame=0;
  const X=Math.min(Math.max(hold.x-hold.left-hold.off,0),scale.w),v=round(scale.lo+X/scale.w*(scale.hi-scale.lo));
  if(v!==res.a.ask)setAsk(v);
  slide(X);
}
chart.addEventListener('pointerdown',e=>{
  if(hold)return;
  const box=chart.getBoundingClientRect(),tag=e.target.closest('.tag'),low=e.clientY-box.top>base-14;
  if(!e.target.closest('.knob')||!tag&&!low){
    if(e.pointerType!=='mouse'){sweep=true;chart.setPointerCapture(e.pointerId);find(e,1/0)}
    return;
  }
  e.preventDefault();chart.setPointerCapture(e.pointerId);
  const left=chart.getBoundingClientRect().left;
  hold={id:e.pointerId,x:e.clientX,left,off:e.clientX-left-at$(res.a.ask),frame:0};
});
// Without this, phones treat the drag as a scroll and drop the ring
chart.addEventListener('touchstart',e=>{if(hold)e.preventDefault()},{passive:false});
chart.addEventListener('pointermove',e=>{
  if(hold){if(e.pointerId===hold.id){hold.x=e.clientX;hold.frame||=requestAnimationFrame(step)}return}
  if(sweep||e.pointerType==='mouse')find(e,sweep?1/0:24);
});
// The dot nearest to the pointer, if there is one within reach. A finger covers the dots, so it doesn't have to be exact.
function find(e,within){
  const r=chart.getBoundingClientRect(),X=e.clientX-r.left,Y=e.clientY-r.top;
  let best=-1;pts.forEach((p,i)=>{const d=Math.hypot(p.x-X,p.y-Y);if(d<within){within=d;best=i}});
  spotlight(best);
}
function spotlight(i){
  chosen=i;const p=pts[i],h=$('hit');h.setAttribute('visibility',p?'visible':'hidden');
  if(!p){$('tip').textContent=HINT;return}
  h.setAttribute('cx',p.x);h.setAttribute('cy',p.y);const d=p.d;
  $('tip').replaceChildren(el('b',money(d.price)),' in '+mon(d.month)+'. Block '+d.block+' '+nice(d.street)+', floor '+d.storey+' to '+(d.storey+2)+', '+d.sqm+' sqm'+(d.away?', '+far(d.away)+' away':'')+'.');
}
const move=by=>spotlight(chosen<0?(by>0?0:pts.length-1):(chosen+by+pts.length)%pts.length);
$('prev').addEventListener('click',()=>move(-1));$('next').addEventListener('click',()=>move(1));
const settle=()=>{const X=at$(res.a.ask);if(X<scale.w*.04||X>scale.w*.96){span=null;draw()}else slide(X)};
const drop=e=>{sweep=false;if(!hold||e.pointerId!==hold.id)return;cancelAnimationFrame(hold.frame);step();hold=null;settle()};
chart.addEventListener('pointerup',drop);chart.addEventListener('pointercancel',drop);
chart.addEventListener('pointerleave',e=>{if(!hold&&e.pointerType==='mouse'&&pts.length)spotlight(-1)});
chart.addEventListener('keydown',e=>{const s={ArrowRight:1,ArrowUp:1,ArrowLeft:-1,ArrowDown:-1,PageUp:10,PageDown:-10}[e.key];if(!s||!res?.s)return;e.preventDefault();setAsk(Math.max(1000,res.a.ask+s*1000));settle();chart.querySelector('.knob').focus()});

// The block in the picture: As tall as its highest recent sale, with the buyer's floor lit up.
function scene(){
  const f=Math.min(+n('floor')||1,60),seen=[...local().map(d=>d.storey+2),...quiet().map(d=>d.top)],N=Math.max(f,seen.length?Math.max(...seen):12,4);
  const top=N>30?14:N>16?40:N>9?86:128,H=330-top,h=H/N,U=N>30?5:N>16?6:8,W=N>30?190:N>16?226:290,L=(460-W-54)/2+16,G=54,u=W/U,me=Math.floor(U*.6);
  const box=(x,y,w,q,c)=>`<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${q.toFixed(1)}" fill="var(--${c})"/>`;
  let s=`<circle cx="52" cy="56" r="24" fill="var(--sun)"/>`+box(0,190,78,140,'far')+box(62,226,60,104,'far')+box(388,156,60,174,'far');
  s+=box(L+W*.32,top-15,W*.2,16,'side')+box(L,top,W,H,'wall');
  for(let i=1;i<=N;i++){const y=330-i*h;
    if(i===1){s+=box(L,y,W,h,'win');for(let c=0;c<=U;c++)s+=box(L+Math.min(c*u,W-5),y,5,h,'wall');continue}
    s+=box(L,y+h*.66,W,h*.34,'rail');
    for(let c=0;c<U;c++)s+=box(L+c*u+u*.16,y+h*.16,u*.68,h*.5,(c*7+i*5)%4<2?'lit':'win');
  }
  s+=box(L-G,top,G,H,'side')+`<text x="${L-G/2}" y="${top+32}" text-anchor="middle" font-size="${(at.block||'').length>3?17:23}" fill="#fff">${(at.block||'').replace(/\W/g,'')}</text>`;
  s+=[[L-G-14,24],[L+W+12,30],[L+W+44,20]].slice(0,330-f*h>250?1:3).map(([x,r])=>`<circle cx="${x}" cy="${330-r*.7}" r="${r}" fill="var(--tree)"/>`).join('');
  const x=L+me*u,y=330-f*h,q=Math.max(h,9),yy=y+h/2;
  s+=`<rect x="${x-2}" y="${yy-q/2-2}" width="${u+4}" height="${q+4}" fill="#ffc83d" stroke="var(--skyink)" stroke-width="3"/>`;
  s+=`<path d="M${x+u+3} ${yy}H${L+W+14}" stroke="var(--skyink)" stroke-width="3"/><text x="${L+W+20}" y="${yy+7}" font-size="19" fill="var(--skyink)">Floor ${f}</text>`;
  $('flat').innerHTML=s;
}

// What is around the block. Each place has one or more points (station exits, school and park edges) and the nearest one counts.
const KINDS=[['station','MRT & LRT'],['bus','Bus Stops'],['school','Primary & Secondary Schools'],['tertiary','Post-Secondary Institutions (JCs, Polytechnics, ITE, Universities)'],['food','Markets, Supermarkets & Food Centres'],['health','Clinics & Hospitals'],['mall','Malls'],['park','Parks'],['worship','Places of Worship']];
const GROUP={primary:'school',secondary:'school',both:'school',supermarket:'food',clinic:'health',polyclinic:'health',hospital:'health',community:'health',mental:'health',mosque:'worship',church:'worship',temple:'worship',gurdwara:'worship',synagogue:'worship'};
const SAY={primary:['Primary',/primary/i],secondary:['Secondary',/secondary/i],both:['Primary & Secondary',/primary/i],food:['Food Centre or Market',/market|food|hawker/i],community:['Community Hospital',/community/i],mosque:['Mosque',/masjid|mosque/i],church:['Church',/church/i],temple:['Temple',/temple/i],gurdwara:['Gurdwara',/gurdwara/i],synagogue:['Synagogue',/synagogue/i]};
let N=null,seen='';
function near(){
  const here=spot();$('near').hidden=!here;if(!here||!N)return;
  const max=+document.querySelector('#within :checked').value,key=here+'|'+max;if(key===seen)return;
  seen=key;
  $('from').textContent='Straight-line distances from '+(at.block?'Block '+place(at):'the middle of '+nice(at.street))+'. The walk is usually longer.';
  const l=N.map(p=>({...p,m:Math.min(...p.at.map(x=>metres(here,x)))})).sort((a,b)=>a.m-b.m);
  $('places').replaceChildren(...KINDS.map(([kind,title])=>group(kind,title,l.filter(p=>p.group===kind),max)));
  document.querySelectorAll('#places ul').forEach(trim);
}
const el=(tag,...c)=>{const e=document.createElement(tag);e.append(...c);return e};
function group(kind,title,l,max){
  const s=document.createElement('section'),near=l.filter(p=>p.m<max+5);
  s.append(el('h3',title+' ',el('span',near.length)));
  if(kind==='health')s.append(el('p',...['polyclinic','hospital'].flatMap(k=>{const p=l.find(p=>p.kind===k);return['The nearest '+k+' is ',el('b',p.name+', '+far(p.m)),'. ']})));
  if(!near.length){if(kind!=='health')s.append(el('p','None within '+far(max)+'. The nearest is '+l[0].name+', '+far(l[0].m)+'.'));return s}
  const u=el('ul',...near.map(p=>{
    // Some schools, hospitals and places of worship have names that don't say what they are
    const[say,word]=SAY[p.kind]||[],what=say&&!word.test(p.name)?[el('small',' '+say)]:[];
    return el('li',el('div',p.name,...what),el('span',far(p.m)))}));
  u.setAttribute('aria-label',title);s.append(u);
  return s;
}
// Lists show 5 and scroll for the rest. Next to the "worth it" section, the sales run down to where that section ends.
function trim(box){
  const l=[...box.querySelectorAll('li,tbody tr')];if(!l.length)return;
  let h=box.nextElementSibling;
  if(!h?.classList.contains('hint')){h=el('p','Scroll');h.className='hint';box.after(h)}
  box.classList.add('long');box.style.maxHeight='';h.hidden=false;
  const top=box.getBoundingClientRect().top-box.scrollTop,end=x=>x.getBoundingClientRect().bottom-top,side=$('worth').lastElementChild;
  let room=end(l[4]||l.at(-1));
  if(box.id==='sales'&&$('worth').offsetTop===$('list').offsetTop)room=end(side)-h.offsetHeight;
  const more=l.filter(x=>end(x)>room+1).length;
  h.hidden=!more;if(!more){box.classList.remove('long');box.removeAttribute('tabindex');return}
  h.textContent='Scroll the list to see '+more+' more';
  box.tabIndex=0;box.style.maxHeight=room+'px';
}
$('within').addEventListener('change',near);
$('reach').addEventListener('change',e=>{reach=e.target.value;$('sort').value='';show()});

// Type a block, street or postal code, pick a match.
let hits=[],on=0;
function look(){
  const t=words($('where').value);let msg='';
  const fit=(l,t)=>l.filter(p=>t.every(w=>p.w.some(x=>x.startsWith(w))||/^\d{4,6}$/.test(w)&&p.postal?.startsWith(w)));
  hits=[];
  if(t.length){
    const rank=p=>{const b=p.block.toLowerCase();return t.includes(b)?0:t.some(w=>b.startsWith(w))?1:2};
    hits=fit(P,t).sort((a,b)=>rank(a)-rank(b)).slice(0,6);
    const s=fit(S,t).slice(0,hits.length?1:5);
    if(!hits.length&&!s.length){s.push(...fit(S,t.slice(1)).slice(0,t.length>1?4:0));msg=s.length?'That block isn\u2019t in HDB\u2019s list of flats that were sold to owners. Try the whole street:':t.some(w=>/^\d{6}$/.test(w))?'No HDB block with resale flats has that postal code.':'No match. Check the block and street, or the postal code.'}
    hits.push(...s);
  }
  on=0;$('opts').replaceChildren(...(msg?[Object.assign(document.createElement('div'),{textContent:msg})]:[]),...hits.map((p,i)=>{
    const o=document.createElement('div'),b=document.createElement('b'),c=document.createElement('span');
    o.id='o'+i;o.setAttribute('role','option');b.textContent=p.block?place(p):'All Of '+nice(p.street);c.textContent=nice(p.town)+(t.some(w=>/^\d{4,6}$/.test(w)&&p.postal?.startsWith(w))?' '+p.postal:'');o.append(b,c);
    o.addEventListener('pointerdown',e=>{e.preventDefault();pick(p)});return o}));
  open(t.length>0);mark();
}
const open=v=>{$('opts').hidden=!v;$('where').setAttribute('aria-expanded',v);if(!v)$('where').removeAttribute('aria-activedescendant')};
const mark=()=>{hits.forEach((_,i)=>$('o'+i).setAttribute('aria-selected',i===on));if(hits.length)$('where').setAttribute('aria-activedescendant','o'+on)};
function pick(p){at={town:p.town,street:p.street,block:p.block};$('where').value=place(p);open(false);details();fresh()}
const fresh=()=>{reach='';$('sort').value='';X.forEach(x=>$(x).value='');show()};
$('where').addEventListener('input',look);
$('where').addEventListener('focus',e=>e.target.select());
$('where').addEventListener('blur',()=>{
  // A full postal code is one block, so take it even if the match wasn't tapped
  if(/^\D*\d{6}\D*$/.test($('where').value)&&hits.length===1&&hits[0].postal){pick(hits[0]);return}
  open(false);if(at.street)$('where').value=place(at);
});
$('where').addEventListener('keydown',e=>{
  if($('opts').hidden)return;
  const d={ArrowDown:1,ArrowUp:-1}[e.key];
  if(d&&hits.length){e.preventDefault();on=(on+d+hits.length)%hits.length;mark()}
  else if(e.key==='Enter'){e.preventDefault();if(hits[on])pick(hits[on])}
  else if(e.key==='Escape'){open(false);$('where').value=place(at)}
});
const comma=()=>{const v=val('ask').replace(/\D/g,'');$('ask').value=v?(+v).toLocaleString('en-SG'):''};
F.forEach(i=>$(i).addEventListener($(i).tagName==='SELECT'?'change':'input',()=>{
  if(i==='ask')comma();
  if(i==='type'){details(true);fresh()}else show();
}));
$('f').addEventListener('submit',e=>{e.preventDefault();show();$('out').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth'})});
$('sort').addEventListener('change',rows);
const X=['reno','view','fix'];
X.forEach(i=>$(i).addEventListener('input',()=>{const v=plus(i);$(i).value=v?v.toLocaleString('en-SG'):'';worth()}));
const ro=new ResizeObserver(()=>{if(!hold&&$('chart').clientWidth!==scale?.w)draw()});ro.observe($('out'));
const lists=new ResizeObserver(()=>document.querySelectorAll('#places ul,#sales').forEach(trim));['places','wp','yours'].forEach(i=>lists.observe($(i)));$('tip').textContent=HINT;
const set=o=>{at={town:o.town,street:o.street,block:o.block};$('where').value=place(at);details();if(o.type){$('type').value=o.type;details(true)}['ask','sqm','floor','lease',...X].forEach(i=>{if(o[i])$(i).value=o[i]});comma();show()};
// Examples: A real flat from the records each time, with a made-up asking price around what it usually sells for.
const EG=[['WOODLANDS DR 52','619','4 ROOM'],['ANG MO KIO AVE 4','631','3 ROOM'],['PUNGGOL WALK','308C','5 ROOM'],['DAWSON RD','88','4 ROOM'],['PASIR RIS ST 12','101','EXECUTIVE']];
let past=[];
const any=a=>a[Math.floor(Math.random()*a.length)];
function example(){
  const sold=e=>D.filter(d=>d.street===e[0]&&d.block===e[1]&&d.type===e[2]);
  const e=any(EG.filter(e=>!past.includes(e)&&sold(e).length));if(!e)return;
  past=[...past,e].slice(-2);
  const f=any(sold(e));reach='';$('sort').value='';X.forEach(x=>$(x).value='');
  const o={town:f.town,street:f.street,block:f.block,type:f.type,sqm:f.sqm,lease:f.lease,floor:f.storey+1};
  set({...o,ask:'1'});
  if(res.mid)set({...o,ask:String(Math.round(res.mid*(.92+Math.random()*.24)/1000)*1000)});
}
$('eg').addEventListener('click',example);
const load=f=>fetch(f).then(r=>{if(!r.ok)throw 0;return r.text()});
// The date the sales were last checked, with a warning if the updates have stopped
function dated(t){
  const d=JSON.parse(t).checked,day=+d.slice(8)+' '+mon(d.slice(0,7));$('checked').textContent=day;
  if(Date.now()-new Date(d+'T00:00:00+08:00')>8*864e5){$('stale').textContent='These sales were last updated on '+day+', so newer ones are missing.';$('stale').hidden=false}
}
Promise.all(['sales.csv','blocks.csv','data.json','postal.csv'].map(load)).then(([t,u,v,w])=>{
  dated(v);
  const code={};w.trim().split('\n').slice(1).forEach(l=>{const[b,s,p,y,x]=l.split(',');L[b+'|'+s]=[+y,+x];code[b+'|'+s]=p});
  D=t.trim().split('\n').slice(1).map(l=>{const c=l.split(',');return{month:c[0],town:c[1],type:c[2],block:c[3],street:c[4],storey:+c[5],sqm:+c[6],lease:+c[7],price:+c[8]}});
  const seen={},add=(l,d,block)=>{const k=d.town+d.street+block;if(!seen[k]){seen[k]=1;l.push({town:d.town,street:d.street,block,postal:code[block+'|'+d.street],w:words(block+' '+d.street+' '+nice(d.street)+' '+d.town)})}};
  D.forEach(d=>{add(P,d,d.block);add(S,d,'')});
  u.trim().split('\n').slice(1).forEach(l=>{const c=l.split(','),d={town:c[0],type:c[1],block:c[2],street:c[3],top:+c[4],last:c[5],sqm:+c[6]||'',lease:+c[7]||''};(E[d.block+'|'+d.street]||=[]).push(d);add(P,d,d.block)});
  const o1=(a,b)=>byNum(a.street+' '+a.block,b.street+' '+b.block);P.sort(o1);S.sort(o1);
  past=[EG[0]];set({ask:'588000',town:'WOODLANDS',street:'WOODLANDS DR 52',block:'619',type:'4 ROOM',floor:8});
  load('nearby.csv').then(t=>{
    N=t.trim().split('\n').slice(1).map(l=>{const[kind,p,...name]=l.split(',');return{kind,group:GROUP[kind]||kind,name:name.join(','),at:p.split(';').map(x=>x.split(' ').map(Number))}});near();
  }).catch(()=>{$('from').textContent='The places nearby didn\u2019t load. Reload the page to try again.'});
}).catch(()=>{$('verdict').textContent='The Sales Didn\u2019t Load';$('why').textContent='Reload the page to try again.'});
}
