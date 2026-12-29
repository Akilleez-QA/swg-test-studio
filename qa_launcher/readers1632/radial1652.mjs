// SWG-785 only. One existing World, owner index and ordinary menu sequence space.
import {isDeepStrictEqual as same} from 'node:util'
const valid=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const positive=x=>Number.isSafeInteger(x)&&x>0
const keys=['item_eow_imperial_data_disk_3','item_eow_rebel_data_disk_1']
const label='@eow:combine_disks'
const live=o=>o?.present===true&&o.ready===true&&positive(o.life)
const identities=['actor','session','attempt','generation','build','bag','request_sha']
export function radial1652(job,{wire,opcode,radial,index,io,receipt}){
  const g=structuredClone(job),history=[],used=new Set()
  let pending,first,last=g.opened_ms,busy=false,original,stage
  const need=(ok,field,expected=true,actual=null)=>{
    if(!ok){
      first??={field,expected,actual,step:history.length,at:last}
      throw Error('disk785-'+field)
    }
  }
  need(g.fresh===true&&g.ordinary===true&&g.nonTrader===true&&identities.every(k=>typeof g[k]==='string'&&g[k])&&
    valid(g.actor)&&valid(g.bag)&&g.actor!==g.bag&&positive(last)&&positive(g.expires_ms)&&last<g.expires_ms,'binding')
  const tick=()=>{
    stage='clock-provider'
    const t=io.now()
    need(Number.isSafeInteger(t)&&t>=last&&t<g.expires_ms,'clock')
    return last=t
  }
  function guarded(fn){
    if(first)return false
    if(busy){first={field:"reentry",at:last};return false}
    try{
      need(!first,'stopped')
      busy=true
      const result=fn()
      return !first&&result
    }catch{
      first??={field:stage??'provider-exception',step:history.length,at:last}
      return false
    }finally{busy=false}
  }
  function current(){
    stage='owner-provider'
    const c=io.current()
    need(c&&identities.every(k=>g[k]===c[k])&&c.current===true&&c.ordinary===true&&c.nonTrader===true&&
      c.clear===true&&c.active===true&&c.capacity===true&&positive(c.life)&&Number.isSafeInteger(c.revision)&&
      c.revision>=0&&c.boundaryRevision===c.revision&&positive(c.eventEpoch),'current-owner')
    const actor=index.get(g.actor),bag=index.get(g.bag)
    need(live(actor)&&live(bag)&&bag.parent===g.actor&&bag.life===c.life&&
      bag.template==='object/tangible/inventory/shared_character_inventory.iff','bag')
    const pin={actorLife:actor.life,bagLife:bag.life,eventEpoch:c.eventEpoch}
    if(original)need(same(pin,original.pin),'root-change')
    need(Number.isSafeInteger(c.boundary)&&c.boundary>=0,'boundary')
    return {...pin,revision:c.revision,boundary:c.boundary}
  }
  function target(x,key){
    need(valid(x?.id)&&![g.actor,g.bag].includes(x.id)&&x.key===key&&positive(x.life)&&
      x.parent===g.bag&&x.trade===false&&Number.isInteger(x.count)&&x.count>=0&&
      x.count<=(key===keys[0]?2:1),'settled-target')
    stage='target-index'
    const o=index.get(x.id)
    need(live(o)&&o.life===x.life&&o.parent===g.bag&&o.arrangement===-1&&o.visible!==false&&
      o.nameRef?.table==='static_item_n'&&o.nameRef.key===key&&o.descriptionRef?.table==='static_item_d'&&
      o.descriptionRef.key===key&&o.count===x.count,'target-life')
  }
  function check(){
    tick()
    need(pending&&last<pending.deadline,'menu-deadline',pending?.deadline,last)
    stage='menu-lifetime'
    need(io.menuCurrent(pending.sequence)===true,stage)
    need(same(current(),pending.pin),'inventory-change')
    target(pending.row,keys[history.length])
  }
  function request(){
    return guarded(()=>{
      const step=history.length
      need(!pending&&step<2,'request-order')
      const t=tick(),p=current()
      stage='receipt-provider'
      const {binding,frames,first:fault}=receipt.evidence()
      need(same(binding,g)&&fault===null&&frames.length===step+1,'receipt')
      const cut=frames[step]
      need(cut.phase===(step?'afterImperial':'original')&&cut.settled===true&&cut.active===true&&
        cut.complete===true&&cut.issues.length===0&&cut.actorLife===p.actorLife&&cut.bagLife===p.bagLife&&
        cut.sequence===p.boundary&&positive(cut.observed_ms)&&cut.observed_ms>=g.opened_ms&&cut.observed_ms<=t,'settlement')
      const R1=cut.rows.find(x=>x.key===keys[1])
      target(R1,keys[1])
      if(!step){
        const I3=cut.rows.find(x=>x.key===keys[0])
        target(I3,keys[0])
        need(I3.id!==R1.id,'same-id')
        original={pin:{actorLife:p.actorLife,bagLife:p.bagLife,eventEpoch:p.eventEpoch},
          R1,I3,revision:p.revision,frame:cut}
      }else{
        const h=history[0]
        need(same(frames[0],original.frame)&&same(cut.action,{id:h.id,life:h.life,sequence:h.sequence,
          order:h.order,sent:true})&&h.sent===true&&cut.observed_ms>=h.selected_ms&&
          p.revision>original.revision&&same(R1,original.R1),'imperial-settlement')
      }
      stage='menu-sequence'
      const row=step?R1:original.I3,sequence=io.menuSequence()
      need(Number.isInteger(sequence)&&sequence>0&&sequence<=255&&!used.has(sequence),'sequence')
      used.add(sequence)
      stage='menu-deadline'
      const deadline=io.menuDeadline(sequence)
      need(positive(deadline)&&deadline>t&&deadline<=g.expires_ms,'deadline')
      pending={row,sequence,deadline,pin:p,requested_ms:t}
      stage='menu-encoder'
      const packet=wire.menuRequest(g.actor,row.id,sequence,false)
      stage='request-reservation'
      need(io.spend({action:'disk-menu',id:row.id,life:row.life,sequence})===true,'request-reservation')
      check()
      need(!first,'stopped')
      stage='request-dispatch'
      need(io.sendRaw(packet)===true,stage)
      return true
    })
  }
  // Only original parseWorld menu callbacks from this owner's World.
  function menu(e){
    return guarded(()=>{
      need(pending&&!pending.reply&&e?.type==='menu'&&e.id===pending.row.id&&e.sequence===pending.sequence,'reply')
      check()
      stage='radial'
      const status=radial(e.entries,111)
      pending.status=status
      need(status==='enabled','radial','enabled',status)
      const r=e.entries.find(x=>x.type===111)
      pending.reply={type:111,parent:r.parent,flags:r.flags,label:r.label,observed_ms:last}
      need(r.parent===0&&r.flags===3&&r.label===label,'combine-row')
      return true
    })
  }
  function select(){
    return guarded(()=>{
      need(pending?.reply&&history.length<2,'selection-order')
      check()
      const {row:{key,id,life},sequence,requested_ms,reply}=pending
      stage='selection-encoder'
      const packet=Buffer.alloc(16)
      packet.writeUInt16LE(3);packet.writeUInt32LE(opcode('ObjectMenuSelectMessage::MESSAGE_TYPE'),2)
      packet.writeBigInt64LE(BigInt(id),6);packet.writeUInt16LE(111,14)
      stage='selection-reservation'
      const order=io.spend({action:'disk-combine',id,key,life,sequence,type:111})
      need(positive(order)&&order>pending.pin.boundary,'selection-reservation')
      check()
      const record={actor:g.actor,id,key,life,sequence,requested_ms,...reply,selected_ms:last,order,once:true,sent:null}
      history.push(record);pending=null
      need(!first,'stopped')
      stage='selection-dispatch'
      need(io.sendRaw(packet)===true,stage)
      record.sent=true
      return true
    })
  }
  return Object.freeze({request,menu,select,stop(){if(!first)guarded(()=>{tick();first={field:pending?(pending.reply?'selection-interrupted':'missing-menu-reply'):'stopped',at:last,step:history.length,deadline:pending?.deadline}})},
    read:()=>structuredClone({history,pending,issue:first??null})})
}
