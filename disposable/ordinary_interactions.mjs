import {rankControls} from './ordinary_ranks.mjs'
// Stock menu numbers have multiple meanings. Match the server label as well.
import {timer} from './command_timer.mjs'
import {radial} from './swg_test_studio/radial.mjs'
import {vendorQuery,mapQuery} from './ordinary_vendor.mjs'

const labels=new Map([[160,'@autostack:stack'],[159,'@autostack:unstack'],
  [111,'@autostack:unstack'],[120,'@sui:unstack']])
const named=['startDance','changeDance','startMusic','changeMusic','startBand',
  'changeBandMusic','startGroupDance','changeGroupDance']
const plain=['stopDance','stopMusic','pauseMusic','stopGroupDance','stopBand','stopListening','stopWatching']
const check=(ok,msg='Unavailable ordinary interaction')=>{if(!ok)throw Error(msg)}

export function interactions({actor,client,assets,itemInfo,noTradeTable,performanceTable,readGrants,readInventory,handState,staticIdentity,guard,sequence,objects,readItem,owned,send,
  submit,complete,commandPacket,valid,onObservation,onCommandTimer,readObject,readQuest,pages,vendorAttributes}){
  const values={cash:null,bank:null,group:null,inviter:null,weapon:null,guildId:null,pvpFaction:null,pvpType:null,inCombat:null,lookAt:null,intendedTarget:null,performanceStart:null,performanceType:null}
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
  function objectMenu(item,questCrc){
    return requestMenu(item,questCrc)
  }
  function requestTokenMenu(item){
    const q=quote
    check(q&&q.prior.item===item&&q.prior.box.template==='object/tangible/container/vendor/shared_npc_only.iff')
    const ref={table:'container_name',key:'npc_only_buy_box_use1'}
    const label=new client.Strings(assets).lookup(ref)
    check(label&&label.trim()&&label.length<=256&&label.isWellFormed()&&!label.includes('\0'))
    return requestMenu(item,undefined,{q,label,ref})
  }
  let attachment
  function baitState(item,bait,condition){
    const pole=readItem(item),child=readItem(bait),held=handState().hold_r
    const p=readObject(item),b=readObject(bait),session=guard()
    check(session.session&&session.fishingIdle===true&&[2,3].includes(condition)&&
      p?.template==='object/tangible/fishing/shared_fishing_pole.iff'&&
      pole?.parent===actor&&held.length===1&&held[0]===item&&
      b?.template==='object/tangible/fishing/bait/shared_bait_synthetic.iff'&&
      child?.parent===item&&Number.isInteger(child.quantity)&&child.quantity>0&&
      [...objects.values()].filter(x=>x.parent===item).length===1)
    const meta=itemInfo?.(bait,child.template)
    check(meta?.lifetime===b.lifetime&&meta.baitCondition===condition&&
      meta.serverTemplate==='object/tangible/fishing/bait/bait_synthetic.iff')
    return {item,bait,condition,lifetime:p.lifetime,baitLifetime:b.lifetime,quantity:child.quantity,
      arrangement:pole.arrangement,baitArrangement:child.arrangement}
  }
  function requestBaitMenu(item,bait,condition){
    return requestMenu(item,undefined,undefined,baitState(item,bait,condition))
  }
  function requestMenu(item,questCrc,buy,bound){
    const life=visible(item)
    check(readObject(item)&&menuSequence<255)
    if(questCrc!==undefined)readQuest(questCrc)
    const session=guard().session,n=++menuSequence
    const bag=guard().inventory,bagLife=valid(bag)?readObject(bag)?.lifetime:null
    menu=null
    attachment=bound
    let packet=client.menuRequest(actor,item,n)
    function verify(){
      check(visible(item)===life&&readObject(item))
      if(bound)check(attachment===bound&&guard().session===session&&
        JSON.stringify(baitState(item,bound.bait,bound.condition))===JSON.stringify(bound))
      if(buy)check(quote===buy.q&&guard().session===quote.session&&
        JSON.stringify(stock(item,quote.prior.owner.id))===JSON.stringify(quote.prior))
    }
    const request={kind:'objectMenu',actor,item,sequence:n,questCrc}
    if(bound)Object.assign(request,{kind:'requestBaitMenu',...bound})
    if(buy){
      verify()
      const {label,ref,q}=buy
      Object.assign(request,{kind:'requestTokenMenu',label,ref,stock:structuredClone(q.prior)})
      // Preserve the stock controller, target, player, Examine entry and sequence.
      check(packet.length===56&&packet.readUInt32LE(42)===1&&packet.readUInt16LE(48)===7)
      const root=Buffer.alloc(9)
      root[0]=1
      root.writeUInt16LE(69,2)
      root[4]=3
      root.writeUInt32LE(label.length,5)
      packet.writeUInt32LE(2,42)
      packet[46]=2
      packet=Buffer.concat([packet.subarray(0,46),root,Buffer.from(label,'utf16le'),packet.subarray(46)])
    }
    return send(request,packet,e=>{
      if(e?.type!=='menu'||e.sequence!==n||e.id!==item)return
      verify()
      const target=readObject(item)
      check(target)
      const entries=e.entries.map(entry=>{
        const state=radial(e.entries,entry.type)
        const chain=[]
        if(state!=='invalid'){
          let node=entry
          while(node.parent){
            node=e.entries.find(x=>x.item===node.parent)
            chain.push({...node})
          }
        }
        return {...entry,chain,notify:!!(entry.flags&2),outOfRange:!!(entry.flags&4),enabled:state==='enabled'}
      })
      const offer={sequence:n,target,entries,quest:questCrc===undefined?null:readQuest(questCrc)}
      menu={item,n,life,offer,buy,bound,session,bag,bagLife,room:objects.get(target.cell?.id),building:objects.get(target.cell?.building)}
      complete(structuredClone(offer))
    },verify)
  }
  let conversion
  function weapon(item,life){
    check(stackTarget(item)===life&&life.arrangement===-1&&values.weapon!==item)
  }
  function collectionOffer(){
    guard()
    if(conversion?.kind!=='consumeCollection')return null
    const {item,life,n,order,page}=conversion
    const p=pages.api.readPrompts().find(x=>x.page===page)
    if(!p?.view||p.object!==item||p.order<=order||p.template?.toLowerCase()!=='script.messagebox'||
      p.view.layout!=='message'||p.view.disabled||visible(item)!==life)return null
    owned(item,guard().inventory)
    const {prompt,title}=p.view
    const quest=/^@collection:([a-zA-Z0-9_]+)_d$/.exec(prompt)
    if(!(title==='@collection:consume_item_title'&&
        ['@collection:consume_item_prompt','@collection:no_consume_item_prompt'].includes(prompt))&&
        !(quest&&title==='@collection:'+quest[1]+'_n'))return null
    return {item,lifetime:readObject(item)?.lifetime,page,order:p.order,sequence:n,prompt,title}
  }
  const conversions={convertWeapon:'@spam:weapon_to_schem',convertArmor:'@spam:armor_to_schem'}
  function conversionOffer(){
    guard()
    const label=conversions[conversion?.kind]
    if(!label)return null
    const {item,life,order}=conversion
    weapon(item,life)
    const matches=pages.api.readPrompts().filter(x=>x.view?.prompt===label+'_prompt')
    if(matches.length!==1)return null
    const p=matches[0]
    if(p.page!==conversion.page||p.order<=order||p.object!==item||p.template?.toLowerCase()!=='script.inputbox'||!p.view.input||
      p.view.disabled||p.view.title!==label+'_title')return null
    return {item,lifetime:readObject(item)?.lifetime,page:p.page,order:p.order,sequence:conversion.n,source:conversion.kind}
  }
  function answer(kind,item,page,order){
    const current=kind==='confirmCollection'?collectionOffer:conversionOffer
    const offer=current(),prior=conversion
    check(offer&&offer.item===item&&offer.page===page&&offer.order===order)
    check(offer.lifetime)
    return pages.answerItem(kind,offer,()=>{
      check(prior===conversion&&current()?.order===order&&readObject(item)?.lifetime===offer.lifetime)
      conversion=null
    })
  }
  // Only a contained public preview, never an arbitrary attributes target.
  let quote,quoteEpoch=0,reading
  function stock(item,seller){
    const preview=readObject(item),box=readObject(preview?.parent),owner=readObject(seller)
    check(preview&&owner&&seller!==actor&&valid(seller)&&valid(item)&&
      /^object\/tangible\/container\/vendor\/(shared_)?npc_only\.iff$/.test(box?.template))
    const inventory=box.parent===seller?null:readObject(box.parent)
    check(box.parent===seller||inventory?.parent===seller)
    return {item,preview,box,inventory,owner}
  }
  async function requestTokenQuote(item,seller){
    const session=guard().session
    check(session&&!quote&&!reading)
    const select=()=>{check(guard().session===session);return stock(item,seller)}
    const prior=select(),epoch=++quoteEpoch
    let result
    reading={item,count:0}
    try{result=await vendorAttributes(item,select)}
    finally{reading=null}
    if(result.status!=='observed')return result
    check(epoch===quoteEpoch&&JSON.stringify(prior)===JSON.stringify(select()))
    const costs=result.sample.rows.filter(([key])=>key==='@set_bonus:vendor_cost')
    if(costs.length!==1||!costs[0][1])return {...result,status:'unquoted'}
    const offer={...result,cost:costs[0][1]}
    quote={offer,session,prior,menuSequence}
    return structuredClone(offer)
  }
  function discardTokenQuote(){
    guard()
    quote=null
    quoteEpoch++
  }
  function confirmTokenPurchase(item,n,index,price){
    const old=menu,q=quote,entry=old?.offer.entries.find(x=>x.item===index)
    check(q&&q.prior.item===item&&old?.item===item&&old.n===n&&n>q.menuSequence&&
      entry?.type===69&&entry.notify&&entry.enabled&&!entry.parent)
    if(old.buy)check(old.buy.q===q&&index===1&&entry.label===old.buy.label)
    const {prefix,tokens,credits,creditSuffix}=structuredClone(price)
    check(typeof prefix==='string'&&!/\[\d+\]/.test(prefix)&&Array.isArray(tokens)&&
      Number.isSafeInteger(credits)&&credits>=0&&(!credits||typeof creditSuffix==='string'&&creditSuffix&&!/^[0-9]|[\r\n]/.test(creditSuffix)))
    if(!tokens.length){
      // Ignore only the stock leading justification escape during validation.
      // Equality and authorization below retain both original fragments.
      const justify='\\^001\n'
      const plain=prefix.startsWith(justify)?prefix.slice(justify.length):prefix
      check(old.buy&&credits>0&&credits<=2147483647&&prefix&&prefix.isWellFormed()&&
        creditSuffix.isWellFormed()&&creditSuffix.trim()&&!/[0-9+\-\\^\0]/.test(plain+creditSuffix))
    }
    let cost=prefix
    const keys=new Set(),labels=new Set()
    for(const {key,label,count} of tokens){
      check(typeof key==='string'&&/^[a-zA-Z0-9_]+$/.test(key)&&!keys.has(key)&&
        typeof label==='string'&&label&&!/[\r\n]/.test(label)&&!labels.has(label)&&
        Number.isSafeInteger(count)&&count>0)
      keys.add(key);labels.add(label)
      cost+='['+count+'] '+label+'\n'
    }
    if(credits)cost+=credits+creditSuffix
    check(cost===q.offer.cost)
    function current(){
      check(q===quote&&guard().session===q.session&&old===menu&&visible(item)===old.life&&
        JSON.stringify(stock(item,q.prior.owner.id))===JSON.stringify(q.prior))
    }
    current()
    return submit(structuredClone({kind:'confirmTokenPurchase',actor,item,sequence:n,entry,
      offer:q.offer,tokens,credits,...(tokens.length?{}:{prefix,creditSuffix}),wallet:readStatus()}),selectPacket(item,entry.type),()=>{
        current()
        menu=quote=null
      })
  }
  function discardSyntheticBait(item,n,index,bait,condition){
    const old=menu,bound=old?.bound,entry=old?.offer?.entries.find(x=>x.item===index)
    check(bound&&bound.bait===bait&&bound.condition===condition&&old.item===item&&old.n===n&&
      entry?.enabled&&entry.notify&&entry.chain.length===1&&entry.chain[0].type===112&&
      entry.chain[0].label==='@fishing:mnu_start_fishing'&&entry.type===(condition===2?114:115)&&
      entry.label==='@fishing:mnu_discard_'+(condition===2?'worn':'shredded')+'_synthetic_bait'&&
      old.offer.entries.filter(x=>x.parent===entry.parent&&[114,115].includes(x.type)).length===1)
    function verify(){
      check(old===menu&&bound===attachment&&old.session===guard().session&&
        JSON.stringify(baitState(item,bait,condition))===JSON.stringify(bound))
    }
    verify()
    return submit({kind:'discardSyntheticBait',actor,...bound,sequence:n,index,type:entry.type,label:entry.label},
      selectPacket(item,entry.type),()=>{verify();menu=attachment=null})
  }
  function chooseReward(item,n,index,lifetime,key){
    const old=menu,entry=old?.offer?.entries.find(x=>x.item===index)
    check(old?.item===item&&old.session&&old.n===n&&old.offer.target.lifetime===lifetime&&
      entry?.enabled&&entry.notify&&!entry.parent&&[111,112,113].includes(entry.type)&&
      typeof key==='string'&&/^[a-zA-Z0-9_]+$/.test(key)&&entry.label==='@static_item_n:'+key&&
      old.offer.entries.filter(x=>x.label===entry.label).length===1)
    const bag=guard().inventory,inventoryLife=readObject(bag)?.lifetime
    function verify(){
      const meta=itemInfo?.(item,old.life.template)
      check(menu===old&&old.session===guard().session&&inventoryLife&&old.bag===bag&&old.bagLife===inventoryLife&&readInventory()?.id===bag&&
        guard().inventory===bag&&readObject(bag)?.lifetime===inventoryLife&&
        stackTarget(item)===old.life&&readObject(item)?.lifetime===lifetime&&
        meta?.lifetime===lifetime&&meta.rewardChoices?.[entry.type]===key)
      let parent=old.life.parent
      while(parent!==bag){check(parent!==actor);parent=visible(parent).parent}
    }
    verify()
    return submit({kind:'chooseReward',actor,item,lifetime,inventory:bag,inventoryLife,sequence:n,index,
      type:entry.type,label:entry.label,key},selectPacket(item,entry.type),()=>{verify();menu=null})
  }
  function companionMenu(kind,item,n,index){
    const old=menu,entry=old?.offer.entries.find(x=>x.item===index)
    const label=kind==='storeCompanion'?'menu_store':'menu_call'
    check(old?.item===item&&old.n===n&&entry?.enabled&&entry.notify&&!entry.parent&&
      entry.type===45&&entry.label==='@pet/pet_menu:'+label)
    function current(){
      check(menu===old&&visible(item)===old.life&&
        JSON.stringify(readObject(item))===JSON.stringify(old.offer.target))
      owned(item,guard().inventory)
    }
    current()
    return submit(structuredClone({kind,actor,item,sequence:n,entry,target:old.offer.target}),
      selectPacket(item,entry.type),()=>{current();menu=null})
  }
  let lock
  function privateBox(item,lifetime,owner){
    const row=visible(item),meta=itemInfo?.(item,row.template)
    check(guard().session&&readObject(item)?.lifetime===lifetime&&meta?.container===true&&
      meta.privateContainer===true&&meta.lifetime===lifetime&&valid(meta.lockOwner)&&
      (owner?meta.lockOwner===actor:meta.lockOwner!==actor))
    return meta.lockOwner
  }
  function lockMenu(kind,item,n,index,lifetime){
    const old=menu,entry=old?.offer.entries.find(x=>x.item===index)
    const [type,label]=kind==='lockAddPlayer'?[113,'add_player']:
      kind==='lockRemovePlayer'?[114,'remove_player']:[117,'view_access_list']
    check(old?.item===item&&old.n===n&&entry?.enabled&&entry.notify&&entry.type===type&&
      entry.label==='@spam:sid_menu_lock_'+label&&entry.chain.length===1&&
      entry.chain[0].type===111&&entry.chain[0].label==='@spam:sid_lock_menu')
    const verify=()=>{
      check(menu===old&&visible(item)===old.life&&old.session===guard().session&&
        old.offer.target.lifetime===lifetime&&!lock)
      privateBox(item,lifetime,true)
      check(!pages.api.readPrompts().some(p=>p.commands?.some(c=>c.code===5&&
        ['lockAddPlayer','lockRemovePlayer','onLockAccessList'].includes(c.narrow[2]))))
    }
    verify()
    return submit({kind,item,actor,lifetime,sequence:n,index},selectPacket(item,type),()=>{
      verify()
      lock={kind,item,lifetime,sequence:n,session:old.session,after:pages.order()}
      menu=null
    })
  }
  function readLockPage(){
    if(!lock)return null
    const {kind,item,lifetime,sequence,session,after}=lock
    check(guard().session===session)
    privateBox(item,lifetime,true)
    const result=pages.lockPage({kind,item,lifetime,sequence,after})
    if(result){
      if(lock.page!==undefined&&lock.page!==result.page)return null
      lock.page=result.page
    }
    return result
  }
  function submitLockName(page,order,name){
    const prior=lock,offer=readLockPage()
    check(offer&&offer.page===page&&offer.order===order&&offer.kind!=='lockAccessors'&&
      typeof name==='string'&&/^[A-Za-z]+(?:['-][A-Za-z]+)*$/.test(name))
    return pages.lockName(offer,name,()=>{
      check(lock===prior&&readLockPage()?.order===order)
      lock=null
    })
  }
  function acknowledgeLockAccessors({item,lifetime,sequence,page,order},row){
    const prior=lock
    function current(){
      const offer=readLockPage()
      check(lock===prior&&offer?.kind==='lockAccessors'&&offer.item===item&&
        offer.lifetime===lifetime&&offer.sequence===sequence&&offer.page===page&&
        offer.order===order&&Number.isInteger(row)&&row>=0&&row<offer.rows.length)
      return offer
    }
    const offer=current()
    const result=submit({kind:'acknowledgeLockAccessors',actor,item,lifetime,sequence,page,order,
      row,label:offer.rows[row]},pages.listAnswer(page,offer.event,row),current)
    // A synchronous inbound close may already have retired this interaction.
    if(lock===prior){
      current()
      pages.consume(page,order)
      lock=null
    }
    return result
  }
  function openPrivateContainer(item,lifetime){
    const owner=privateBox(item,lifetime,false),session=guard().session,n=sequence()
    check(n<=2147483647)
    return {...submit({kind:'openPrivateContainer',actor,item,lifetime,owner,sequence:n},
      commandPacket(actor,n,item,n+' ','opencontainer',client.opcode),()=>{
        check(guard().session===session&&privateBox(item,lifetime,false)===owner)
      }),sequence:n}
  }
  const ranks=rankControls({actor,guard,readGuild:()=>values.guildId,pages,submit,client})
  function guildMenu(kind,item,n,index){
    const old=menu,entry=old?.offer.entries.find(x=>x.item===index)
    const guildId=values.guildId
    check(guildId>0&&old?.item===item&&old.n===n&&entry?.enabled&&entry.notify&&
      entry.chain.length===1&&entry.chain[0].type===276&&entry.chain[0].label==='@guild:menu_guild_management')
    if(kind==='rankSummary'||kind==='rankList'){
      check(guard().session&&(kind==='rankSummary'?entry.type===127&&entry.label==='@guild:menu_rank_summary':
        entry.type===126&&entry.label==='@guild:menu_rank_list'))
    }else check(kind==='permissionList'?entry.type===128&&entry.label==='@guild:menu_permission_list':
      entry.type===135&&entry.label==='@guild:menu_member_motd')
    function current(){
      check(menu===old&&visible(item)===old.life&&guildId===values.guildId&&
        JSON.stringify(readObject(item))===JSON.stringify(old.offer.target))
    }
    current()
    return submit(structuredClone({kind,actor,guildId,item,sequence:n,entry,target:old.offer.target}),
      selectPacket(item,entry.type),()=>{
        current()
        if(kind==='rankSummary'||kind==='rankList')ranks.opened(kind,guildId)
        menu=null
      })
  }
  // Matching no_trade_removable.tab is an eligibility list, not live restriction state.
  const removable=new Map()
  if(noTradeTable!==undefined){
    check(typeof noTradeTable==='string')
    const [header,types,...rows]=noTradeTable.trimEnd().split(/\r?\n/)
    check(header.split('\t')[0]==='Object Template'&&header.split('\t')[1]==='legacyOnly'&&
      types?.split('\t')[1]==='i[0]')
    for(const row of rows){
      const [key,legacy]=row.split('\t')
      check(/^[a-zA-Z0-9_./-]+$/.test(key)&&!key.includes('..')&&!removable.has(key)&&['0','1'].includes(legacy))
      removable.set(key,legacy==='1')
    }
  }
  function noTradeEligibility(item,lifetime){
    const s=guard(),target=readObject(item),life=visible(item),meta=itemInfo?.(item,life.template)
    check(s.session&&target&&target.lifetime===lifetime&&life.arrangement===-1)
    const parent=readObject(life.parent)
    const pad=parent?.parent===actor&&parent.template==='object/tangible/datapad/shared_character_datapad.iff'
    if(!pad){
      stackTarget(item)
      let id=life.parent
      while(id!==s.inventory){
        check(id!==actor)
        id=visible(id).parent
      }
      check(meta?.tangible===true)
      if(meta.decorative===true)return {source:'decorative',parent:life.parent}
    }
    const identity=staticIdentity(life)
    let key=identity?.key
    if(!identity){
      key=meta?.serverTemplate
      check(typeof key==='string'&&removable.has(key)&&typeof target.template==='string'&&
        key.startsWith(pad?'object/intangible/':'object/tangible/')&&
        meta.sharedTemplate===target.template&&target.template.startsWith(pad?'object/intangible/':'object/tangible/'))
    }
    check(removable.has(key))
    return {source:'no_trade_removable',key,legacyOnly:removable.get(key),
      revision:key===identity?.key?identity.revision:null,parent:life.parent,parentLifetime:parent?.lifetime??null,
      containment:pad?'datapad':'inventory'}
  }
  function removeNoTrade(item,n,index,lifetime){
    const old=menu,entry=old?.offer.entries.find(x=>x.item===index)
    check(old?.item===item&&old.n===n&&old.session&&entry?.enabled&&entry.notify&&
      !entry.parent&&entry.type===157&&entry.label==='@ui_radial:no_trade_removable')
    const target=old.offer.target,eligibility=noTradeEligibility(item,lifetime)
    function verify(){
      check(old===menu&&guard().session===old.session&&visible(item)===old.life&&
        JSON.stringify(noTradeEligibility(item,lifetime))===JSON.stringify(eligibility)&&
        JSON.stringify(readObject(item))===JSON.stringify(target))
    }
    verify()
    return submit(structuredClone({kind:'removeNoTrade',actor,item,sequence:n,entry,target,eligibility}),
      selectPacket(item,entry.type),()=>{verify();menu=null})
  }
  function dummyMenu(kind,item,n,index,cell){
    const old=menu,entry=old?.offer.entries.find(x=>x.item===index)
    check(old?.item===item&&old.n===n&&entry?.enabled&&entry.notify&&!entry.parent&&entry.type===111)
    check(kind==='placeController'?/^@target_dummy:menu_place_[a-zA-Z0-9_]+$/.test(entry.label):
      entry.label==='@target_dummy:menu_report_combat_data')
    const target=old.offer.target,room=readObject(cell)
    function verify(){
      check(valid(cell)&&room&&old.room===objects.get(cell)&&old.building===objects.get(target.cell?.building)&&target.cell?.id===cell&&target.location.cell?.id===cell&&
        target.cell.building&&target.cell.building===target.location.cell.building&&
        old===menu&&visible(item)===old.life&&readObject(cell)?.lifetime===room.lifetime&&
        JSON.stringify(readObject(item))===JSON.stringify(target))
    }
    verify()
    return submit(structuredClone({kind,actor,item,sequence:n,entry,target,cell,cellLifetime:room.lifetime}),
      selectPacket(item,entry.type),()=>{verify();menu=null})
  }
  function chooseUse(kind,item,n,index){
    const old=menu,offer=old?.offer,label=conversions[kind]
    check(offer&&old.item===item&&old.n===n)
    const entry=offer.entries.find(x=>x.item===index)
    check(entry?.notify&&entry.enabled)
    if(label){
      check(!conversion&&entry.type===115&&!entry.parent&&entry.label===label)
      weapon(item,old.life)
    }else if(kind==='consumeCollection'){
      check(!conversion&&entry.type===113&&!entry.parent&&entry.label==='@collection:consume_item')
    }else if(kind==='addRelic')check(entry.type===121&&!entry.parent&&entry.label==='@saga_system:relic_consume')
    else check(entry.type===21)
    const schematic=['@loot_schematic:learn_schematic','@loot_schematic:use_schematic'].includes(entry.label)
    check(schematic===(kind==='learnSchematic'))
    function confirm(){
      check(old===menu&&visible(item)===old.life)
      if(kind==='consumeCollection')check(!conversion)
      if(label){
        weapon(item,old.life)
        check(!conversion&&!pages.api.readPrompts().some(x=>x.view?.prompt===label+'_prompt'))
      }
      const target=readObject(item)
      check(target&&JSON.stringify(target)===JSON.stringify(offer.target))
      if(offer.quest)check(JSON.stringify(readQuest(offer.quest.key))===JSON.stringify(offer.quest))
      if(kind!=='useObject'||target.parent!=='0'&&!target.cell)owned(item,guard().inventory)
      else check(Number.isFinite(target.range)&&target.range<=6)
    }
    confirm()
    return submit(structuredClone({kind,actor,item,sequence:n,entry,target:offer.target,quest:offer.quest}),
      selectPacket(item,entry.type),()=>{
        confirm()
        menu=null
        if(label||kind==='consumeCollection')conversion={kind,item,n,life:old.life,order:pages.order()}
      })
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
  function selectPacket(item,type){
    const packet=Buffer.alloc(16)
    packet.writeUInt16LE(3)
    packet.writeUInt32LE(client.opcode('ObjectMenuSelectMessage::MESSAGE_TYPE'),2)
    packet.writeBigInt64LE(BigInt(item),6)
    packet.writeUInt16LE(type,14)
    return packet
  }
  function chooseStack(item,n,action){
    const choices=menu?.options?.filter(x=>x.action===action)
    check(menu?.item===item&&menu.n===n&&choices?.length===1)
    const {type}=choices[0],life=menu.life
    const packet=selectPacket(item,type)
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
  function command(kind,target='0',params='',revalidate){
    const life=target==='0'?null:visible(target)
    const n=sequence()
    return send({kind,actor,target,params,sequence:n},
      commandPacket(actor,n,target,params,kind.toLowerCase(),client.opcode),e=>{
        if(e?.type==='result'&&e.kind==='say'&&e.sequence===n)
          complete({kind,sequence:n,result:e.result,detail:e.detail??null,wait:e.wait??null})
      },()=>{if(life)check(visible(target)===life);revalidate?.()})
  }
  // A group-only update may arrive before or after the queue result.
  // The server uses zero sequence and CRC for that independent event.
  const packupGroup='city_house_packup'
  let packup
  function remoteCityHousePackup(...args){
    check(args.length===0)
    return noTarget('remoteCityHousePackup')
  }
  function noTarget(kind,...args){
    check(!args.length)
    const n=sequence(),name=kind.toLowerCase()
    const crc=client.opcode(name),request={kind,actor,sequence:n,crc}
    return send(request,commandPacket(actor,n,'0','',name,client.opcode),(_e,_c,_notice,packet)=>{
      if(!ownerFrame(packet,279)||packet.length<30||packet.readUInt32LE(26)!==n)return
      check(packet.length===42)
      const r=new client.Reader(packet)
      r.take(30)
      const wait=r.float(),result=r.int(),detail=r.int()
      check(wait>=0)
      complete({...request,wait,result,detail})
    },()=>{if(kind==='remoteCityHousePackup')packup=request})
  }
  function ownerFrame(packet,code){
    return packet?.length>=26&&packet.readUInt16LE()===5&&
      packet.readUInt32LE(2)===client.opcode('ObjControllerMessage')&&
      packet.readUInt32LE(6)===11&&packet.readUInt32LE(10)===code&&
      String(packet.readBigInt64LE(14))===actor&&packet.readFloatLE(22)===0
  }
  function observePackup(packet){
    if(!packup||!onObservation||!ownerFrame(packet,1096)||packet.length<35)return
    const seq=packet.readUInt32LE(27),crc=packet.readUInt32LE(31)
    const matched=seq===packup.sequence&&crc===packup.crc
    if(!matched&&(seq!==0||crc!==0))return
    const r=new client.Reader(packet)
    r.take(26)
    const data=timer(r,client.opcode,{group:packupGroup,group2:packupGroup})
    if(!matched&&![data.values.cooldown,data.values.cooldown2].some(x=>x?.name===packupGroup))return
    guard()
    emit({kind:'commandTimer',...data,matched})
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
  function bandDanceFlourish(index,dance){
    check(Number.isInteger(index)&&index>=1&&index<=9&&typeof dance==='string'&&
      /^[a-z0-9_]+$/.test(dance)&&typeof performanceTable==='string')
    const [header,,...rows]=performanceTable.split(/\r?\n/)
    const columns=header.split('\t')
    check(columns[0]==='performanceName'&&columns[1]==='instrumentAudioId'&&
      columns[4]==='requiredDance'&&columns[8]==='type')
    const matches=rows.map(r=>r.split('\t')).filter(r=>r[0]===dance&&r[1]==='0'&&r[8]==='dance')
    check(matches.length===1&&matches[0][4]==='startDance+'+dance)
    const session=guard().session,revision=readGrants().commandRevision
    function verify(){
      const grants=readGrants()
      check(session&&guard().session===session&&revision===grants.commandRevision&&
        Object.entries(grants.commands??{}).some(([key,n])=>key.toLowerCase()==='bandflourish+'+index&&n>0))
    }
    verify()
    return command('bandFlourish','0',index+' '+dance,verify)
  }
  function perform(kind,arg){
    if(kind==='groupdance'){
      const session=guard().session
      check(arguments.length===1&&session)
      return command(kind,'0','',()=>check(guard().session===session))
    }
    if(named.includes(kind))check(typeof arg==='string'&&/^[A-Za-z0-9][A-Za-z0-9 _-]{0,63}$/.test(arg))
    else if(['flourish','bandFlourish'].includes(kind))check(Number.isInteger(arg)&&arg>=1&&arg<=9)
    else check(plain.includes(kind)&&arg===undefined)
    return command(kind,'0',String(arg??''))
  }
  let listing
  const purchases=new WeakMap()
  function vendorInventory(vendor,filters={}){
    const life=visible(vendor),n=sequence()
    const query=vendorQuery(client,vendor,n,filters)
    const request={kind:'vendorInventory',actor,vendor,filters:query.filters,requestId:n}
    return send(request,
      query.packet,(_e,_changes,_notice,packet)=>{
        check(visible(vendor)===life)
        const data=query.response(packet)
        if(data){
          listing=data.filters.list==='selling'?{life,data:structuredClone(data)}:null
          complete(data)
        }
      },()=>{check(visible(vendor)===life);listing=null})
  }
  function tradeMessage(offer,kind,recheck){
    const buy=kind==='purchaseListing',life=visible(offer.vendor)
    const name=buy?'BidAuction':'RetrieveAuctionItem'
    const packet=Buffer.alloc(22)
    packet.writeUInt16LE(buy?4:3)
    packet.writeUInt32LE(client.opcode(name+'Message'),2)
    packet.writeBigInt64LE(BigInt(offer.row.id),6)
    if(buy){
      packet.writeInt32LE(offer.price,14)
      packet.writeInt32LE(offer.price,18)
    }else packet.writeBigInt64LE(BigInt(offer.vendor),14)
    const before=readStatus()
    return send({actor,kind,...structuredClone(offer),before:{...before}},packet,(_e,_c,_n,p)=>{
      if(!p||p.length<14||p.readUInt32LE(2)!==client.opcode(name+'ResponseMessage')||
        String(p.readBigInt64LE(6))!==offer.row.id)return
      check(p.readUInt16LE()===3&&p.length===18)
      const result=p.readInt32LE(14)
      const receipt={actor,kind,...structuredClone(offer),result,before,atReply:readStatus()}
      if(buy&&result===0&&objects.get(offer.vendor)===life)purchases.set(receipt,{offer,life})
      complete(receipt)
    },recheck)
  }
  function purchaseListing(vendor,requestId,item,price,currency){
    const selected=listing
    check(selected&&selected.data.vendor===vendor&&selected.data.requestId===requestId&&valid(item))
    const rows=selected.data.rows.filter(x=>x.id===item)
    check(rows.length===1)
    const [row]=rows
    check(valid(row.owner)&&row.owner!==actor&&row.timer>0&&(row.flags&2048)&&row.buyNow>0&&
      price===row.highBid&&price>=row.buyNow&&currency==='credits')
    const confirm=()=>check(listing===selected&&visible(vendor)===selected.life)
    confirm()
    return tradeMessage({vendor,requestId,row,price,currency},'purchaseListing',()=>{
      confirm()
      listing=null
    })
  }
  function retrieveListing(receipt){
    const prior=purchases.get(receipt)
    check(prior&&visible(prior.offer.vendor)===prior.life)
    return tradeMessage(prior.offer,'retrieveListing',()=>{
      check(purchases.get(receipt)===prior&&visible(prior.offer.vendor)===prior.life)
      purchases.delete(receipt)
    })
  }
  let registration,category
  function vendorMenu(vendor){
    const life=visible(vendor)
    check(menuSequence<255&&!registration&&!unstack&&!question)
    const n=++menuSequence
    menu=null
    return send({kind:'vendorMenu',actor,vendor,sequence:n},client.menuRequest(actor,vendor,n),e=>{
      if(e?.type!=='menu'||e.sequence!==n||e.id!==vendor)return
      const entry=e.entries.find(x=>x.type===113)
      const parent=e.entries.find(x=>x.item===entry?.parent)
      const register=Boolean(entry?.label==='@player_structure:register_vendor'&&
        (entry.flags&2)&&parent?.type===111&&parent.parent===0&&
        parent.label==='@player_structure:vendor_control'&&radial(e.entries,113)==='enabled')
      if(register)menu={item:vendor,life,n,register}
      complete({vendor,sequence:n,register,label:entry?.label??null,parent:parent?.label??null})
    },()=>check(visible(vendor)===life))
  }
  function registerVendor(vendor,n){
    const prior=menu
    check(prior?.register&&prior.item===vendor&&prior.n===n)
    return submit({kind:'registerVendor',actor,vendor,sequence:n},selectPacket(vendor,113),()=>{
      check(menu===prior&&visible(vendor)===prior.life)
      registration=prior
      menu=null
    })
  }
  function vendorCategories(){
    guard()
    if(!category)return null
    return {vendor:registration.item,page:category.page,rows:[...category.state.view.rows]}
  }
  function selectVendorCategory(vendor,page,row,label){
    const prior=category
    check(prior&&registration.item===vendor&&prior.page===page&&Number.isInteger(row)&&
      row>=0&&row<prior.state.view.rows.length&&prior.state.view.rows[row]===label)
    const {state}=prior
    const ok=state.view.buttons.filter(b=>b.role==='ok'&&!b.disabled)
    check(ok.length===1&&state.subscriptions[ok[0].event].props.includes('list.lstlist.selectedrow'))
    const result=client.pageValues(state,{event:ok[0].event,row})
    check(result.close)
    return submit({kind:'selectVendorCategory',actor,vendor,page,row,label},
      client.pageResponse(page,result.index,result.values),()=>{
        check(category===prior&&visible(vendor)===registration.life)
        registration=category=null
      })
  }
  function planetMap(){
    const q=mapQuery(client,guard().scene)
    return send({kind:'planetMap',actor,planet:q.planet},q.packet,(_e,_c,_n,packet)=>{
      const result=q.response(packet)
      if(result)complete(result)
    })
  }
  function observe(packet,e){
    if(attachment&&e&&(['object','parent'].includes(e.type)&&
      ([attachment.item,attachment.bait].includes(e.id)||e.parent===attachment.item)||
      e.type==='details'&&e.id===attachment.bait&&Object.hasOwn(e.fields,'count')))attachment=null
    if(lock&&e?.type==='pageClose'&&lock.page===e.page)lock=null
    if(lock&&e?.type==='page'&&!e.update&&e.commands?.some(c=>c.code===5&&
      c.narrow[2]===(lock.kind==='lockAccessors'?'onLockAccessList':lock.kind))){
      lock.page=lock.page===undefined||lock.page===e.page?e.page:null
    }
    if(reading&&e?.type==='attributes'&&e.id===reading.item&&++reading.count>1)quoteEpoch++
    if(quote&&[quote.prior.item,quote.prior.owner.id,quote.prior.box.id,quote.prior.inventory?.id].includes(e?.id)&&
      (['parent','object'].includes(e?.type)||e?.type==='attributes'&&e.id===quote.prior.item))quote=null
    if(onCommandTimer&&ownerFrame(packet,1096)){
      guard()
      const r=new client.Reader(packet)
      r.take(26)
      onCommandTimer({actor,...timer(r,client.opcode,{})})
    }
    observePackup(packet)
    if(onObservation&&packet?.length>=14&&packet.readUInt32LE(2)===client.opcode('GuildResponseMessage')&&
       String(packet.readBigInt64LE(6))===actor){
      guard()
      const r=new client.Reader(packet)
      check(r.u16()===4)
      r.take(12)
      const guildName=r.text(),memberTitle=r.text()
      check(r.pos===packet.length)
      emit({kind:'guildResponse',guildName,memberTitle})
    }
    if(packet?.length>=6&&packet.readUInt32LE(2)===client.opcode('EnterTicketPurchaseModeMessage')){
      const r=new client.Reader(packet)
      check(r.u16()===4)
      r.take(4)
      const planet=r.text(),point=r.text(),instant=r.byte()
      check(instant<2&&r.pos===packet.length)
      emit({kind:'ticketPurchaseMode',planet,point,instant:!!instant})
    }
    if(!e)return
    if(listing?.data.vendor===e.id&&['object','parent','motion','transform'].includes(e.type))listing=null
    if(registration){
      const item=registration.item
      if((e.id===item&&['object','parent','menu'].includes(e.type))||
         (e.type==='pageClose'&&category?.page===e.page))registration=category=null
      else if(e.type==='page'&&(!e.update||category?.page===e.page)){
        const prior=category
        category=null
        if(!e.unsupported&&(!prior||e.update)&&[item,'0'].includes(e.object)){
          const state=client.buildPage(e,prior?.state,x=>x),v=state.view
          if(v.layout==='list'&&v.list&&!v.disabled&&v.rows.length&&
             v.title==='@player_structure:vendor_mapcat_t'&&v.prompt==='@player_structure:vendor_mapcat_d'&&
             v.rows.every(x=>/^@player_structure:subcat_[a-zA-Z0-9_]+$/.test(x))){
            category={page:e.page,state}
            emit({kind:'vendorCategories',...vendorCategories()})
          }
        }
        if(!category)registration=null
      }
    }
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
    if(conversion){
      if(e.type==='page'&&!e.update){
        if(conversion.page!==undefined)conversion=null
        else conversion.page=e.page
      }
      if(conversion&&((e.type==='pageClose'&&conversion.page===e.page)||
        (['object','parent'].includes(e.type)&&conversion.item===e.id)||conversions[conversion.kind]&&values.weapon===conversion.item))
        conversion=null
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
  return {observe,api:{readStatus,conversionOffer,collectionOffer,
    requestTokenMenu,requestTokenQuote,discardTokenQuote,confirmTokenPurchase,
    storeCompanion:(...args)=>companionMenu('storeCompanion',...args),
    recallCompanion:(...args)=>companionMenu('recallCompanion',...args),
    ...ranks.api,
    rankSummary:(...args)=>guildMenu('rankSummary',...args),
    rankList:(...args)=>guildMenu('rankList',...args),
    permissionList:(...args)=>guildMenu('permissionList',...args),
    editGuildMessage:(...args)=>guildMenu('editGuildMessage',...args),
    requestMembership:(page,order,title)=>pages.guildPage('requestMembership',page,order,title,()=>values.guildId),
    saveGuildMessage:(page,order,text)=>pages.guildPage('saveGuildMessage',page,order,text,()=>values.guildId),
    confirmConversion:(item,page,order)=>answer('confirmConversion',item,page,order),
    cancelConversion:(item,page,order)=>answer('cancelConversion',item,page,order),
    consumeCollection:(id,n,index)=>chooseUse('consumeCollection',id,n,index),
    confirmCollection:(item,page,order)=>answer('confirmCollection',item,page,order),
    chooseReward,requestBaitMenu,discardSyntheticBait,noTradeEligibility,removeNoTrade,
    placeController:(...args)=>dummyMenu('placeController',...args),
    reportCombatData:(...args)=>dummyMenu('reportCombatData',...args),
    convertArmor:(...args)=>chooseUse('convertArmor',...args),
    convertWeapon:(id,n,index)=>chooseUse('convertWeapon',id,n,index),
    dismissStack,stackMenu,stack:(id,n)=>chooseStack(id,n,'stack'),
    unstack:(id,n)=>chooseStack(id,n,'unstack'),quantityOffer,splitQuantity,vendorInventory,purchaseListing,retrieveListing,
    objectMenu,useObject:(...args)=>chooseUse('useObject',...args),
    addRelic:(...args)=>chooseUse('addRelic',...args),learnSchematic:(...args)=>chooseUse('learnSchematic',...args),
    guildWaypoints:()=>command('guildWaypoints'),cityWaypoints:()=>command('cityWaypoints'),
    lockAddPlayer:(...a)=>lockMenu('lockAddPlayer',...a),
    lockRemovePlayer:(...a)=>lockMenu('lockRemovePlayer',...a),
    lockAccessors:(...a)=>lockMenu('lockAccessors',...a),
    readLockPage,submitLockName,acknowledgeLockAccessors,openPrivateContainer,
    gcwscore:(...a)=>noTarget('gcwscore',...a),
    gcwSkirmishCityHelp:(...a)=>noTarget('gcwSkirmishCityHelp',...a),
    remoteCityHousePackup,vendorMenu,registerVendor,vendorCategories,selectVendorCategory,planetMap,
    bandDanceFlourish,invite:id=>{visible(id);return command('invite',id)},join,perform,
    listen:id=>{visible(id);return command('listen',id)},watch:id=>{visible(id);return command('watch',id)}}}
}
