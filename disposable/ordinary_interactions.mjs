// Stock menu numbers have multiple meanings. Match the server label as well.
import {radial} from './swg_test_studio/radial.mjs'
import {vendorQuery} from './ordinary_vendor.mjs'

const labels=new Map([[160,'@autostack:stack'],[159,'@autostack:unstack'],
  [111,'@autostack:unstack'],[120,'@sui:unstack']])
const named=['startDance','changeDance','startMusic','changeMusic','startBand',
  'changeBandMusic','startGroupDance','changeGroupDance']
const plain=['stopDance','stopMusic','pauseMusic','stopGroupDance','stopBand','stopListening','stopWatching']
const check=(ok,msg='Unavailable ordinary interaction')=>{if(!ok)throw Error(msg)}

export function interactions({actor,client,guard,sequence,objects,readItem,owned,send,
  submit,complete,commandPacket,valid,onObservation}){
  const values={cash:null,bank:null,group:null,inviter:null,performanceStart:null,performanceType:null}
  const readStatus=()=>{guard();return {...values}}
  let menu,question,unstack,menuSequence=0
  const emit=event=>onObservation?.(Object.freeze({actor,...event}))
  function visible(id){
    check(valid(id)&&id!==actor&&objects.get(id)?.ready)
    return objects.get(id)
  }
  function stackTarget(id){
    const bag=guard().inventory
    check(valid(bag)&&id!==bag&&id!==actor)
    const row=visible(id)
    owned(id,bag)
    check(row.parent===bag||row.arrangement===-1)
    return row
  }
  function stackMenu(item){
    const life=stackTarget(item)
    check(!question&&!unstack&&menuSequence<255)
    const n=++menuSequence
    menu=null
    return send({kind:'stackMenu',actor,item,sequence:n},client.menuRequest(actor,item,n),e=>{
      if(e?.type!=='menu'||e.sequence!==n||e.id!==item)return
      check(stackTarget(item)===life)
      const options=e.entries.filter(x=>labels.has(x.type)&&labels.get(x.type)===x.label&&
        (x.flags&2)&&radial(e.entries,x.type)==='enabled').map(({type})=>({
          type,action:type===160?'stack':'unstack'}))
      menu={item,life,n,options}
      complete({item,sequence:n,options:structuredClone(options)})
    },()=>check(stackTarget(item)===life))
  }
  function chooseStack(item,n,action){
    const choices=menu?.options.filter(x=>x.action===action)
    check(menu?.item===item&&menu.n===n&&choices?.length===1)
    const {type}=choices[0],life=menu.life
    const packet=Buffer.alloc(16)
    packet.writeUInt16LE(3)
    packet.writeUInt32LE(client.opcode('ObjectMenuSelectMessage::MESSAGE_TYPE'),2)
    packet.writeBigInt64LE(BigInt(item),6)
    packet.writeUInt16LE(type,14)
    return submit({kind:action,actor,item,sequence:n,type},packet,()=>{
      check(menu?.n===n&&stackTarget(item)===life)
      menu=null
      if(action==='unstack'&&type!==120)unstack={item,life}
    })
  }
  function quantityOffer(){
    guard()
    if(!question)return null
    const {item,page,state}=question
    return {item,page,associated:question.associated,maximumDigits:state.view.maximum,current:readItem(item)?.quantity??null}
  }
  function splitQuantity(item,page,count){
    check(question&&question.item===item&&question.page===page&&Number.isSafeInteger(count)&&
      count>0&&count<=2147483647)
    const prior=question,{state,life}=prior
    const ok=state.view.buttons.filter(b=>b.role==='ok'&&!b.disabled)
    check(ok.length===1)
    const value=String(count)
    const props=state.subscriptions[ok[0].event]?.props
    check(props?.some(k=>k==='txtinput.localtext'||k==='txtinput.text'))
    const response=client.pageValues(state,{event:ok[0].event,value})
    check(response.values.includes(value)&&response.close)
    return submit({kind:'splitQuantity',actor,item,page,count},
      client.pageResponse(page,response.index,response.values),()=>{
        check(prior===question&&stackTarget(item)===life)
        question=unstack=null
      })
  }
  function command(kind,target='0',params=''){
    const life=target==='0'?null:visible(target)
    const n=sequence()
    return send({kind,actor,target,params,sequence:n},
      commandPacket(actor,n,target,params,kind.toLowerCase(),client.opcode),e=>{
        if(e?.type==='result'&&e.kind==='say'&&e.sequence===n)
          complete({kind,sequence:n,result:e.result,detail:e.detail??null,wait:e.wait??null})
      },()=>{if(life)check(visible(target)===life)})
  }
  function join(inviter){
    check(valid(inviter)&&inviter!==actor&&values.inviter===inviter)
    const n=sequence()
    return send({kind:'join',actor,inviter,sequence:n},commandPacket(actor,n,'0','','join',client.opcode),
      e=>{
        if(e?.type==='result'&&e.kind==='say'&&e.sequence===n)
          complete({kind:'join',sequence:n,result:e.result,detail:e.detail??null,wait:e.wait??null})
      },()=>check(values.inviter===inviter))
  }
  function perform(kind,arg){
    if(named.includes(kind))check(typeof arg==='string'&&/^[A-Za-z0-9][A-Za-z0-9 _-]{0,63}$/.test(arg))
    else if(['flourish','bandFlourish'].includes(kind))check(Number.isInteger(arg)&&arg>=1&&arg<=9)
    else check(plain.includes(kind)&&arg===undefined)
    return command(kind,'0',String(arg??''))
  }
  function vendorInventory(vendor,filters={}){
    const life=visible(vendor),n=sequence()
    const query=vendorQuery(client,vendor,n,filters)
    return send({kind:'vendorInventory',actor,vendor,filters:query.filters,requestId:n},
      query.packet,(_e,_changes,_notice,packet)=>{
        check(visible(vendor)===life)
        const data=query.response(packet)
        if(data)complete(data)
      },()=>check(visible(vendor)===life))
  }
  function observe(packet,e){
    if(!e)return
    if(e.type==='details'&&e.id===actor){
      const changes={}
      for(const k of Object.keys(values))if(Object.hasOwn(e.fields,k)){
        values[k]=changes[k]=e.fields[k]
      }
      if(Object.keys(changes).length)emit({kind:'status',changes})
    }
    if(e.type==='chat'&&e.kind==='system'&&packet?.[6]===0&&packet.length>=11&&
        packet.readUInt32LE(2)===client.opcode('ChatSystemMessage')&&
        /^@[a-zA-Z0-9_/]+:[a-zA-Z0-9_]+$/.test(e.text)){
      emit({kind:'system',key:e.text})
      if(/^@autostack:(zero_size|number_format_wrong|too_big|bad_container|full_container|unknown_failure)$/.test(e.text))
        question=unstack=null
    }
    if(e.type==='menu'&&menu?.item===e.id)menu=null
    if(e.type==='object'||e.type==='parent'){
      if(menu?.item===e.id)menu=null
      if(unstack?.item===e.id)question=unstack=null
    }
    if(e.type==='pageClose'&&question?.page===e.page)question=unstack=null
    if(e.type==='page'&&unstack){
      if(!e.update&&question&&question.page!==e.page){
        question=unstack=null
        return
      }
      const {item,life}=unstack
      const prior=question?.page===e.page?question.state:null
      if(prior)question=null
      if((e.update&&!prior)||e.unsupported||!['0',item].includes(e.object))return
      const state=client.buildPage(e,prior,x=>x),v=state.view
      if(v.input&&!v.disabled&&v.prompt==='@autostack:stacksize'&&objects.get(item)===life){
        check(!question)
        question={item,page:e.page,state,life}
        emit({kind:'quantity',page:e.page,item,associated:e.object===item})
      }
    }
  }
  function dismissStack(){
    guard()
    menu=question=unstack=null
  }
  return {observe,api:{readStatus,dismissStack,stackMenu,stack:(id,n)=>chooseStack(id,n,'stack'),
    unstack:(id,n)=>chooseStack(id,n,'unstack'),quantityOffer,splitQuantity,vendorInventory,
    invite:id=>{visible(id);return command('invite',id)},join,perform,
    listen:id=>{visible(id);return command('listen',id)},watch:id=>{visible(id);return command('watch',id)}}}
}
