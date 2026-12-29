import {survey,source} from './survey1438.mjs'
import {observer} from './observer1438.mjs'
import {loginPages} from './login423.mjs'
import {tradeEvent} from './swg_test_studio/trade_wire.mjs'
const delay=ms=>new Promise(r=>setTimeout(r,ms))
const need=x=>{if(!x)throw Error('Unverified Endor peer')}
const scenes=['terrain/tatooine.trn','terrain/endor.trn','terrain/tatooine.trn']
export function bindEndor(task,profile,edition){
  const actor=profile.characterId,owner=observer(actor,edition)
  const pages=loginPages({serverClose:true,expertiseReset:true})
  const sui=['SuiCreatePageMessage','SuiUpdatePageMessage'].map(k=>edition.reader.opcode(k))
  let bus,bad=false,retired=false,landing,closed=false,waiting,deliver,packet,next=0,done=false,last
  const current=()=>!bad&&!closed&&!done&&Date.now()<task.expires*1000&&!owner.hazard()
  function receive(raw,e){
    if(closed||bad)return
    try{
      if(e?.type==='object'&&e.id===actor&&e.present===false){
        need(!retired&&[1,2].includes(owner.current().epoch)&&(!next||next===50))
        retired=true
        return
      }
      if(e?.type==='scene'){
        need(!landing&&e.scene===scenes[owner.current().epoch]&&
          (owner.current().epoch===2?next===50:next===0))
        if(owner.current().epoch)landing=e
        bus=undefined
        retired=false
      }
      need(!tradeEvent(raw)&&!e?.type?.startsWith('npc'))
      if(sui.includes(raw.readUInt32LE(2)))need(e?.type==='page'&&raw.readUInt16LE(0)===2)
      if(e?.type==='page'||e?.type==='pageClose'){
        pages.receive(e,true)
        const d=pages.diagnostic()
        need(!pages.blocked()&&(!pages.pending()||d?.inert===false&&d.reason===null&&
          d.template==='list'&&d.callback==='veteran'&&['create','update'].includes(d.event)))
      }
      if(last&&e?.id===actor&&['transform','motion'].includes(e.type))
        need(Array.isArray(e.position)&&e.position.length===3&&Math.hypot(...last.map((v,i)=>e.position[i]-v))<=.12)
      owner.receive(raw)
    }catch{bad=true}
  }
  const io={
    current,quiet:()=>current()&&JSON.parse(packet.raw).quiet===true,
    verified:(v,i,p)=>packet===p&&p.n===i&&p.start===v.start&&p.end===v.end,
    receive:i=>packet?.n===i?packet:new Promise(r=>{waiting=r}),
    corrected:()=>!current()||retired,delay,clock:()=>bus.clock(),
    move:(...args)=>{need(current()&&!retired);last=args[1];bus.move(...args)},
    arm:(n,arm)=>{need(current()&&next===n);if(n===50)last=null;deliver({n,arm});return true}
  }
  async function advance(data){
    need(current()&&data.n===next&&next<=50&&data.op==='frame'&&
       Object.keys(data).sort().join(',')==='end,n,op,raw,start,used')
    const epoch=next===50?3:2,until=performance.now()+15000
    while(!bus||owner.current().epoch!==epoch||!owner.current().ready){
      need(current()&&performance.now()<until)
      await delay(80)
    }
    need(!retired&&!landing)
    const row=JSON.parse(data.raw)
    packet=data
    next++
    return new Promise((resolve,reject)=>{
      deliver=resolve
      if(data.n===0){
        const runner=survey({...task,recipe:task.mode,source,fresh:true,actors:1,scenes:['tatooine','endor'],
          authorization:task.scope,request_sha:row.request_sha,nonce:row.nonce,home:row.home_xyz,
          actor,start:data.start,end:data.end},owner,io)
        runner.run().then(report=>{done=true;deliver({report})},reject)
      }else{const resume=waiting;waiting=null;resume(packet)}
    })
  }
  return Object.freeze({market:true,endor:true,fresh766:true,raw:receive,receive,advance,
    state:e=>owner.state({...e,type:'state'}),scene:()=>owner.current().scene,
    arrival(e){
      if(!landing||e.scene!==landing.scene||JSON.stringify(e.position)!==JSON.stringify(landing.position))return false
      landing=null;return true
    },
    bind(link){need(!bus&&current());bus=link},
    boarding:()=>retired,clockPending:()=>!bus||retired,
    stop(){closed=true;owner.stop()}
  })
}
