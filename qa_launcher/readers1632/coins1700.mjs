// Passive recipient-only observations. Never parse English chat as a reward.
import {isDeepStrictEqual as same} from 'node:util'
const nat=n=>Number.isSafeInteger(n)&&n>=0
const pos=n=>nat(n)&&n>0
const coin='item_event_halloween_coin'
const table='event/halloween'
const amounts=new Map([['five_coins',5],['six_coins',6],['ten_coins',10],['twelve_coins',12]])
// Same single OT_prosePackage framing as Studio comm_client289.
// sendSystemMessage(obj_id,string_id) supplies only stringId.
export function feedback1700(p){
  if(!Buffer.isBuffer(p)||p.length<6)throw Error('frame')
  if(p.readUInt32LE(2)!==0x6d2a6413)return null
  if(p.length<15||p.readUInt16LE()!==4)throw Error('system-header')
  const body=p.readUInt32LE(7)*2,at=11+body
  if(at+4>p.length||at+4+p.readUInt32LE(at)*2!==p.length)throw Error('system-length')
  if(p[6]!==0||body||p.length===15)return null
  if(p.length<22||p.readUInt16LE(15)>1)throw Error('package')
  if(p[17]!==1)return null
  let n=22
  function text(){
    const size=p.readUInt16LE(n);n+=2
    if(n+size>p.length)throw Error('string-length')
    const x=p.toString('latin1',n,n+size);n+=size
    return x
  }
  const file=text(),index=p.readUInt32LE(n);n+=4
  const key=text()
  if(file!==table||!amounts.has(key))return null
  const padding=p.readUInt16LE(15)
  if(p.readInt32LE(18)!==-1||index!==0||p.length!==n+3*20+9+padding||
     !p.subarray(n).every(x=>x===0))throw Error('unexpected-coin-prose')
  return {file,key,amount:amounts.get(key)}
}

const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
export function coins1700(record,authenticate){
  const out={issue:null,measure:null,before:null,after:null,inventoryDelta:null,feedback:[],expected:null,joined:false}
  let stage='authentication'
  function check(field,expected,actual){
    if(!same(expected,actual)){
      out.issue={stage,field,expected,actual:actual??null}
      throw Error('hold')
    }
  }
  try{
    const {job:j,server,before,after,window}=authenticate(record)
    stage='binding'
    const m=out.measure=server.measure
    check('job',j,server.job)
    check('original',true,[j.attempt,j.build,j.generation,j.session].every(x=>typeof x==='string'&&!!x)&&
      [j.actor,j.bag,j.device,j.target].every(id)&&[j.actorLife,j.bagLife,j.ordinal].every(pos))
    const first=server.rows[0],last=server.rows.at(-1)
    for(const r of [first,last])for(const k of ['actor','bag','device','target'])check(k,j[k],r[k])
    for(const e of [before,after,window]){
      check('owner',j,e.job)
      check('coverage',true,e.complete===true&&e.current===true&&e.ordinary===true&&e.exclusive===true)
    }
    check('time',true,pos(before.order)&&before.order<j.ordinal&&j.ordinal<after.order&&
      pos(after.order)&&pos(before.revision)&&pos(after.revision)&&after.revision>=before.revision)
    stage='inventory'
    function read(c){
      const result={},seen=new Set()
      for(const x of c.coins){
        check('coin',true,id(x.id)&&!seen.has(x.id)&&pos(x.life)&&nat(x.count)&&
          x.nameRef?.table==='static_item_n'&&x.nameRef.key===coin)
        seen.add(x.id)
        result[x.id]=x.count
      }
      return result
    }
    const a=out.before=read(before),b=out.after=read(after)
    const sum=x=>Object.values(x).reduce((n,v)=>n+v,0)
    out.inventoryDelta=sum(b)-sum(a)
    for(const x of before.coins){
      const y=after.coins.find(row=>row.id===x.id)
      if(y)check('stack lifetime',x.life,y.life)
    }
    stage='feedback'
    let order=before.order
    for(const f of window.frames){
      check('ordered frame',true,pos(f.order)&&f.order>order&&f.order<after.order)
      order=f.order
      let message
      try{message=feedback1700(f.packet)}
      catch(e){check('packet','valid recipient frame',e.message)}
      if(message){
        out.feedback.push({...message,order})
        check('after trigger',true,order>j.ordinal)
      }
    }
    stage='join'
    check('before coins',first.coins,a)
    check('after coins',last.coins,b)
    check('client delta',m.inventoryDelta,out.inventoryDelta)
    check('attribution',out.inventoryDelta,m.payout)
    check('tier',true,[0,1,2].includes(m.tier))
    if(m.tier===0){
      out.expected={coins:0,daily:0,feedback:null}
    }else{
      check('active',true,m.endgame)
      check('configured replay',false,m.moonConfigured)
      check('running replay',false,m.moonRunning)
      check('actual buff',true,typeof m.hand==='boolean')
      check('effective bonus',m.hand,m.bonus)
      const coins=m.tier*(m.hand?6:5)
      const key=[...amounts].find(([,v])=>v===coins)[0]
      out.expected={coins,daily:5,feedback:'@'+table+':'+key}
    }
    check('award',out.expected.coins,out.inventoryDelta)
    check('daily counter',out.expected.daily,m.dailyDelta)
    check('server message',out.expected.feedback,m.feedback)
    check('received messages',m.tier===0?[]:[m.feedback],out.feedback.map(x=>'@'+x.file+':'+x.key))
    out.joined=true
  }catch{out.issue??={stage,field:'input',expected:'complete authenticated '+stage,actual:null}}
  return out
}

// Called synchronously on the existing owner's resolved inventory index.
export function coinCut1700(index,view,{bag1659,custody}){
  const {binding:job,order,current,ordinary,exclusive}=view
  const base={job,order,current,ordinary,exclusive,revision:view.revision}
  try{
    const cut=bag1659(index,view,custody)
    if(!cut.complete)return {...base,complete:false,issue:cut.issue}
    const coins=[]
    for(const row of cut.rows){
      const o=index.get(row.id)
      if(o.life!==row.life||o.parent!==row.parent||o.count!==row.count&&!(o.count==null&&row.count==null))
        throw Error('index-changed')
      if(o.nameRef?.table==='static_item_n'&&o.nameRef.key===coin)
        coins.push({...row,nameRef:{table:o.nameRef.table,key:o.nameRef.key}})
    }
    return {...base,complete:true,coins}
  }catch{return {...base,complete:false,issue:'owner-cut'}}
}
