'use strict';
const el=id=>document.getElementById(id);
const clock=n=>String(8+Math.floor(n/2)).padStart(2,'0')+(n%2?':30':':00');
const options=values=>values.map((v,i)=>'<option value="'+i+'">'+v+'</option>').join('');
const paints=['#a6e8c9','#f8cfab','#c7dfef','#e3d0f2','#f7e68f'];
let day,busy=false;
const jobs=()=>day.jobs.filter(j=>j.status==='Booked');
function suggest(){
  if(!day) return;
  const gear=+el('gear').value,start=+el('start').value,len=1+Number(el('duration').value);
  const fits=s=>s+len<=16&&!jobs().some(j=>j.gear===gear&&j.start<s+len&&j.end>s);
  const alt=Array.from({length:16},(_,i)=>i).find(i=>i>start&&fits(i));
  const valid=start+len<=16;
  el('book').disabled=!valid;
  el('book').textContent=fits(start)?'Reserve equipment →':'Join waitlist →';
  el('hint').innerHTML=!valid?'Choose an earlier start or shorter duration.':fits(start)?
    'Available until '+clock(start+len)+' for this request.':'Overlaps a booking. '+
    (alt===undefined?'No later opening.':'<button id="later">Move to '+clock(alt)+'</button>');
  if(el('later')) el('later').onclick=()=>{el('start').value=alt;suggest();};
}
function ticket(j){
  return '<div class="ticket bar"><b>'+j.team+'</b> '+day.gear[j.gear]+'　'+clock(j.start)+' – '+clock(j.end)+
    '<button data-cancel="'+j.id+'">Cancel '+j.team+'</button></div>';
}
function draw(){
  if(!el('gear').options.length) el('gear').innerHTML=options(day.gear);
  const slots=Array.from({length:16},(_,i)=>i);
  const header=slots.filter(i=>i%2===0).map(i=>'<span style="grid-column:span 2">'+clock(i)+'</span>').join('');
  el('board').innerHTML='<div class="lane"><b>LAB TIME</b>'+header+'</div>'+day.gear.map((name,k)=>{
    const row=jobs().filter(j=>j.gear===k);
    const items=slots.map(i=>{
      const j=row.find(t=>t.start<=i&&t.end>i);
      if(j&&j.start!==i) return '';
      const pos='grid-column:'+(i+2)+' / span '+(j?j.end-j.start:1);
      if(!j) return '<button class="free" aria-label="Book '+name+' at '+clock(i)+'" style="'+pos+'" data-slot="'+i+'" data-gear="'+k+'"></button>';
      return '<button style="'+pos+';--paint:'+paints[(k+i)%5]+'" data-id="'+j.id+'" title="'+j.team+'">'+
        j.team+'<small>'+clock(i)+'–'+clock(j.end)+'</small></button>';
    }).join('');
    return '<div class="lane"><b>'+name+'</b>'+items+'</div>';
  }).join('');
  const hours=jobs().reduce((sum,j)=>sum+j.end-j.start,0)/2;
  el('usage').textContent=hours+' / 40 h booked';
  el('manage').innerHTML='';
  el('queue').innerHTML=day.jobs.filter(j=>j.status==='Waiting').map(ticket).join('')||'<p>No teams waiting.</p>';
  el('log').innerHTML=day.history.map(j=>'<p>'+j.stamp+' · #'+j.job+' · '+j.team+' · '+day.gear[j.gear]+' · '+j.action+'</p>').join('')||'No activity yet.';
  el('demo').hidden=!!day.history.length;
  el('demo').style.display=day.history.length?'none':'block';
  suggest();
}
async function request(op='view',params={}){
  if(busy) return;
  busy=true;
  el('date').disabled=true;
  try{
    const res=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({day:el('date').value,op,...params})});
    const result=await res.json();
    if(!res.ok) throw Error(result.error);
    day=result;
    draw();
    el('notice').textContent=day.message;
  }catch(err){
    el('notice').textContent=err.message+' Refresh to check availability.';
    if(day) el('date').value=day.day;
  }finally{busy=false;el('date').disabled=false;}
}
el('start').innerHTML=options(Array.from({length:16},(_,i)=>clock(i)));
el('duration').innerHTML=options(Array.from({length:16},(_,i)=>(i+1)/2));
el('duration').value=1;
el('start').value=2;
el('board').onclick=e=>{
  const b=e.target.closest('button');
  if(!b) return;
  if(b.dataset.id) el('manage').innerHTML=ticket(day.jobs.find(j=>j.id===+b.dataset.id));
  else {
    el('gear').value=b.dataset.gear;
    el('start').value=b.dataset.slot;
    suggest();
    el('team').focus();
  }
};
el('queue').onclick=el('manage').onclick=e=>{
  const id=+e.target.dataset.cancel;
  if(id&&confirm('Cancel this request and promote any waiting teams that fit?')) request('cancel',{id});
};
for(const id of ['start','gear','duration']) el(id).onchange=suggest;
el('book').onclick=()=>request('book',{gear:+el('gear').value,team:el('team').value.trim(),
  start:+el('start').value,end:+el('start').value+1+Number(el('duration').value)});
el('date').onchange=el('refresh').onclick=()=>request();
el('demo').onclick=()=>request('demo');
el('save').onclick=()=>{
  if(!day) return;
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([JSON.stringify(day,null,2)],{type:'application/json'}));
  a.download='schedule-'+day.day+'.json';
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
const now=new Date();
el('date').value=new Date(now-now.getTimezoneOffset()*60000).toISOString().slice(0,10);
request();
