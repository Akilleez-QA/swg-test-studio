// Raw SUI observes identity and text. Stock Dialogues owns active tokens,
// validates subscriptions and performs the only response send.
const check=v=>{if(!v)throw Error('Unverified seller choice')}
export function sellerActions({actor,guard,authorize,idle,pages,readObject,readStatus}){
  let pending,spent=false
  function page(id,order,seller,life,window){
    const p=pages.api.readPrompts().at(-1)
    check(p?.page===id&&p.order===order&&p.view&&!p.view.disabled&&
      (p.object===seller||p.object==='0')&&readObject(seller)?.lifetime===life)
    check(window?.type==='window'&&window.slot==='page-'+id&&Number.isSafeInteger(window.token)&&
      window.token>0&&!window.disabled&&window.layout===p.view.layout)
    const enabled=v=>v.buttons.filter(x=>x.role==='ok'&&!x.disabled)
    const ok=enabled(window),raw=enabled(p.view)
    check(ok.length===1&&raw.length===1&&ok[0].event===raw[0].event)
    return {p,event:ok[0].event}
  }
  function chooseSellerRow(world,window,selection){
    const {seller,lifetime,page:id,order,row,reference,unitPrice,maxCharges,title,promptPrefix}=selection
    const {session}=guard()
    check(session&&!pending&&!spent&&Number.isInteger(row)&&row>=0&&
      /^[a-zA-Z0-9_]+$/.test(reference)&&typeof reference==='string'&&
      Number.isSafeInteger(unitPrice)&&unitPrice>=0&&Number.isSafeInteger(maxCharges)&&
      maxCharges>1&&maxCharges<=2147483647&&typeof title==='string'&&title&&
      typeof promptPrefix==='string'&&promptPrefix)
    const {p,event}=page(id,order,seller,lifetime,window)
    const raw=p.view.rows[row],match=/^@static_item_n:([a-zA-Z0-9_]+) \(Cost: (\d+) per (npc|prop|holoshroud)\)$/.exec(raw)
    check(p.template?.toLowerCase()==='script.listbox'&&window.layout==='list'&&window.list&&window.rows.length===p.view.rows.length&&
      p.view.list&&match&&match[1]===reference&&Number(match[2])===unitPrice&&
      p.view.rows.filter(x=>x===raw).length===1)
    const listing=Object.freeze({seller,lifetime,page:id,order,row,raw,reference,unitPrice,maxCharges,
      title,prompt:promptPrefix+maxCharges,token:window.token})
    check(idle()&&authorize(Object.freeze({kind:'chooseSellerRow',actor,listing}))===true)
    check(idle()&&!spent&&!pending&&guard().session===session)
    check(window.token===listing.token&&page(id,order,seller,lifetime,window).event===event)
    spent=true
    const action={kind:'pageEvent',token:listing.token,event,row}
    world.action(action)
    pending={world,session,listing}
    return listing
  }
  function purchaseSellerRow(world,window,selection){
    const {seller,lifetime,page:id,order,row,reference,unitPrice,maxCharges,purchaseOnSelection}=selection
    const {session}=guard()
    check(session&&!pending&&!spent&&Number.isInteger(row)&&row>=0&&
      typeof reference==='string'&&/^[a-zA-Z0-9_]+$/.test(reference)&&
      Number.isSafeInteger(unitPrice)&&unitPrice>=0&&unitPrice<=2147483647&&
      Number.isSafeInteger(maxCharges)&&maxCharges>=0&&(maxCharges===1||purchaseOnSelection===true))
    const {unit,title,rowText,token,currency}=selection
    const direct=unit!==undefined
    check(!direct||['prop','npc','holoshroud'].includes(unit))
    const suffix=' (Cost: '+unitPrice+(direct?' per '+unit:'')+')'
    const raw='@static_item_n:'+reference+suffix
    const {p,event}=page(id,order,seller,lifetime,window)
    const rawTitle=p.view.title
    function verify(){
      const current=page(id,order,seller,lifetime,window)
      const {view}=current.p
      check(current.event===event&&current.p.template?.toLowerCase()==='script.listbox'&&
        window.layout==='list'&&window.list&&view.list&&window.rows.length===view.rows.length&&
        view.rows[row]===raw&&view.rows.filter(x=>x===raw).length===1)
      if(!direct)return
      check(maxCharges===1&&unitPrice>0&&currency==='credits'&&token===window.token&&
        typeof title==='string'&&title.trim()&&window.title===title&&rawTitle===view.title&&
        typeof rowText==='string'&&rowText.length>suffix.length&&rowText.endsWith(suffix)&&
        window.rows[row]===rowText&&window.rows.filter(x=>x===rowText).length===1)
      check(unit==='prop'&&rawTitle==='@storyteller:token_type_prop'||
        unit==='npc'&&['@storyteller:token_type_combat_npc','@storyteller:token_type_flavor_npc'].includes(rawTitle)||
        unit==='holoshroud'&&reference==='item_costume_kit'&&rawTitle==='@storyteller:token_type_costume')
    }
    verify()
    const listing=Object.freeze({seller,lifetime,page:id,order,row,reference,unitPrice,maxCharges,
      purchaseOnSelection:direct||purchaseOnSelection===true,token:window.token,raw,
      ...(direct?{unit,title,rawTitle,rowText}:{})})
    const request=Object.freeze({kind:'purchaseSellerRow',actor,listing,total:unitPrice,currency:'credits'})
    check(idle()&&authorize(request)===true)
    check(idle()&&!pending&&!spent&&guard().session===session&&window.token===listing.token)
    verify()
    const before=readStatus()
    spent=true
    world.action({kind:'pageEvent',token:listing.token,event,row})
    return {submitted:true,request,before}
  }
  function sellerQuantity(listing,window,id,order,count){
    const prior=pending
    check(prior&&listing===prior.listing&&guard().session===prior.session&&Number.isSafeInteger(count)&&
      count>0&&count<=listing.maxCharges&&count*listing.unitPrice<=2147483647)
    const {seller,lifetime}=listing
    const {p,event}=page(id,order,seller,lifetime,window)
    check(pages.acceptsText(id,order,event)&&order>listing.order&&window.token>listing.token&&p.template?.toLowerCase()==='script.inputbox'&&
      p.view.input&&window.input&&window.layout==='input'&&!window.list&&
      p.view.title==='@static_item_n:'+listing.reference&&window.title===listing.title&&
      p.view.prompt===listing.prompt&&window.prompt===listing.prompt&&
      String(count).length<=window.maximum)
    const request=Object.freeze({kind:'sellerQuantity',actor,listing,page:id,order,token:window.token,
      count,total:count*listing.unitPrice,currency:'credits'})
    check(idle()&&authorize(request)===true)
    check(idle()&&pending===prior&&guard().session===prior.session)
    check(window.token===request.token&&page(id,order,seller,lifetime,window).event===event)
    const before=readStatus()
    pending=null
    prior.world.action({kind:'pageEvent',token:request.token,event,value:String(count)})
    return {submitted:true,request,before}
  }
  return {chooseSellerRow,sellerQuantity,purchaseSellerRow}
}
