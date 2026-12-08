// Synthetic acceptance clients; credentials never leave the disposable test directory.
const fs=require('node:fs');
const cfg=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const delay=ms=>new Promise(r=>setTimeout(r,ms));
const sockets=[];
const states=[{ready:false,updated:false},{ready:false,updated:false}];
const save=()=>fs.writeFileSync(cfg.result,JSON.stringify(states));
async function main(){
  for(let i=0;i<2;i++){
    const response=await fetch(cfg.origin+'/api/auth/websocket-ticket',{method:'POST',headers:{authorization:'Bearer '+cfg.token}});
    if(!response.ok) throw Error('Ticket status '+response.status);
    const data=await response.json();
    const ticket=data.ticket??data.wsTicket;
    if(!ticket) throw Error('Ticket fields: '+Object.keys(data));
    const ws=new WebSocket(cfg.origin.replace('http','ws')+'/ws?orchestrationProtocol=2&wsTicket='+encodeURIComponent(ticket));
    sockets.push(ws);
    ws.addEventListener('message',event=>{
      const raw=String(event.data);
      const messages=JSON.parse(raw);
      for(const m of Array.isArray(messages)?messages:[messages]) {
        if(m._tag==='Ping'){ws.send(JSON.stringify({_tag:'Pong'}));continue;}
        if(m._tag==='Chunk'){
          ws.send(JSON.stringify({_tag:'Ack',requestId:m.requestId}));
          states[i].ready=true;
        }
        if(raw.includes(cfg.expectedText ?? 'Live followup answer'))states[i].updated=true;
        if(m._tag==='Exit')fs.writeFileSync(cfg.result+'.error',JSON.stringify(m));
      }
      save();
    });
    await new Promise((resolve,reject)=>{ws.addEventListener('open',resolve,{once:true});ws.addEventListener('error',()=>reject(Error('WS failed')),{once:true})});
    ws.send(JSON.stringify({_tag:'Request',id:'1',tag:'orchestration.subscribeThread',payload:{threadId:cfg.threadId ?? 'import:codex:live-acceptance'},headers:[]}));
  }
  for(let i=0;i<240;i++){
    if(states.every(s=>s.updated))return;
    await delay(250);
  }
  throw Error('Two-client stream timed out '+JSON.stringify(states));
}
main().catch(e=>{fs.writeFileSync(cfg.result+'.error',String(e));process.exitCode=1}).finally(()=>sockets.forEach(s=>s.close()));
