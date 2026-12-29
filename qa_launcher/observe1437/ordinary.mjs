// The signed supervisor owns the live client, its sequence and durable spends.
// No connection, clock, account, target search or general command interface here.
import {isDeepStrictEqual as same} from 'node:util'
const need=x=>{if(!x)throw Error('Hold original operation')}
const id=x=>typeof x==='string'&&/^[1-9][0-9]{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const rows=['tug_up','tug_right','tug_left','small_reel','stop'].map(x=>'@fishing:fa_'+x)
const statuses=['Just Cast Line...','Waiting.....','Nibble...','BITE!','CAUGHT SOMETHING!','Line Snagged?']
const choices=new Map([[2,0],[3,1],[5,3]])
const normal=0x40000000

export function ordinary(grant,proof,peer){
  const g=structuredClone(grant),p=structuredClone(proof)
  const fish=g.recipe==='fishing617'
  need(g.fresh===true&&g.ordinary===true&&id(g.actor))
  need(fish?g.tester==='W7'&&g.scene==='corellia':
    g.recipe==='beast718'&&g.tester==='W8'&&g.scene==='tatooine')
  const ids=fish?[g.actor,p.pole,p.bait]:p
  need(Array.isArray(ids)&&ids.length===(fish?3:5)&&ids[0]===g.actor&&ids.every(id)&&new Set(ids).size===ids.length)
  let attempted=false,sent=false,closed=false,previous=-1
  const pages=new Set()
  function current(){
    need(!closed&&peer.current(structuredClone(g),structuredClone(p))===true)
    const s=structuredClone(peer.observe())
    need(s.actor===g.actor&&s.scene===g.scene&&s.exterior===true&&s.stationary===true&&s.alive===true&&s.ready===true)
    if(fish){
      need(s.combat===false&&s.swimming===false&&s.right===p.pole&&s.poleParent===g.actor&&
        s.onlyChild===p.bait&&s.baitParent===p.pole&&s.synthetic===true&&s.fishingPole===true)
      need(Array.isArray(s.position)&&s.position.length===3&&s.position.every(Number.isFinite)&&
        Math.hypot(...s.position.map((x,i)=>x-p.position[i]))<=.18&&Math.abs(s.yaw-p.yaw)<.01)
      if(!sent)need(s.idleFishing===true&&s.count===p.count&&s.page===null)
    }else{
      need(s.page===null&&s.combat===false&&s.right===p[4]&&s.left===null&&s.weaponParent===g.actor&&
        s.certifiedPistol===true&&s.called===p[2]&&s.device===p[1]&&s.target===p[3]&&s.visible===true&&
        s.attackable===true&&s.isPlayer===false&&s.inRange===true&&s.rangedShot===true)
    }
    return s
  }
  function start(){
    need(!attempted)
    attempted=true
    current()
    const action=fish?'fish':'rangedShot', target=fish?0:p[3]
    let seq
    const n=peer.send(index=>{
      need(seq===undefined&&Number.isInteger(index)&&index>0&&index<normal)
      seq=index|normal
      current()
      need(peer.spend({action,target,sequence:seq})===true)
      current()
      // Pinned world-messages.js command(), normal visible queue.
      const b=peer.command(g.actor,seq,action,fish?'':'c',target)
      need(Buffer.isBuffer(b)&&b.length===(fish?46:48)&&b.readUInt16LE()===5&&
        b.readUInt32LE(2)===0x80ce5e46&&b.readUInt32LE(6)===0x23&&b.readUInt32LE(10)===278&&
        b.readBigInt64LE(14)===BigInt(g.actor)&&b.readUInt32LE(26)===seq&&
        b.readUInt32LE(30)===peer.opcode(action.toLowerCase())&&b.readBigInt64LE(34)===BigInt(target)&&
        b.readUInt32LE(42)===(fish?0:1)&&(fish||b.readUInt16LE(46)===99))
      return b
    })
    need(seq!==undefined&&n===seq-normal)
    sent=true
    return {actor:g.actor,sent:true,sequence:seq,...(fish?{cast:'1',pole:p.pole,bait:p.bait}:{target,weapon:p[4]})}
  }
  function next(bound){
    need(sent&&fish&&bound.subject===g.actor&&bound.sha===g.request&&bound.cast==='1'&&
      bound.pole===p.pole&&bound.bait===p.bait)
    const s=current()
    need(s.firstCast===true)
    if(s.page===null){
      const m=s.retrieve
      need(previous===4&&m?.current===true&&m.enabled===true&&id(m.marker)&&m.marker===s.marker&&
        m.owner===g.actor&&m.type==='SERVER_MENU1'&&m.label==='@fishing:bobber_menu_retrieve_fish')
      need(peer.spend({action:'retrieve',marker:m.marker})===true)
      const latest=current()
      need(latest.firstCast===true&&latest.page===null&&latest.marker===m.marker&&same(latest.retrieve,m))
      closed=true
      need(peer.select(m)===true)
      return 'await-delivery'
    }
    const page=s.page
    need(page.current===true&&page.type==='Script.listBox'&&page.title==='@fishing:sui_title'&&
      Number.isSafeInteger(page.id)&&page.id>0&&same(page.rows,rows)&&typeof page.prompt==='string')
    const fields=page.prompt.split('\n')
    need(fields.length===7&&fields[6]===''&&['STATUS      : ','BAIT STATUS : ','LINE RANGE  : ',
      'FISH DENSITY: ','VEGETATION  : ','NEXT ACTION : '].every((v,i)=>fields[i].startsWith(v)))
    const state=statuses.indexOf(fields[0].slice(14))
    need(state>=0)
    if(previous===state)return 'wait'
    need(!pages.has(page.id))
    pages.add(page.id)
    previous=state
    if(!choices.has(state))return 'wait'
    const row=choices.get(state)
    need(peer.spend({action:'fish-row',page:page.id,row})===true)
    const latest=current()
    need(latest.firstCast===true&&same(latest.page,page)&&peer.choose(page,row)===true)
    return 'await-transition'
  }
  function once(fn){return (...args)=>{try{return fn(...args)}catch(e){closed=true;throw e}}}
  return Object.freeze({start:once(start),next:once(next)})
}
