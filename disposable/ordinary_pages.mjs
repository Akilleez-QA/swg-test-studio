import {unpackAddressed} from './ordinary_mail.mjs'
import {containerNotice} from './transfer_notice.mjs'
import {combatEvent} from './swg_test_studio/combat_event.mjs'
// All reads belong to one World receiver. No page supplies the script owner.
const check=b=>{if(!b)throw Error('Unavailable ordinary page')}
function registry(view){
  if(view.layout!=='list'||!view.list)return null
  const m=/^(Guild|City) Waypoint(s?)$/.exec(view.title)
  if(!m)return null
  const group=m[2]?/^(.+) \((\d+)\/25\)   /.exec(view.prompt):null
  if(m[2]&&(!group||Number(group[2])!==view.rows.length))return null
  return {kind:m[1].toLowerCase(),group:group?.[1]??null,options:!m[2]}
}

export function ordinaryPages({actor,client,guard,ownerLifetime,readObject,tangibleLife,visibleContents,submit,onPrompt,onDelivery,onGameEvent,visiblePeer}){
  let order=0,selection
  const pages=new Map()
  const shipFrames=new Map([
    ['CreateMissileMessage',10,66],['UpdateMissileMessage',5,26],
    ['ShipUpdateTransformCollisionMessage',5,58],['DestroyShipMessage',3,18],
    ['DestroyShipComponentMessage',4,22],['SceneDestroyObject',3,15]
  ].map(([name,count,size])=>[client.opcode(name),{name,count,size}]))
  function shipEvent(packet,{name,count,size}){
    if(packet.length!==size||packet.readUInt16LE()!==count)return
    const r=new client.Reader(packet.subarray(6))
    const vector=()=>[r.float(),r.float(),r.float()]
    const life=id=>id==='0'?null:readObject(id)?.lifetime??null
    let data
    if(name==='CreateMissileMessage'){
      const missileId=r.int(),source=r.id(),target=r.id()
      data={kind:'missileCreated',missileId,source,target,sourceLifetime:life(source),targetLifetime:life(target),
        sourcePosition:vector(),targetPosition:vector(),impactTime:r.int(),missileType:r.int(),
        weaponIndex:r.int(),targetComponent:r.int()}
    }else if(name==='UpdateMissileMessage'){
      const missileId=r.int(),ship=r.id(),countermeasureType=r.int(),updateType=r.int()
      data={kind:'missileUpdate',missileId,ship,lifetime:life(ship),countermeasureType,updateType,
        outcome:['miss','hit','countermeasured','countermeasureFailed'][updateType]??null}
    }else{
      const subject=r.id(),lifetime=life(subject)??tangibleLife(subject)
      if(name==='SceneDestroyObject'){
        const hyperspace=r.byte()
        if(lifetime===null||hyperspace>1)return
        data={kind:'sceneRemoval',subject,lifetime,hyperspace:!!hyperspace}
      }else if(name==='ShipUpdateTransformCollisionMessage'){
        data={kind:'shipCollisionUpdate',subject,lifetime,rotation:[...vector(),r.float()],
          position:vector(),velocity:vector(),syncStamp:r.u32()}
      }else if(name==='DestroyShipComponentMessage'){
        data={kind:'shipComponentDestruction',subject,lifetime,chassisSlot:r.int(),severity:r.float()}
      }else data={kind:'shipDestruction',subject,lifetime,severity:r.float()}
    }
    if(r.pos===r.packet.length)onGameEvent({order,recipient:actor,scene:guard().scene,...data})
  }
  function before(packet){
    order++
    if(!(onDelivery||onGameEvent)||!packet||packet.length<6)return
    const op=packet.readUInt32LE(2),{opcode,Reader}=client
    if(onGameEvent&&op===opcode('ChatSystemMessage')){
      const error=containerNotice(packet,client,actor)
      if(error)onGameEvent({kind:'containerError',recipient:actor,scene:guard().scene,order,
        key:error.key,target:error.target,lifetime:readObject(error.target)?.lifetime??null})
    }
    if(onGameEvent&&shipFrames.has(op))return shipEvent(packet,shipFrames.get(op))
    if(onGameEvent&&op===opcode('LifeDaySnow')&&packet.readUInt16LE()===2){
      if(packet.length<12||packet.readUInt16LE(6)!==packet.length-12)return
      const surface=packet.toString('utf8',8,packet.length-4),value=packet.readInt32LE(packet.length-4)
      const scene=guard().scene
      if(['tatooine','talus','corellia'].includes(surface)&&scene==='terrain/'+surface+'.trn'&&
        (value===0||value===1))onGameEvent({order,recipient:actor,scene,kind:'lifeDaySnow',surface,value})
      return
    }
    if(onGameEvent&&op===opcode('OpenedContainerMessage')&&packet.readUInt16LE()===2){
      const r=new Reader(packet)
      r.take(6)
      const sequence=r.int(),container=r.id(),slot=r.text()
      if(r.pos!==packet.length)return
      const target=readObject(container)
      onGameEvent({kind:'openedContainer',order,recipient:actor,scene:guard().scene,sequence,
        container,slot,lifetime:target?.lifetime??null,visible:target?visibleContents(container):null})
      return
    }
    if(onGameEvent&&op===opcode('UpdatePvpStatusMessage')&&packet.length===22&&packet.readUInt16LE()===4){
      const target=String(packet.readBigInt64LE(14))
      if(target===actor||visiblePeer(target)){
        const data=combatEvent(packet,actor)
        if(data?.kind==='pvp')onGameEvent({...data,order,recipient:actor,scene:guard().scene,
          lifetime:readObject(target)?.lifetime??null})
      }
      return
    }
    if(onGameEvent&&[opcode('PlayClientEffectObjectMessage'),opcode('PlayClientEffectObjectTransformMessage'),
      opcode('StopClientEffectObjectByLabelMessage')].includes(op)){
      const stop=op===opcode('StopClientEffectObjectByLabelMessage')
      const r=new Reader(packet)
      if(r.u16()!==(stop?4:5))return
      r.take(4)
      const data={kind:stop?'stopObjectEffect':'objectEffect'}
      if(!stop){
        data.effect=r.text()
        if(op===opcode('PlayClientEffectObjectMessage'))data.hardpoint=r.text()
        else{
          data.rotation=[r.float(),r.float(),r.float(),r.float()]
          data.position=[r.float(),r.float(),r.float()]
        }
      }
      const subject=r.id(),label=r.text()
      if(stop){
        const soft=r.byte()
        if(soft>1)return
        data.softTerminate=!!soft
      }
      if(r.pos===packet.length)onGameEvent({...data,subject,label,order,recipient:actor,scene:guard().scene,
        lifetime:readObject(subject)?.lifetime??null})
      return
    }
    if(onGameEvent&&op===opcode('PlayClientEffectLocMessage')&&packet.readUInt16LE()===9){
      const r=new Reader(packet)
      r.take(6)
      const effect=r.text(),planet=r.text(),position=[r.float(),r.float(),r.float()]
      const cell=r.id(),terrainDelta=r.float(),label=r.text()
      if(r.pos===packet.length)onGameEvent({kind:'locationEffect',order,recipient:actor,
        scene:guard().scene,effect,planet,position,cell,terrainDelta,label})
      return
    }
    if(onGameEvent&&op===opcode('CreateProjectileMessage')&&packet.length===27&&packet.readUInt16LE()===8){
      // PackedPosition encodes direction scaled by 7800, not velocity.
      const vector=i=>[0,2,4].map(offset=>packet.readInt16LE(i+offset)*8000/32767)
      onGameEvent({order,recipient:actor,scene:guard().scene,kind:'projectile',
        shortShipId:packet.readUInt16LE(6),weaponIndex:packet.readInt8(8),projectileIndex:packet.readInt8(9),
        targetedComponent:packet.readInt8(10),start:vector(11),scaledDirection:vector(17),syncStamp:packet.readUInt32LE(23)})
      return
    }
    const comm=op===opcode('CommPlayerMessage')
    if(onGameEvent&&op===opcode('ObjControllerMessage')&&packet.length>=28&&packet.readUInt16LE()===5){
      const flags=packet.readUInt32LE(6),code=packet.readUInt32LE(10)
      const subject=String(packet.readBigInt64LE(14))
      if(packet.readFloatLE(22)!==0)return
      let data
      if(code===1208&&flags===11&&subject===actor&&packet.length===30){
        data={kind:'questCompletionRequest',crc:packet.readUInt32LE(26)}
      }else if(code===244&&flags===11&&subject===actor){
        // Only addressed string references. Skip free text and source names.
        try{
          const r=new Reader(packet.subarray(26)),speaker=r.id(),target=r.id()
          if(target!==actor||speaker==='0')return
          r.take(2*r.u32())
          const chatFlags=r.u32(),volume=r.u16(),chatType=r.u16(),mood=r.u16(),language=r.byte()
          const bytes=r.take(2*r.u32())
          r.take(2*r.u32())
          if(r.pos!==r.packet.length)return
          const parts=unpackAddressed(client,bytes)
          const messages=parts?.filter(p=>p.message?.table&&p.message?.key)
            .map(({position,message})=>({position,...message}))
          if(!messages?.length)return
          data={kind:'addressedSpatial',subject:speaker,target,chatFlags,volume,chatType,mood,language,
            lifetime:speaker===actor?ownerLifetime():readObject(speaker)?.lifetime??null,messages}
        }catch{return}
      }else if(code===1013&&flags===11&&packet.length===50){
        const r=new Reader(packet.subarray(26))
        data={kind:'shipDamage',subject,attacker:r.id(),attackerPosition:[r.float(),r.float(),r.float()],damage:r.float()}
      }else if(code===1075&&flags===27&&packet.length===62){
        const r=new Reader(packet.subarray(26))
        data={kind:'shipHit',subject,upWorld:[r.float(),r.float(),r.float()],hitLocal:[r.float(),r.float(),r.float()],
          type:r.int(),integrity:r.float(),previousIntegrity:r.float()}
      }else if(code===242&&flags===27){
        const lifetime=subject===actor?ownerLifetime():visiblePeer(subject)&&readObject(subject)?.lifetime
        if(subject!==actor&&!lifetime)return
        if(packet.readUInt16LE(26)!==packet.length-28)return
        const action=packet.toString('utf8',28)
        if(!Buffer.from(action).equals(packet.subarray(28)))return
        data={kind:'animationAction',subject,lifetime,action}
      }else if(code===358&&flags===27&&packet.length===30){
        if(subject!==actor&&!visiblePeer(subject))return
        data={kind:'musicFlourish',subject,index:packet.readInt32LE(26)}
      }else if((code===1211||code===1212)&&packet.length>=30&&flags===11&&subject===actor){
        const r=new Reader(packet)
        r.take(26)
        const count=r.u32()
        if(count>Math.floor((packet.length-30)/(code===1211?4:8)))return
        const rows=Array.from({length:count},()=>code===1211?r.wide():r.id())
        if(r.pos!==packet.length)return
        data={kind:code===1211?'staticLootItemData':'showLootBox',rows}
      }else return
      onGameEvent({order,recipient:actor,scene:guard().scene,...data})
      return
    }
    if(comm?!onDelivery:op!==opcode('ChatSystemMessage'))return
    const r=new Reader(packet),n=r.u16()
    r.take(4)
    let data
    if(comm){
      if(n!==2)return
      const chronicles=r.byte()
      if(chronicles>1)return
      const taunter=r.id(),prose=Buffer.from(r.take(r.u32()*2))
      data={kind:'comm',chronicles:!!chronicles,taunter,prose,
        appearanceCRC:r.u32(),sound:r.text(),duration:r.float()}
    }else{
      if(n!==4)return
      const flags=r.byte()
      if(flags&1?!onDelivery:!onGameEvent)return
      const text=r.wide(),prose=Buffer.from(r.take(r.u32()*2))
      data={kind:flags&1?'broadcast':'system',flags,text,prose}
    }
    if(r.pos===packet.length)(data.kind==='system'?onGameEvent:onDelivery)({order,recipient:actor,scene:guard().scene,...data})
  }
  function observe(e){
    if(e?.type==='pageClose'){
      if(selection?.child===e.page)selection=null
      pages.delete(e.page)
      onPrompt?.({actor,order,page:e.page,closed:true})
    }
    if(e?.type!=='page')return
    const old=e.update?pages.get(e.page):null
    const state=e.unsupported||e.update&&(!old||old.data.template!==e.template)?null:
      client.buildPage(e,old?.state,x=>x)
    const view=state?.view.layout!=='unsupported'?state?.view??null:null
    const data={actor,order,page:e.page,template:e.template??null,owner:null,object:e.object??null,
      location:e.location??null,range:e.range??null,update:!!e.update,commands:e.commands??null,
      view,registry:view?registry(view):null}
    if(selection){
      const s=selection
      selection=null
      if(!e.update&&!pages.has(e.page)&&s.child===undefined&&data.registry?.options&&
        /^(Guild|City) Waypoint$/.test(view.title)&&
        data.registry.kind===s.registry&&view.prompt===s.label&&[actor,'0'].includes(data.object)&&
        !view.disabled&&s.session===guard().session){
        const expected=s.active?['Download','Travel for free']:['Download','Activate travel point']
        if(s.active&&view.rows.length===3)expected.push('Deactivate travel point')
        if(JSON.stringify(view.rows)===JSON.stringify(expected)){
          s.child=e.page
          selection=s
          data.origin={page:s.page,order:s.order,row:s.row,group:s.group,label:s.label}
        }
      }
    }
    pages.set(e.page,{data:structuredClone(data),state:view?state:null,session:data.registry?guard().session:null})
    onPrompt?.(structuredClone(data))
  }
  function readPrompts(){
    guard()
    return structuredClone([...pages.values()].map(p=>p.data).sort((a,b)=>a.order-b.order))
  }
  function waypointChoice(kind,page,revision,row,label){
    const session=guard().session,original=pages.get(page)
    check(session&&original?.session===session&&original.data.order===revision)
    const {data:{view,registry:source,object},state}=original
    check(source&&[actor,'0'].includes(object)&&!view.disabled&&Number.isInteger(row)&&
      row>=0&&row<view.rows.length&&view.rows[row]===label)
    const ok=view.buttons.filter(b=>b.role==='ok'&&!b.disabled)
    check(ok.length===1&&state.subscriptions[ok[0].event]?.props.includes('list.lstlist.selectedrow'))
    const previous=selection
    let next=null
    if(kind==='waypointOptions'){
      check(!source.options&&/^(Guild|City) Waypoints$/.test(view.title)&&ok[0].label==='Options'&&typeof label==='string'&&
        view.rows.filter(x=>x===label).length===1)
      const active=label.startsWith('[Travel] ')
      check(active||view.buttons.some(b=>b.role==='other'&&!b.disabled&&b.label==='Remove'))
      next={session,page,order:revision,row,label,active,group:source.group,registry:source.kind}
    }else{
      check(source.options&&previous?.child===page&&previous.session===session&&
        original.data.origin&&['OK','@ok'].includes(ok[0].label))
    }
    const result=client.pageValues(state,{event:ok[0].event,row})
    check(result.close)
    return submit({kind,actor,page,revision,row,label,registry:source.kind,
      group:next?.group??previous.group,origin:structuredClone(original.data.origin)},client.pageResponse(page,result.index,result.values),()=>{
      check(pages.get(page)===original&&previous===selection&&guard().session===session)
      selection=next
      pages.delete(page)
    })
  }
  function downloadWaypoint(page,revision,row){
    guard()
    const original=pages.get(page)
    check(original&&original.data.order===revision)
    const {data:{view,registry:source,object},state}=original
    check(source&&[actor,'0'].includes(object)&&!view.disabled&&Number.isInteger(row)&&row>=0&&row<view.rows.length)
    const ok=view.buttons.filter(b=>b.role==='ok'&&!b.disabled)
    check(ok.length===1&&(source.options?view.rows[row]==='Download'&&row===0&&
      ['OK','@ok'].includes(ok[0].label):ok[0].label==='Download'))
    check(state.subscriptions[ok[0].event]?.props.includes('list.lstlist.selectedrow'))
    const result=client.pageValues(state,{event:ok[0].event,row})
    check(result.close)
    return submit({kind:'downloadWaypoint',actor,page,revision,row,registry:source.kind,
      group:source.group,prompt:view.prompt,label:view.rows[row]},client.pageResponse(page,result.index,result.values),()=>{
      check(pages.get(page)===original)
      pages.delete(page)
    })
  }
  function bioLink(item){
    const [page]=pages.values()
    if(pages.size!==1||!page.state)return null
    const {view,object,range,commands,template,update}=page.data
    if(!Number.isInteger(page.data.page)||page.data.page<=0||commands?.length!==8||update||template!=='Script.messageBox'||view.disabled||view.layout!=='message'||
      view.prompt!=='@sui:bio_link_item_prompt'||view.title!=='@sui:bio_link_item_title'||
      !((object===item&&range===16)||(object==='0'&&range===0))||
      view.buttons.length!==2||!commands?.slice(0,2).every((c,i)=>c.code===5&&
        c.narrow.length===3&&c.narrow[0]===''&&c.narrow[1]===String.fromCharCode(9+i)&&
        c.narrow[2]==='handleEquipBioLinkSui'&&!c.wide.length))return null
    for(const [i,b] of view.buttons.entries()){
      if(b.disabled||b.role!==(i?'cancel':'ok')||b.label!==(i?'@no':'@yes'))return null
      const r=client.pageValues(page.state,{event:b.event})
      if(r.index!==i||!r.close||r.values.length)return null
    }
    return structuredClone(page.data)
  }
  function answerLink(offer,yes,recheck){
    const {page,item,order}=offer
    check(bioLink(item)?.order===order)
    return submit({...offer,kind:yes?'acceptBioLink':'declineBioLink',actor},
      client.pageResponse(page,yes?0:1,[]),()=>{
        check(bioLink(item)?.order===order)
        recheck()
        pages.delete(page)
      })
  }
  function guildPage(kind,page,revision,value,readGuild){
    guard()
    const original=pages.get(page),state=original?.state,view=state?.view
    check(view&&!view.disabled&&original.data.order===revision&&['0',actor].includes(original.data.object))
    const ok=view.buttons.filter(b=>b.role==='ok'&&!b.disabled)
    check(ok.length===1)
    const {event,label}=ok[0],guildId=readGuild()
    if(kind==='requestMembership'){
      check(view.layout==='message'&&label==='Request Membership'&&view.title===value&&
        view.prompt.startsWith(value+'\nFaction: ')&&view.prompt.includes('\nMembers: '))
    }else{
      check(kind==='saveGuildMessage'&&guildId>0&&view.input&&view.title==='@guild:menu_member_motd'&&
        view.prompt==='@guild:prompt_member_motd_message'&&['OK','@ok'].includes(label)&&
        acceptsText(page,revision,event)&&typeof value==='string')
    }
    const answer=client.pageValues(state,{event,value:view.input?value:''})
    check(answer.close&&(!view.input||answer.values.includes(value)))
    return submit({kind,actor,page,revision,guildId,title:view.title,prompt:view.prompt,value},
      client.pageResponse(page,answer.index,answer.values),()=>{
        check(pages.get(page)===original&&readGuild()===guildId)
        pages.delete(page)
      })
  }
  function answerItem(kind,offer,checkOwner){
    const {page,order}=offer,original=pages.get(page)
    check(original?.data.order===order)
    const {state}=original
    const cancel=kind==='cancelConversion',weapon=kind==='confirmConversion'
    const choices=state.view.buttons.filter(b=>b.role===(cancel?'cancel':'ok')&&!b.disabled)
    check(choices.length===1)
    const {event,label}=choices[0]
    if(cancel)check(state.subscriptions[event]?.type===10)
    else if(weapon)check(state.subscriptions[event]?.props.includes('txtinput.localtext'))
    else check(kind==='confirmCollection'&&label==='@yes')
    const response=client.pageValues(state,{event,value:weapon?'deconstruct':''})
    check(response.close&&response.values.includes('deconstruct')===weapon)
    return submit({kind,actor,...offer},client.pageResponse(page,response.index,response.values),()=>{
      check(pages.get(page)===original)
      checkOwner()
      pages.delete(page)
    })
  }
  function acceptsText(id,order,event){
    const page=pages.get(id)
    return page?.data.order===order&&page.state?.subscriptions[event]?.props.some(
      prop=>prop==='txtinput.localtext'||prop==='txtinput.text')
  }
  function listAnswer(page,event,row){
    const result=client.pageValues(pages.get(page).state,{event,row})
    check(result.close)
    return client.pageResponse(page,result.index,result.values)
  }
  function consume(page,order){
    check(pages.get(page)?.data.order===order)
    pages.delete(page)
  }
  function lockPage({kind,item,lifetime,sequence,after}){
    const list=kind==='lockAccessors',callback=list?'onLockAccessList':kind
    const matches=[...pages.values()].filter(({data:p})=>p.order>after&&
      p.commands?.some(c=>c.code===5&&c.narrow[2]===callback))
    if(matches.length!==1)return null
    const {data:p,state}=matches[0],v=state?.view
    const key='@spam:sid_sui_'+(list?'lock_accessors':kind==='lockAddPlayer'?'add_player':'remove_player')
    if(!v||p.update||v.disabled||v.title!==key+'_title'||v.prompt!==key+'_prompt')return null
    const buttons=v.buttons.filter(b=>b.role==='ok'&&!b.disabled)
    if(buttons.length!==1)return null
    const event=buttons[0].event,sub=state.subscriptions[event]
    if(sub?.type!==9||p.commands.filter(c=>c.code===5)[event]?.narrow[2]!==callback)return null
    const result={kind,item,lifetime,sequence,page:p.page,order:p.order,event}
    if(list){
      // The script associates the list with the player, not the box.
      if(!['0',actor].includes(p.object)||p.template.toLowerCase()!=='script.listbox'||
        !v.list||!sub.props.includes('list.lstlist.selectedrow'))return null
      return {...result,rows:[...v.rows]}
    }
    if(p.object!==item||p.template.toLowerCase()!=='script.inputbox'||!v.input||
      !sub.props.includes('txtinput.localtext'))return null
    return result
  }
  function lockName(offer,name,recheck){
    const {page,order,event}=offer,original=pages.get(page)
    const answer=client.pageValues(original.state,{event,value:name})
    check(answer.close&&answer.values.includes(name))
    return submit({...offer,kind:'submitLockName',operation:offer.kind,actor,name},
      client.pageResponse(page,answer.index,answer.values),()=>{
        check(pages.get(page)===original)
        recheck()
        consume(page,order)
      })
  }
  return {lockPage,lockName,before,consume,listAnswer,bioLink,answerLink,guildPage,observe,acceptsText,answerItem,order:()=>order,api:{readPrompts,downloadWaypoint,
    waypointOptions:(page,order,row,label)=>waypointChoice('waypointOptions',page,order,row,label),
    travelWaypoint:(page,order,row)=>waypointChoice('travelWaypoint',page,order,row,'Travel for free'),
    activateWaypoint:(page,order,row)=>waypointChoice('activateWaypoint',page,order,row,'Activate travel point'),
    deactivateWaypoint:(page,order,row)=>waypointChoice('deactivateWaypoint',page,order,row,'Deactivate travel point')}}
}
