// W8-726-comm, one ordinary W2 gamma peer. The authenticated host owns
// admission, verified A221 reads, one-use action signatures and cleanup.
// Never return IDs, raw prose or receipt bodies in public observations.
import {loginPages} from './login423.mjs'
import {bMode} from './swg_test_studio/b_mode.mjs'
import {tradeEvent} from './swg_test_studio/trade_wire.mjs'
import {attributes} from './swg_test_studio/attributes.mjs'
import {radial} from './swg_test_studio/radial.mjs'
import {combatEvent} from './swg_test_studio/combat_event.mjs'

const slots=['relic_comm_maximilian_veers','relic_comm_obi_wan_ghost']
const inventory='object/tangible/inventory/shared_character_inventory.iff'
const indexed=new Set(['object','baselines','details','parent','motion','transform'])
const digest=(x,n=64)=>typeof x==='string'&&x.length===n&&/^[0-9a-f]+$/.test(x)&&!/^0+$/.test(x)
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)<2n**63n
const pair=(a,b)=>Array.isArray(a)&&a.length===2&&a[0]===b[0]&&a[1]===b[1]
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))

// Current self CREO6 field 2, independently framed. The ordinary details
// projection may omit it when a named effect or mixed pool update is present.
// No inference from posture, elapsed time or a different actor's state.
export function combat6(r,delta,equipment){
  const need=ok=>{if(!ok)throw Error('Incomplete combat state')}
  const count=r.u16(),seen=new Set()
  need(count>0&&count<=35&&(delta||count>=18))
  let value
  const list=(max,read)=>{
    const n=r.u32();r.u32()
    need(n<=max)
    for(let j=0;j<n;j++)read()
  }
  for(let i=0;i<(delta?count:Math.min(count,23));i++){
    const f=delta?r.u16():i
    need(f<=34&&!seen.has(f));seen.add(f)
    if(f===1){r.text();r.u32();r.text()}
    else if(f===2){const v=r.byte();need(v<2);value=!!v}
    else if(!delta&&[3,5,6].includes(f))list(1024,()=>r.take(f===6?4:8))
    else if(!delta&&f===7)list(1024,()=>{
      need(r.byte()===0);r.text();r.text();r.text();r.take(16)
    })
    else if(f===8)r.u16()
    else if([0,4,9,15,19,20,29].includes(f))r.u32()
    else if([10,11,24].includes(f))r.text()
    else if([12,13,16,17,34].includes(f))r.take(8)
    else if(f===14){r.take(8);r.text();r.take(8)}
    else if([18,25,27,28,30,31,32].includes(f))r.byte()
    else if(f===21||f===22){
      // Same AutoDeltaVector operations and packed reset count as encounter209.
      const n=r.u32();r.u32()
      need(n<=(delta?128:32))
      if(!delta)r.take(n*4)
      else for(let j=0;j<n;j++){
        const op=r.byte();need(op<=4)
        if(op===4)continue
        const index=r.u16()
        if(op===1||op===2)r.int()
        if(op===3){need(index<=32&&j+index<n);r.take(index*4);j+=index}
      }
    }
    else if(delta&&f===23&&equipment){
      // SWG-185 owner only. An equipment update may precede a combat flag.
      // Root continuity is validated independently by the owner observer.
      const updates=r.u32()
      if(updates===0)r.u32()
      else need(equipment(r,updates)===true)
    }
    else if(delta&&i===count-1&&r.pos<r.packet.length){
      // A final unrelated field has no trailing combat operation.
      r.take(r.packet.length-r.pos)
    }else need(false)
  }
  if(delta||count<=23)need(r.pos===r.packet.length)
  else need(r.packet.length-r.pos>=8) // framed tail begins with the equipment vector
  return value
}

// Applied only to the host's hash-verified in-memory world-messages.js.
// consume_relic.java: SERVER_MENU11, never consume-all or deconstruction.
export function extendComm289(source) {
  const line="return message('ObjectMenuSelectMessage::MESSAGE_TYPE', id(target), u16(type));"
  if(source.split(line).length!==2||source.includes('add289'))throw Error('Unsupported menu serializer')
  return source+"\nexport const add289=target=>message('ObjectMenuSelectMessage::MESSAGE_TYPE',id(target),u16(121));\n"
}

// ChatSystemMessage with a single packed OT_prosePackage. pgc_quests
// passes the same relic twice, TO collection slot and DI actualCount.
// Accept neither a plain chat substring nor a reply for the other item.
function count(packet,item,slot) {
  if(packet.length<24||packet.length>131072||packet.readUInt32LE(2)!==0x6d2a6413||
    packet.readUInt16LE()!==4||packet[6]||packet.readUInt32LE(7)||
    packet.readUInt32LE(11)*2!==packet.length-15||packet.readUInt16LE(15)>1||
    packet[17]!==1||packet.readInt32LE(18)!==-1)return
  let n=22
  const take=k=>{const start=n;n+=k;if(n>packet.length)throw Error();return start}
  const u32=()=>packet.readUInt32LE(take(4))
  const net=()=>String(packet.readBigInt64LE(take(8)))
  const text=()=>{const size=packet.readUInt16LE(take(2));return packet.toString('latin1',take(size),n)}
  const sid=(table,key)=>text()===table&&u32()===0&&text()===key
  try {
    if(!sid('saga_system','relic_consume_success'))return
    for(let i=0;i<2;i++){
      if(net()!==item)return
      const table=text(),index=u32(),key=text(),chars=u32()
      if((table||index||key)&&(!table||(!index&&!key)||chars))return
      take(2*chars)
    }
    if(net()!=='0'||!sid('collection_n',slot)||u32()!==0)return
    const actual=u32()
    if(u32()||packet[take(1)]||packet.readUInt16LE(15)&&packet[take(1)]||n!==packet.length)return
    return actual
  }catch{return}
}

export function commPeer289(task,actor,Index,reader) {
  const pin=Object.freeze({...task})
  if(pin.kind!=='ordinary'||pin.mode!=='comm289'||pin.id!=='W8-726-comm'||pin.tester!=='W2'||
     pin.slot!=='gamma'||!id(actor)||!digest(pin.attempt,32)||!digest(pin.scope)||!digest(pin.build)||
     !digest(pin.generation)||!Number.isSafeInteger(pin.expires))throw Error('Wrong relic binding')
  const {opcode}=reader,base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  const crc=opcode(inventory),entities=new Index(x=>x===inventory||x===crc?'inventory':undefined)
  const retired=new Set(),menus=new Set(),examined=new Set(),tracker={}
  const live=o=>o?.present===true&&o.ready===true&&o.visible!==false&&!retired.has(o.id)
  let scene=false,ops,halt=false,transfer=false,fault,busy=false,refs,active,waiting,step=0
  let combatOwner,combatValue,combatFallback
  const notices=loginPages({serverClose:true})
  let starting=true
  function page(e){
    if(!notices.receive(e,starting&&!busy&&!refs)&&(refs||busy))stop()
  }
  const stop=()=>{halt=true}
  const lostCombat=()=>{combatOwner=undefined;combatValue=undefined;combatFallback=undefined;stop()}
  function bind({comm}={}) {
    if(ops||!['menu','attributes','add'].every(k=>typeof comm?.[k]==='function'))return stop()
    ops=comm
  }
  function bag(){
    const list=[...entities.children(actor)].filter(o=>o.template==='inventory')
    if(list.length===1&&live(list[0])&&list[0].parent===actor)return list[0]
  }
  function status(){
    starting=false
    const notice419=notices.diagnostic(),pending=notices.pending()
    const me=entities.get(actor),own_live=scene&&live(me),direct=!!bag()
    const command_map_known=!!(own_live&&!fault&&tracker.current)
    const ordinary=fault==='owner-admin'?false:command_map_known?true:null
    const parent_known=own_live&&me.parent!=null,world_parent=parent_known?me.parent==='0':null
    const posture_known=own_live&&Number.isInteger(me.posture)
    const posture_ok=posture_known?[0,8].includes(me.posture):null
    const bound=own_live&&combatOwner===me
    const combat_fallback=bound&&typeof combatFallback==='boolean'
    const in_combat=bound&&typeof combatValue==='boolean'?combatValue:null
    const unexpired=Date.now()<pin.expires*1000
    return {...(notice419?{notice419:{...notice419}}:{}),ordinary,direct,no_transfer:!transfer,no_open_prompts:!notices.blocked()&&!pending,
      ...(pending&&!notices.blocked()?{unanswered_veteran:true}:{}),
      scene,attached:!!ops,own_live,parent_known,world_parent,posture_known,posture_ok,combat_fallback,
      combat_known:in_combat!==null,in_combat,command_map_known,stopped:halt,unexpired,
      eligible:!!(scene&&ops&&!halt&&!transfer&&!notices.blocked()&&direct&&ordinary===true&&
        unexpired&&world_parent&&in_combat===false&&posture_ok)}
  }
  function raw(packet,event){
    if(halt)return
    try {
      if(tradeEvent(packet)){transfer=true;return stop()}
      const op=packet.readUInt32LE(2)
      if((op===base||op===delta)&&packet.length>=14&&String(packet.readBigInt64LE(6))===actor){
        if(packet.length<19||packet.toString('latin1',14,18)!=='OERC')fault='owner-frame'
        else if(packet[18]===4)fault??=bMode(packet,reader,!!tracker.current,tracker)
        else if(packet[18]===6){
          const me=entities.get(actor)
          if(!scene||!me?.present||retired.has(actor)||packet.readUInt16LE()!==5||
             packet.length<25||packet.readUInt32LE(19)!==packet.length-23||
             event&&(event.type!=='details'||event.id!==actor))return lostCombat()
          const parsed=event?.fields?.inCombat
          try{
            const value=combat6(new reader.Reader(packet.subarray(23)),op===delta)
            if(op===base){
              if(combatOwner||typeof value!=='boolean')return lostCombat()
              combatOwner=me
            }else if(combatOwner!==me)return lostCombat()
            if(parsed!==undefined&&parsed!==value)return lostCombat()
            if(value!==undefined){
              combatValue=value
              combatFallback=parsed===undefined?value:undefined
            }
          }catch{return lostCombat()}
        }
        if(fault)return stop()
      }
      if(active?.results&&op===0x80ce5e46&&packet.readUInt32LE(10)===279){
        const r=combatEvent(packet,actor)
        if(r?.kind!=='command'||active.results.has(r.sequence))return stop()
        active.results.set(r.sequence,r.result)
      }
      if(waiting){
        const n=count(packet,waiting.id,slots[waiting.index])
        if(n!==undefined){
          if(waiting.message_x1!==null||n!==1)return stop()
          waiting.message_x1=true
        }
      }
    }catch{stop()}
  }
  function receive(e){
    if(halt)return
    if(e.type==='scene'){
      if(scene||e.scene!=='terrain/tatooine.trn'){scene=false;return lostCombat()}
      scene=true
    }
    if(e.type==='logout'){scene=false;return lostCombat()}
    if(e.type==='pageClose'||e.type==='page')return page(e)
    if(indexed.has(e.type)){
      if(e.type==='object'&&(!e.present||entities.get(e.id)?.present))retired.add(e.id)
      entities.apply(e)
      if(e.id===actor&&(!scene||retired.has(actor)||combatOwner&&(entities.get(actor)!==combatOwner||
          e.type==='details'&&e.fields?.inCombat!==undefined&&e.fields.inCombat!==combatValue)))return lostCombat()
      if(!refs)return
      if(e.type==='object'&&[actor,refs.bag].includes(e.id))return stop()
      const i=refs.items.indexOf(e.id)
      if(i!==-1&&e.type==='object'){
        if(waiting?.id!==e.id||waiting.destroyed||e.present!==false||entities.get(e.id)?.present)return stop()
        waiting.destroyed=true
      }
      if(e.type==='parent'){
        if(e.id===actor&&e.parent!=='0'||e.id===refs.bag&&e.parent!==actor)return stop()
        if(i!==-1&&(e.parent!==refs.bag||e.arrangement!==-1)&&
            !(waiting?.id===e.id&&e.parent==='0'))return stop()
      }
    }
    if(e.type==='attributes'||e.type==='menu'){
      const seen=e.type==='menu'?menus:examined
      const prior=seen.has(e.id)
      seen.add(e.id)
      if(!refs?.items.includes(e.id))return
      if(prior||active?.id!==e.id||active.kind!==e.type||active.reply||
          e.type==='menu'&&e.sequence!==active.seq)return stop()
      active.reply=e
    }
  }
  // Only the host's validated read can attest static keys, slot objvars,
  // singleton count and membership of this issuance. Never infer from CRC.
  function valid(p,n){
    if(p?.scope!==pin.scope||p.attempt!==pin.attempt||!digest(p.proof)||!id(p.bag)||
       !Array.isArray(p.items)||p.items.length!==2||!id(p.items[0])||!id(p.items[1])||
       new Set([actor,p.bag,...p.items]).size!==4||p.ready!==true||p.closed!==false||p.pair!==true||
       !pair(p.raw,[n>0?2:0,n>1?2:0])||!pair(p.present,[n===0,n<2]))return false
    return !refs||p.bag===refs.bag&&pair(p.items,refs.items)
  }
  function owned(n){
    if(!status().eligible||bag()!==refs.container||entities.get(actor)!==refs.owner)return false
    return refs.items.every((key,i)=>{
      const o=entities.get(key)
      if(i<n)return retired.has(key)&&!o?.present
      return live(o)&&o===refs.targets[i]&&o.parent===refs.bag&&o.arrangement===-1&&
        (!o.nameRef||o.nameRef.table!=='static_item_n'||o.nameRef.key==='saga_'+slots[i])&&
        ![...entities.children(key)].length
    })
  }
  async function until(check){
    const deadline=Date.now()+5000
    while(status().eligible&&!check()&&Date.now()<deadline)await wait(20)
    return status().eligible&&check()
  }
  async function inspect(p){
    const result={inspected:false,quality:[null,null],issue:'unavailable'}
    if(busy||refs||!valid(p,0)||!status().eligible||bag().id!==p.bag)return result
    busy=true
    const items=p.items.slice()
    refs={items,bag:p.bag,owner:entities.get(actor),container:bag()}
    try {
      result.issue='not-direct'
      if(!await until(()=>items.every(k=>live(entities.get(k)))))return result
      refs.targets=items.map(k=>entities.get(k))
      for(const [i,key] of items.entries()){
        if(!owned(0)||examined.has(key)||menus.has(key))return result
        active={kind:'attributes',id:key,results:new Map()}
        result.issue='attributes'
        const seq=ops.attributes(key)
        if(!Number.isSafeInteger(seq)||seq<1||seq>0xffffffff||!await until(()=>
             active.results.has(seq)&&(active.results.get(seq)!==0||!!active.reply))||
           active.results.get(seq)!==0||!owned(0))return result
        result.issue='quality'
        if(attributes(active.reply.rows,[{key:'pgc_relic_quality',value:'1'}])!=='match')return result
        result.quality[i]=1
      }
      refs.checked=result.inspected=true
      result.issue=null
      return result
    }catch{return result}
    finally{active=null;busy=false;if(!result.inspected)stop()}
  }
  async function add(index,p,authorize){
    const r={index,menu:'unknown',selection_attempted:false,selection_sent:false,
      destroyed:false,message_x1:null,issue:'unavailable'}
    if(busy||waiting||!refs?.checked||index!==step||index>1||!valid(p,step)||
       typeof authorize!=='function'||!owned(step))return r
    const key=refs.items[index],seq=index+1
    if(menus.has(key))return r
    const request=Object.freeze({...pin,action:'add',type:121,index,proof:p.proof})
    let timer
    busy=true
    try {
      active={kind:'menu',id:key,seq}
      r.issue='menu'
      if(ops.menu(key,seq)===false||!await until(()=>!!active.reply)||!owned(step))return r
      const rows=active.reply.entries
      r.menu=radial(rows,121)
      if(r.menu!=='enabled')return r
      const entry=rows.find(row=>row.type===121)
      if(entry.parent!==0||entry.label!=='@saga_system:relic_consume'||entry.flags!==3){
        r.menu='invalid'
        return r
      }
      r.issue='authorization'
      if(await Promise.race([authorize(request),new Promise(resolve=>{
          timer=setTimeout(()=>resolve(false),10000)
        })])!==true||!owned(step))return r
      waiting={id:key,index,proof:request.proof,destroyed:false,message_x1:null}
      r.selection_attempted=true
      r.issue='selection'
      const sent=ops.add(key)
      if(sent===false||typeof sent?.then==='function'){
        Promise.resolve(sent).catch(()=>{})
        return r
      }
      r.selection_sent=true
      r.issue='removal'
      if(await until(()=>waiting.destroyed&&waiting.message_x1!==null)||waiting.destroyed){
        if(owned(step+1))r.issue=null
      }
      return r
    }catch{return r}
    finally{
      clearTimeout(timer)
      if(waiting){r.destroyed=waiting.destroyed;r.message_x1=waiting.message_x1}
      active=null;busy=false
      if(r.issue)stop()
    }
  }
  function confirm(index,p){
    if(busy||!waiting||index!==step||!waiting.destroyed||!valid(p,step+1)||
       p.proof===waiting.proof||!owned(step+1))
      return {index,confirmed:false,issue:'unverified'}
    const message_x1=waiting.message_x1
    waiting=null
    step++
    return {index,confirmed:true,message_x1,issue:null}
  }
  return Object.freeze({raw,receive,bind,status,inspect,add,confirm,stop,notice423:notices.diagnostic})
}
