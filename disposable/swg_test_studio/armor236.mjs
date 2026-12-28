// SWG-1002. No setup, grants, appearance equipment, swaps, disposal or trade.
// Only the current ordinary W7 eta and one independently witnessed direct ID.
import {createHash} from 'node:crypto'
import {combatEvent} from './combat_event.mjs'

const tag=s=>createHash('sha256').update(s,'utf8').digest('hex')
const digest=(s,n=64)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^(0+)$/.test(s)
const id=s=>typeof s==='string'&&/^[1-9][0-9]{0,18}$/.test(s)&&BigInt(s)>1n&&BigInt(s)<2n**63n
const need=(ok,why)=>{if(!ok)throw Error(why)}
const live=o=>o?.present===true&&o.ready===true&&o.visible!==false
const slotsEqual=(actual,expected)=>Array.isArray(actual)&&actual.length===expected.length&&
  expected.every(name=>actual.includes(name))
const members=['id','tester','slot','actor','attempt','generation','build','piece','expires']
const pending='@obj_attr_n:bio_link_pending'

// W1-A239-W6, shared arrangement/wearables MIFs at dsrc 00b8fc7ea517.
// Each has a single ARG. Its slots are simultaneous, not alternatives.
const arrangement = Object.freeze({
  bicep_camo_r:[0,'bicep_r'],
  bracer_camo_l:[0,'bracer_upper_l','bracer_lower_l'],
  bracer_camo_r:[0,'bracer_upper_r','bracer_lower_r'],
  helmet_camo:[0,'hat','eyes'],
  chest_plate_camo:[0,'chest2'],
  gloves_camo:[0,'gloves']
})

export function supportsScout236(piece){ return typeof piece==='string'&&Object.hasOwn(arrangement,piece) }
export function regularSlots236(piece,arrangementId){
  if(!supportsScout236(piece)||arrangementId!==arrangement[piece][0])return null
  return arrangement[piece].slice(1)
}

// ContainerInterface::transferItemToUnknownContainer chooses transferItemArmor
// for a slotted armor destination and transferItemMisc to an ordinary volume.
// ClientCommandQueue normalizes names. Use only the pinned private serializer.
export function extendArmor236(source) {
  const start="function command(character, sequence, name, params = '', target = 0)"
  need(source.split(start).length===2&&!source.includes('equip236'),'serializer')
  return source+'\nconst scoutArrangements='+JSON.stringify(arrangement)+';\n'+`
    export function equip236(actor,item,piece,seq) {
      if(!Object.hasOwn(scoutArrangements,piece))throw Error('unsupported armor')
      return command(actor,seq,'transferitemarmor',' '+actor+' '+scoutArrangements[piece][0]+' 0.000000 0.000000 0.000000',item)
    }
    export function store236(actor,item,bag,seq) {
      if (actor===bag||actor===item||item===bag)throw Error('unsupported inventory')
      return command(actor,seq,'transferitemmisc',' '+bag+' -1 0.000000 0.000000 0.000000',item)
    }
  `
}

// library/sui.java emits msgbox before setAssociateRange. A zero object
// does not name the item. Only accept that case in the unique pending
// transfer window below, with an exact fresh dialog and command receipt.
function prompt(e,item,yes,sui) {
  need(e.type==='page'&&e.update===false&&!e.unsupported&&e.template==='Script.messageBox'&&
    Number.isInteger(e.page)&&e.page>0&&e.page<=0x7fffffff&&
    ((e.object===item&&e.range===16)||(e.object==='0'&&e.range===0)),'association')
  const expected=[
    ['Prompt.lblPrompt','Text','@sui:bio_link_item_prompt'],
    ['bg.caption.lblTitle','Text','@sui:bio_link_item_title'],
    ['btnRevert','Enabled','False'],['btnRevert','Visible','False'],
    ['btnCancel','Text','@no'],['btnOk','Text','@yes']]
  need(e.commands.length===8&&e.commands.every(({code,narrow,wide},i)=>
    i<2 ? code===5&&wide.length===0&&narrow.length===3&&narrow[0]===''&&
          narrow[1]===String.fromCharCode(9+i)&&narrow[2]==='handleEquipBioLinkSui'
        : code===3&&wide.length===1&&narrow.length===2&&
          [...narrow,...wide].every((s,j)=>s===expected[i-2][j])),'callback')
  const state=sui.buildPage(e,undefined,x=>x),v=state.view
  need(v.layout==='message'&&v.title===expected[1][2]&&v.prompt===expected[0][2]&&
       !v.disabled&&!v.list&&!v.input&&v.buttons.length===2&&
       v.buttons.every((b,i)=>!b.disabled&&b.role===(i?'cancel':'ok')&&b.label===(i?'@no':'@yes')),'buttons')
  const response=sui.pageValues(state,{event:v.buttons[yes?0:1].event})
  need(response.index===(yes?0:1)&&response.values.length===0&&response.close===true,'response')
  return response
}

// Only public numeric measurements leave the observer. Unknown or conflicting
// rows are null. In particular an item name never proves a wearer identity.
function examine(rows,name) {
  need(Array.isArray(rows)&&rows.length>0&&rows.length<=1024&&rows.every(row=>
    Array.isArray(row)&&row.length===2&&row.every(x=>typeof x==='string')),'attributes')
  const value=key=>{
    const matches=rows.filter(([k])=>k===key)
    return matches.length===1?matches[0][1]:null
  }
  const number=key=>{
    const v=value(key)
    return /^-?[0-9]{1,9}$/.test(v)?Number(v):null
  }
  const condition=value('condition'),bio=value('bio_link')
  const stats={
    condition:/^[0-9]{1,9}\/[0-9]{1,9}$/.test(condition)?condition:null,
    level:number('@proc/proc:required_combat_level')
  }
  for (const stat of ['luck','constitution','precision'])
    stats[stat]=number('cat_skill_mod_bonus.@stat_n:'+stat+'_modified')
  for (const defense of ['kinetic','energy'])stats[defense]=number('cat_armor_standard_protection.armor_eff_'+defense)
  for (const defense of ['acid','cold','electrical','heat'])
    stats[defense]=number('cat_armor_special_protection.armor_eff_elemental_'+defense)
  const linked=typeof name==='string'&&name.trim()!==''&&!name.startsWith('@')&&bio===name
  return {stats,no_trade:value('no_trade')==='',link:bio===pending?'pending':linked?'eta':'unknown'}
}

export function armor236({identity,current,authorize,ops,sui}) {
  const pin=Object.freeze(Object.fromEntries(members.map(k=>[k,identity[k]])))
  need(pin.id==='W3-1002-scout'&&pin.tester==='W7'&&pin.slot==='eta'&&id(pin.actor)&&
       digest(pin.attempt,32)&&digest(pin.generation)&&digest(pin.build)&&Number.isSafeInteger(pin.expires)&&
       supportsScout236(pin.piece),'identity')
  const [index,...slots]=arrangement[pin.piece]
  const key='armor_scouttrooper_'+pin.piece+'_04_01'
  const pages=new Set(),open=new Set(),sequences=new Set(),done=new Set()
  let stopped=false,running=false,scene=false,piece,refs,previous,active
  const stop=()=>{stopped=true}
  const valid=()=>!stopped&&Date.now()<pin.expires*1000
  function snapshot(worn) {
    const s=current(piece)
    need(valid()&&members.every(k=>s?.[k]===pin[k])&&s.ordinary===true&&s.eligible===true&&
         s.no_transfer===true&&s.appearance_empty===true&&slotsEqual(s.regular_slots,worn?slots:[]),'unsafe')
    const {actorLife:a,container:b,target:t}=s
    need(live(a)&&a.id===pin.actor&&a.parent==='0'&&live(b)&&b.template==='inventory'&&b.parent===a.id&&
         live(t)&&id(b.id)&&id(t.id)&&new Set([a.id,b.id,t.id]).size===3&&t.template===key&&
         tag(pin.attempt+':'+t.id)===piece&&t.parent===(worn?a.id:b.id)&&t.arrangement===(worn?index:-1),
         'ownership')
    if (!refs)refs={a,b,t,id:t.id,bag:b.id}
    need(a===refs.a&&b===refs.b&&t===refs.t&&b.id===refs.bag&&t.id===refs.id,'lifetime')
    return s
  }
  function raw(packet) {
    if (!active||!Buffer.isBuffer(packet)||packet.length<14||
        packet.readUInt32LE(2)!==0x80ce5e46||packet.readUInt32LE(10)!==279) return
    try {
      const result=combatEvent(packet,pin.actor)
      need(result?.kind==='command'&&!active.results.has(result.sequence),'receipt')
      active.results.set(result.sequence,result.result)
    }catch{stop()}
  }
  function receive(e) {
    if (stopped) return
    if (e.type==='scene') {
      if (scene||refs||e.scene!=='terrain/tatooine.trn')stop()
      scene=true
    }
    if (e.type==='pageClose') {
      open.delete(e.page)
      if(active?.page?.page===e.page&&!active.answered)stop()
    }
    if (e.type==='page') {
      if (pages.has(e.page)||!active?.expectPage||active.page||open.size)stop()
      else active.page=e
      pages.add(e.page);open.add(e.page)
    }
    if(!refs)return
    if(e.type==='object'&&[pin.actor,refs.bag,refs.id].includes(e.id))stop()
    if(e.type==='parent'&&e.id===refs.id) {
      if (active?.destination&&e.parent===active.destination&&e.arrangement===active.arrangement)
        active.moved=true
      else if(e.parent!==previous?.parent||e.arrangement!==previous?.arrangement)stop()
    }
    if(e.type==='attributes'&&e.id===refs.id&&active?.inspect) {
      if(active.rows)stop()
      active.rows=e.rows
    }
  }
  async function wait(check) {
    const until=Date.now()+7000
    while(valid()&&!check()&&Date.now()<until)await new Promise(r=>setTimeout(r,20))
    need(valid()&&check(),'incomplete')
  }
  async function completion(sequence,check) {
    need(Number.isInteger(sequence)&&sequence>0&&sequence<=0xffffffff&&!sequences.has(sequence),'sequence')
    sequences.add(sequence)
    await wait(()=>active.results.has(sequence)&&(active.results.get(sequence)!==0||check()))
    need(active.results.get(sequence)===0,'command')
  }
  async function inspect(worn) {
    snapshot(worn)
    active={inspect:true,results:new Map()}
    await completion(ops.attributes(refs.id),()=>!!active.rows)
    const s=snapshot(worn)
    const facts=examine(active.rows,s.actorLife.customName||ops.name)
    active=null
    return facts
  }
  async function requireApproval(evidence,worn,step,details={}) {
    const {actor,...scope}=pin
    const actorHash=tag('W3-1002-scout:70e:W7:eta:'+actor)
    const request=Object.freeze({...scope,actorHash,action:evidence.action,item:piece,previous:evidence.previous,step,...details})
    let timer
    try{
      need(await Promise.race([authorize(request),new Promise(r=>{timer=setTimeout(()=>r(false),10000)})])===true,
           'authorization')
    } finally {clearTimeout(timer)}
    snapshot(worn)
  }
  async function action(stage,v) {
    const report={action:stage,piece:pin.piece}
    if (running||!valid()||done.has(stage))return {...report,issue:'unavailable'}
    running=true
    try{
      const prior={cancel:'supply',worn:'cancel',stored:'worn',inspect:'audit'}[stage]
      const worn=stage==='stored',audit=stage==='inspect',pendingFirst=stage==='cancel'||stage==='worn'
      need(v.action===prior&&v.piece===pin.piece&&digest(v.receipt)&&digest(v.item)&&
           v.relog===audit&&v.type===1&&v.faction===-615855020&&v.level===90&&
           v.link===(pendingFirst?'pending':'eta')&&v.parent===(worn?'regular':'bag')&&
           slotsEqual(v.regular_slots,worn?slots:[])&&(!piece||piece===v.item)&&
           (audit?!refs:pendingFirst&&stage==='cancel'?!refs:done.has(prior))&&!open.size,'stage')
      piece=v.item
      Object.assign(report,{item:piece,previous:v.receipt})
      const view=snapshot(worn)
      previous={parent:refs.t.parent,arrangement:refs.t.arrangement}
      if (audit) {
        const facts=await inspect(false)
        need(view.no_children===true&&snapshot(false).no_children===true&&!open.size,'audit')
        Object.assign(report,facts,{direct:true,no_children:true,reexamined:true,
             wearer_matches:facts.link==='eta',appearance_empty:true})
      } else {
        if(pendingFirst) {
          report.before=await inspect(false)
          need(report.before.link==='pending'&&report.before.no_trade,'pending')
        }
        await requireApproval(report,worn,'transfer')
        need(!open.size,'page-open')
        active={expectPage:pendingFirst,results:new Map()}
        report.transfer_attempted=true
        if(worn) {
          active.destination=refs.bag
          active.arrangement=-1
          await completion(ops.store(refs.id,refs.bag),()=>active.moved)
          snapshot(false)
          Object.assign(report,{ordinary_unequip:true,direct:true})
        } else {
          const yes=stage==='worn'
          await completion(ops.equip(refs.id,pin.piece),()=>!!active.page)
          snapshot(false)
          const page=active.page
          const reply=prompt(page,refs.id,yes,sui)
          const pageTag=tag(pin.attempt+':'+page.page)
          await requireApproval(report,false,'answer',{page:pageTag,reply:yes?'Yes':'No'})
          need(open.size===1&&open.has(page.page),'page-changed')
          active.answered=true
          if(yes){active.destination=pin.actor;active.arrangement=index}
          report.answer_attempted=true
          need(ops.answer(page.page,reply.index,reply.values)!==false,'answer')
          open.delete(page.page)
          Object.assign(report,{prompt_for_item:true,prompt_binding:page.object==='0'?'correlated':'object',
             reply:yes?'Yes':'No',page:pageTag,regular_equip:true})
          if(yes) {
            await wait(()=>active.moved)
            const after=snapshot(true)
            Object.assign(report,{wearer_matches:true,regular_slots:[...after.regular_slots],appearance_empty:true})
          }else snapshot(false)
        }
        const after=stage==='worn'
        previous={parent:refs.t.parent,arrangement:refs.t.arrangement}
        report.after=await inspect(after)
        need(!open.size&&report.after.no_trade&&report.after.link===(stage==='cancel'?'pending':'eta'),'link')
      }
      need(valid()&&!open.size,'unsettled')
      done.add(stage)
      return {...report,no_open_prompts:true,no_transfer:true,exclusive_clean_ordinary:true}
    }catch{
      stop()
      return {...report,issue:'unverified'}
    }finally{active=null;running=false}
  }
  return Object.freeze({raw,receive,stop,promptFree:()=>!open.size,healthy:valid,cancel:v=>action('cancel',v),equip:v=>action('worn',v),
    unequip:v=>action('stored',v),inspect:v=>action('inspect',v)})
}
