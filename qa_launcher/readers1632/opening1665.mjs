// SWG-460. Passive CM_showLootBox join on the recipient's original World only.
import {isDeepStrictEqual as same} from 'node:util'
import {createHash} from 'node:crypto'
const positive=n=>Number.isSafeInteger(n)&&n>0
const hash=p=>createHash('sha256').update(p).digest('hex')
export function lootBox1665(packet,actor,opcode){
 if(!Buffer.isBuffer(packet)||packet.length<6)throw Error('wire-header')
 if(packet.readUInt32LE(2)!==opcode('ObjControllerMessage'))return null
 if(packet.length<14)throw Error('controller-header')
 if(packet.readUInt32LE(10)!==1212)return null
 if(packet.length<30||packet.readUInt16LE(0)!==5||packet.readUInt32LE(6)!==11||
    packet.readFloatLE(22)!==0)throw Error('loot-header')
 if(String(packet.readBigInt64LE(14))!==actor)throw Error('loot-recipient')
 const n=packet.readInt32LE(26)
 if(n<0||n>1024||packet.length!==30+n*8)throw Error('loot-size')
 const ids=Array.from({length:n},(_,i)=>String(packet.readBigInt64LE(30+i*8)))
 return {ids,packetSha:hash(packet)}
}

// authenticate verifies custody originals and the full ordered 1212 projection.
// The controller payload contains no source-chest ID or slot attribution.
export function opening1665(record,{authenticate,opcode,chest1665}){
 const out={issue:null,actionRan:null,boxes:[],delivery:null,normalSlots:null,
   bonus:null,redirect:null,destroyed:null}
 let stage='authentication'
 function need(ok,field,expected=true,actual=null){
   if(!ok){out.issue={stage,field,expected,actual};throw Error('hold')}
 }
 try{
   const {custody,window}=authenticate(record)
   const {job,opening,settled,handoff,pickup,award}=custody
   const r=job.recipient
   const transferred=job.winner.actor!==r.actor
   const received=transferred?handoff:pickup
   stage='opening'
   need(same(window.job,job)&&same(window.owner,r)&&window.ordinary===true&&window.current===true&&
     received?.chest===job.chest&&received.recipient===r.actor&&received.moved===true&&
     award.row.marker===true&&award.row.chest===job.chest,'original-transfer')
   need(same(opening.job,job)&&opening.chest===job.chest&&opening.actor===r.actor&&
     opening.action==='ITEM_USE'&&positive(opening.life)&&opening.life===window.chestLife&&
     positive(opening.sequence)&&window.openSequence===opening.sequence&&window.sent===true,'use')
   out.actionRan=true
   stage='window'
   need(window.exclusive===true&&window.complete===true&&window.openCount===1&&
     window.settleSequence===settled.sequence&&positive(settled.sequence)&&
     settled.sequence>opening.sequence&&Array.isArray(window.frames),'exclusive-coverage')
   let last=opening.sequence
   for(const frame of window.frames){
     need(positive(frame.sequence)&&frame.sequence>last&&frame.sequence<settled.sequence,'order')
     last=frame.sequence
     let box
     try{box=lootBox1665(frame.packet,r.actor,opcode)}
     catch(e){need(false,e.message,'original recipient CM_showLootBox')}
     if(box)out.boxes.push({...box,sequence:last})
   }
   need(out.boxes.length===1,'box-count',1,out.boxes.length)
   const ids=out.boxes[0].ids
   need(ids.length===1||ids.length===2,'result-count','one or two',ids.length)
   need(new Set(ids).size===ids.length&&ids.every(x=>BigInt(x)>1n),'distinct-ids',ids.length,new Set(ids).size)
   need(same(settled.items,ids),'ordered-deliveries',ids,settled.items)
   stage='custody'
   const c=chest1665(custody,x=>x)
   out.destroyed=c.destroyed
   need(!c.issue&&(transferred?c.handoff:c.pickup)&&c.opener?.item?.life===opening.life,'W7','verified recipient cut',c.issue)
   need(c.items.length===ids.length&&c.items.every(({item},i)=>item.id===ids[i]),'ordered-items')
   out.delivery=c.items.map(({item,previous},index)=>({
     index,id:item.id,life:item.life,template:item.template,count:item.count,
     previous:previous?.count??null,existingStack:previous!==null,
     nameRef:structuredClone(item.nameRef??null),
     staticNameKey:item.nameRef?.table==='static_item_n'&&typeof item.nameRef.key==='string'&&
       item.nameRef.key.length?item.nameRef.key:null
   }))
 }catch{out.issue??={stage,field:'incomplete-input',expected:'authenticated '+stage,actual:null}}
 return out
}
