// Private Studio coordinator. No launcher, signer, wire encoder or public action API.
// The authenticated adapter atomically consumes each key before any effect and
// preserves the original receipt, including late or malformed ones, before return.
import {reduce1469} from './crystals1632.mjs'
const must=x=>{if(!x)throw Error('hold')}
const digest=s=>typeof s==='string'&&/^[0-9a-f]{64}$/.test(s)&&!/^0+$/.test(s)
const id=s=>typeof s==='string'&&/^[1-9][0-9]{0,18}$/.test(s)&&BigInt(s)>1n&&BigInt(s)<2n**63n
const time=n=>Number.isSafeInteger(n)&&n>=0
const snaps=['issued','tuned','locked','released','persisted','received']
export async function host1500(grant,io,dep){
 let reason=null,step='scope',done=0,prior=-1,epoch,plan,scope,serial=0
 const events=[], epochs=new Set(),baselines=new Set()
 try{
  scope=structuredClone(grant)
  const {sha,generation,owner,peer,ownerBag,peerBag,issuedAt,expiresAt}=scope
  const ids=[owner,peer,ownerBag,peerBag]
  must(scope.caseId==='SWG-1199'&&digest(sha)&&digest(generation)&&ids.every(id)&&new Set(ids).size===4&&
   time(issuedAt)&&time(expiresAt)&&issuedAt<expiresAt&&scope.ordinaryPair===true&&scope.forceSensitive===true&&
   scope.ownerApproved===true&&scope.peerApproved===true&&scope.profession==='force_sensitive_1a'&&
   digest(scope.ownerBirth)&&digest(scope.peerBirth)&&scope.ownerBirth!==scope.peerBirth)
  must(scope.scene==='tatooine'&&scope.master==='ecb2e049d139f19fc3f1ec714c1ab689e1ab885698897ec6b431b29aa2885bce'&&
   scope.table==='e7a9e2181713ddb6944c879680b7c48e80067685f27ab2933eef0b69baf1b8f5'&&
   typeof scope.ownerName==='string'&&scope.ownerName.trim()&&typeof scope.untuned==='string'&&
   scope.untuned.startsWith('\\#pcontrast2 ')&&scope.untuned!==scope.ownerName&&
   ['attributes','radial','tradeFlow'].every(k=>typeof dep[k]==='function'))
  must(await io.verifyFreshPair(structuredClone(scope))===true)
  epoch=scope.ownerSession
  must([epoch,scope.peerSession,scope.ownerBaseline].every(digest)&&epoch!==scope.peerSession)
  epochs.add(epoch);epochs.add(scope.peerSession);baselines.add(scope.ownerBaseline)
  const now=()=>{const t=io.now();must(time(t)&&t>=issuedAt&&t>=prior&&t<expiresAt);return t}
  async function once(kind,args={}){
   const key=sha+'/'+(++serial)+'/'+kind
   const req=structuredClone({scope,key,kind,epoch,maul:plan?.maul,windu:plan?.windu,args})
   const begin=now()
   const floor=kind.endsWith('-observe')||kind==='question'?Math.max(issuedAt,prior):begin
   const r=structuredClone(await io.consumeOnce(req))
   must(r.key===key&&r.sha===sha&&r.generation===generation&&r.owner===owner&&r.peer===peer&&
    r.peerSession===scope.peerSession&&r.session===epoch&&r.ordinary===true&&r.authenticated===true&&
    time(r.at)&&floor<=r.at&&r.at<=now())
   prior=r.at
   return r
  }
  step='supply1469'
  const supply=await once(step)
  const {maul,windu,level}=supply
  must(supply.phase==='issued'&&supply.from===ownerBag&&supply.to===peerBag&&id(maul)&&id(windu)&&
   new Set([...ids,maul,windu]).size===6)
  plan={...scope,maul,windu,level}
  let state=reduce1469(plan,events,dep)
  async function trade(kind){
   must(kind==='gift')
   const item=maul
   const openedAt=events.at(-1).at
   const t={case:'gift',attempt:sha,openedAt,expiresAt,a:{actor:owner,item,approved:true},b:{actor:peer,item:null,approved:true}}
   const ledger=[]
   let offered=false
   for(let i=0;i<48;i++){
    const q=dep.tradeFlow(t,ledger,now())
    if(q.state==='complete'){
     must(offered)
     const r=await once(kind+'-settled',{item})
     must(r.bothClosed===true&&r.noPending===true&&r.money===false&&r.onlyItem===true&&r.sentItem===item)
     return {ledger,kind,step:events.length+1,at:r.at,epoch,sha,generation,sentItem:item,money:false,onlyItem:true}
    }
    const send=q.state==='send'
    must(send||q.state==='wait')
    const r=await once(kind+(send?'-dispatch':'-observe'),{item,role:q.role,action:q.kind,index:i+1})
    const e=r.wire
    must(e.at===r.at&&e.at>openedAt&&e.at<=now()&&(send?e.kind==='sent'&&e.role===q.role&&e.action===q.kind:e.kind!=='sent'))
    if(send){
     must(r.sender===(q.role==='a'?owner:peer)&&r.target===(q.role==='a'?peer:owner)&&r.money===false)
     if(q.kind==='offer'){must(!offered&&q.role==='a'&&r.item===item&&r.stockEnabled===true);offered=true}
    }
    must(!['offerFailed','abort','money'].includes(e.kind))
    ledger.push(e)
   }
   throw Error('ledger')
  }
  while(state.state==='pending'){
   step=state.next
   let e
   if(step==='gift')e=await trade(step)
   else if(step==='reload1'||step==='reload2'){
    const out=await once(step+'-logout',{actor:owner})
    must(out.actor===owner&&out.logout===true&&out.disconnected===true&&out.tradeOpen===false)
    const into=await once(step+'-baseline',{actor:owner,logoutKey:out.key})
    must(into.actor===owner&&into.logoutKey===out.key&&into.at>out.at&&into.ownerBag===ownerBag&&
     into.peerBag===peerBag&&into.complete===true&&digest(into.newSession)&&!epochs.has(into.newSession)&&
     digest(into.baseline)&&!baselines.has(into.baseline))
    epochs.add(into.newSession);baselines.add(into.baseline)
    e={kind:step,sha,generation,epoch:into.newSession,prior:epoch,actor:owner,logout:true,newBaseline:true,at:into.at,step:events.length+1}
    epoch=into.newSession
   }else{
    const args=snaps.includes(step)?{observe1469:true}:
     step==='nonowner'?{actor:peer,item:maul,visibleOnly:true}:
     step==='question'?{actor:owner,item:maul}:
     step==='ok'?{actor:owner,pid:events.at(-1).pid,button:'OK'}:
     {actor:owner,item:maul,type:step==='tune'?283:157,menu:events[step==='tune'?0:6].maul}
    const r=await once(step,args)
    e=r.event
    must(e.kind===step&&e.at===r.at&&e.epoch===epoch)
    if(snaps.includes(step))must(r.tradeOpen===false&&r.serverBound===true)
   }
   events.push(e)
   state=reduce1469(plan,events,dep)
   if(state.state==='hold')reason=state.reason
   must(state.state!=='hold'&&state.done.length===events.length)
   done=events.length
  }
  must(done===14&&['observed','partial'].includes(state.state))
  step='seal'
  const seal=await once(step,{events,outcome:state.state})
  must(digest(seal.evidence))
  step='retire1469'
  const cleanup=await once(step,{evidence:seal.evidence})
  must(cleanup.phase==='verify-absence'&&cleanup.maul===maul&&cleanup.windu===windu)
  step='absence'
  const gone=await once(step)
  must(gone.maul===maul&&gone.windu===windu&&gone.maulAbsent===true&&gone.winduAbsent===true)
  step='exit'
  const end=await once(step)
  must(end.ownerLogout===true&&end.peerLogout===true&&end.bothEnded===true)
  step='retirePair'
  const final=await once(step,{evidence:seal.evidence})
  must(final.ownerRetired===true&&final.peerRetired===true)
  return {state:state.state,done,retired:true}
 }catch{
  // No inferred logout, destruction, replacement, release or automatic recovery.
  return {state:'hold',step,done,reason,retired:false,quarantine:true}
 }
}
