// Offline composition only. Studio owns signing, durable once keys, exact raw
// evidence and ordinary I/O. No filesystem, network, launcher or retry here.
import {createHash} from 'node:crypto'
import {isDeepStrictEqual as same} from 'node:util'
import {transcript1198} from './transcript1198.mjs'
const requireMatch=x=>{if(!x)throw Error('hold')}
const pin=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[0-9a-f]+$/.test(s)&&!/^0+$/.test(s)
const id=s=>typeof s==='string'&&/^[1-9][0-9]{0,18}$/.test(s)&&BigInt(s)>1n&&BigInt(s)<2n**63n
const sha=s=>createHash('sha256').update(s).digest('hex')
const time=t=>Number.isSafeInteger(t)&&t>=0
export async function host1504(grant,io,{tradeFlow}){
 let stage='binding',transfer=null,duplicate=null,seq=0
 try{
  const g=structuredClone(grant)
  const {a,b,attempt,generation,build,openedAt,expiresAt}=g
  const ids=[a.actor,b.actor,a.bag,b.bag]
  requireMatch(g.ticket==='SWG-1198'&&g.scene==='tatooine'&&pin(attempt,32)&&pin(generation)&&pin(build)&&
   time(openedAt)&&time(expiresAt)&&openedAt<expiresAt&&new Set(ids).size===4&&ids.every(id)&&
   a.recipe==='give1198'&&b.recipe==='receive1198'&&typeof tradeFlow==='function')
  for(const x of [a,b])requireMatch(x.tester==='W8'&&x.fresh===true&&x.approved===true&&x.ordinary===true&&
    pin(x.session,32)&&pin(x.requestSha)&&pin(x.birthSha))
  for(const k of ['session','requestSha','birthSha'])requireMatch(a[k]!==b[k])
  let last=openedAt
  const clock=()=>{const n=io.now();requireMatch(time(n)&&last<=n&&n<expiresAt);last=n;return n}
  clock()
  requireMatch(await io.verifyFreshPair(structuredClone(g))===true)
  async function once(kind,args={}){
   stage=kind
   const key=attempt+'/'+(++seq)+'/'+kind
   const req={key,grant:g,kind,args}
   clock()
   const r=structuredClone(await io.consumeOnce(structuredClone(req)))
   clock()
   requireMatch(r.key===key&&io.verifyReceipt(structuredClone(req),structuredClone(r))===true)
   return r
  }
  const prefix=['T1198',attempt,generation,a.requestSha,b.requestSha].join('|')+'|'
  const setup=await once('setup-used')
  requireMatch(setup.give===a.requestSha&&setup.receive===b.requestSha&&setup.bothCurrent===true)
  const supply=prefix+'supply'
  const issued=await once('pair-arm',{roles:['a','b'],text:supply})
  requireMatch(issued.usedA===supply&&issued.usedB===supply)
  const {give,receive,base}=issued
  for(const [s,row,x] of [[issued.rawA,give,a],[issued.rawB,receive,b]]){
   requireMatch(typeof s==='string'&&/^[ -~]{1,4096}$/.test(s)&&same(JSON.parse(s),row)&&row.request_sha===x.requestSha)
  }
  requireMatch(give.units.every(id))
  const t={ticket:g.ticket,attempt,generation,build,openedAt,expiresAt,a,b,w4:{base,give,receive},
   baseline:issued.baseline,issued:issued.inventory,events:[]}
  const reduce=()=>{
   t.now=clock()
   const result=transcript1198(t,{tradeFlow,verify:v=>same(v,t)&&io.verifyPrefix(v)===true})
   requireMatch(result.state!=='hold')
   return result
  }
  for(let i=0;i<29;i++){
   const next=reduce()
   const send=next.state==='send'
   requireMatch(send||next.state==='wait')
   const role=next.role,who=role==='a'?a:b,other=role==='a'?b:a
   const args=send?{step:i+1,role,actor:who.actor,target:other.actor,action:next.kind,
    ...(next.kind==='offer'?{item:next.item}:{})}:{step:i+1}
   const r=await once(send?'dispatch':'observe',args)
   const e=r.event
   requireMatch(e.step===i+1&&e.attempt===attempt&&e.at<=last)
   if(send)requireMatch(e.kind==='sent'&&e.role===role&&e.action===next.kind&&e.item===args.item&&
    r.stockEnabled===true&&r.sender===who.actor&&r.target===other.actor&&r.money===false)
   else requireMatch(e.kind!=='sent')
   t.events.push(e)
  }
  // No additional send is possible. Require both completions and new
  // two-sided inventory proof before producing even a candidate cast arm.
  const peer=await once('peer')
  t.peer=peer.view
  requireMatch(reduce().state==='peer-complete')
  requireMatch(same(t.peer.rows,t.issued.a.map(x=>({...x,parent:b.bag}))))
  const frozen=structuredClone(t)
  const sealed=await once('seal',{transcript:frozen})
  requireMatch(sealed.bytes instanceof Uint8Array&&sealed.bytes.length>0&&
   io.verifyTranscript(frozen,sealed.bytes)===true)
  const proof=sha(sealed.bytes)
  const text=prefix+[sha(issued.rawA),sha(issued.rawB),proof].join('|')
  // The receiver's one server callback performs the duplicate check. No
  // second command. Read and checkpoint read.2 independently of cast.json.
  const got=await once('cast-arm',{role:'b',text,proof})
  requireMatch(got.used===text&&got.onlyReceiver===true&&got.row.proof===proof)
  t.transcriptSha=proof;t.w4.received=got.row;t.received=got.inventory
  requireMatch(reduce().transfer===true)
  transfer=true
  const checkpoint=await once('checkpoint-transfer',{proof,receipt:t.received,row:t.w4.received})
  requireMatch(checkpoint.saved===true)
  const later=await once('read-refusal',{role:'b',proof})
  t.w4.refused=later.row;t.challenge=later.challenge
  const end=reduce()
  requireMatch(end.transfer===true&&end.duplicate===true)
  duplicate=true
  const done=await once('seal-outcome',{proof,transcript:t})
  requireMatch(done.saved===true)
  return {stage:'observed',transfer,duplicate}
 }catch{
  return {stage,transfer,duplicate,hold:true}
 }
}
