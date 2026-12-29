// One passive client projection. Inject Studio's custody() from swg_test_studio.
// No World subscription, retrieval, roll, timer or master mutation.
import {isDeepStrictEqual as same} from 'node:util'
const bagPath='object/tangible/inventory/shared_character_inventory.iff'
const species=/^(blackfish|blowfish|bluefish|faa|laa|ray|striped)_(corellia|dantooine|dathomir|endor|lok|naboo|rori|talus|tatooine|yavin4)$/
const id=x=>typeof x==='string'&&/^[1-9][0-9]{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pos=x=>Number.isSafeInteger(x)&&x>0
const live=o=>o?.present===true&&o.ready===true&&pos(o.life)&&id(o.id)
const text=x=>typeof x==='string'&&x.length>0
const assert=(x,field)=>{if(!x)throw Error(field)}

// At the existing before-select, receipt and (if later) terminal cuts. The
// generation accepted by custody is the index epoch, distinct from build pins.
export function cut1641(index,v,custody){
  let field='owner'
  try{
    const {binding:b,revision,complete}=v
    const actor=index.get(b.actor),bag=index.get(b.bag)
    if(!(v.current===true&&v.ordinary===true&&complete===true&&pos(revision)&&pos(b.epoch)&&
      live(actor)&&actor.life===b.actorLife&&live(bag)&&bag.life===b.bagLife&&
      bag.parent===b.actor&&bag.template===bagPath))throw Error()
    field='children'
    const children=[],seen=new Set(),all=[]
    for(const o of index.children(b.bag)){
      if(!live(o)||o.parent!==b.bag||o.arrangement!==-1||seen.has(o.id)||
        index.get(o.id)!==o||!text(o.template))throw Error()
      seen.add(o.id)
      const held=custody(index,{actor:b.actor,actorLife:actor.life,inventory:bag.id,
        inventoryLife:bag.life,item:o.id,itemLife:o.life,template:o.template,
        arrangement:-1,generation:b.epoch},{generation:b.epoch,revision,complete})
      if(held!=='held')throw Error()
      children.push({id:o.id,life:o.life,template:o.template,count:o.count??null,
        nameRef:o.nameRef?{table:o.nameRef.table,key:o.nameRef.key}:null})
    }
    for(const o of index.values()){
      if(o.parent===b.bag&&!seen.has(o.id))throw Error()
      all.push(o.id)
    }
    return structuredClone({binding:b,revision,children,all,complete:true})
  }catch{return {complete:false,issue:field}}
}

// authenticate returns the signed, linked original cuts and the matching
// W10 record after its independent master checks, never a guessed outcome.
export function project1641(record,authenticate){
  const result={newDirect:null,reserved:null,elusiveName:null,count:null,oneFish:null,issue:null}
  let field='authentication'
  try{
    const t=structuredClone(authenticate(record))
    assert(t?.job,field)
    field='binding'
    const {job:b,before,received,outcome,catchRow:c,masterInput:d,masterResult:r,ordinal}=t
    assert(['attempt','generation','session','build','peer','galaxy'].every(k=>text(b[k]))&&
      ['actor','other','bag','master'].every(k=>id(b[k]))&&
      new Set([b.actor,b.other,b.bag,b.master]).size===4&&
      ['epoch','actorLife','bagLife','masterLife','selection'].every(k=>pos(b[k])),field)
    for(const cut of [before,received]){
      assert(cut.complete===true&&same(cut.binding,b)&&pos(cut.revision),'coverage')
    }
    field='catch'
    const match=typeof c.pair==='string'&&species.exec(c.pair)
    assert(match&&match[2]===b.scene&&c.actor===b.actor&&c.peer===b.other&&id(c.fish)&&
      c.selection===b.selection&&c.real===true&&pos(c.fishLife)&&
      ![b.actor,b.other,b.bag,b.master].includes(c.fish),field)
    field='delivery'
    const template='object/tangible/fishing/fish/shared_'+match[1]+'.iff'
    const identity=x=>[x.id,x.life,x.template]
    const inspect=cut=>{
      assert(Array.isArray(cut.all)&&cut.all.includes(c.fish)&&Array.isArray(cut.children)&&new Set(cut.children.map(x=>x.id)).size===cut.children.length,'children')
      const byId=new Map(cut.children.map(x=>[x.id,x]))
      for(const x of before.children)assert(same(identity(x),identity(byId.get(x.id))),'prior-child')
      const fish=byId.get(c.fish)
      assert(cut.children.length===before.children.length+1&&fish?.template===template&&
             fish.life===c.fishLife,'new-fish')
      return fish
    }
    assert(received.revision>before.revision&&Array.isArray(before.all)&&
      before.children.every(x=>before.all.includes(x.id))&&!before.all.includes(c.fish)&&!before.children.some(x=>x.id===c.fish),'preexisting')
    inspect(received)
    result.newDirect=true
    field='reservation'
    assert(pos(ordinal)&&d.attempt===b.attempt&&d.build===b.build&&d.action===true&&
      d.normalLimits===true&&d.master===b.master&&d.galaxy===b.galaxy&&
      d.actors.length===2&&d.actors.includes(b.actor)&&d.actors.includes(b.other)&&
      r.attempt===d.attempt&&r.build===d.build&&text(d.evidence)&&d.evidence===r.evidence&&
      r.action===true,'master-link')
    const event=d.rows[ordinal-1],m=event.trace,fact=r.masterRows[ordinal-1]
    assert(event.real===true&&event.continuous===true&&
      ['fish','pair','actor','caughtAt'].every(k=>event[k]===c[k])&&
      fact.ordinal===ordinal&&typeof fact.reserved==='boolean'&&fact.reserved===m.claimed&&
      fact.settled===m.settled&&fact.rolled===m.rolled&&
      r.reservations.filter(n=>n===ordinal).length===(m.claimed?1:0),'master-link')
    assert(m.master===b.master&&m.registeredMaster===b.master&&m.actor===b.actor&&
      m.galaxy===b.galaxy&&m.requestGalaxy===b.galaxy&&m.fish===c.fish&&m.pair===c.pair&&
      pos(m.caughtAt)&&m.caughtAt===c.caughtAt&&m.enabled===true&&m.legacy===false&&typeof m.rolled==='boolean'&&
      typeof m.claimed==='boolean',field)
    if(!m.claimed){
      assert(m.reservedActor==null&&m.reservedFish==null&&m.storedHolder==null&&
        (!m.rolled||m.overrideLimit===false),'reservation-settlement')
      result.reserved=false
      return result
    }
    assert(m.overrideLimit===false&&Number.isSafeInteger(m.index)&&m.index>=0&&
      m.reservedActor===b.actor&&m.storedHolder===b.actor&&m.reservedFish===c.fish,'recipient')
    assert(m.rolled===true&&m.settled===0,'reservation-settlement')
    result.reserved=true
    field='outcome'
    assert(outcome?.complete===true&&same(outcome.binding,b)&&pos(outcome.revision)&&
      (outcome.revision>received.revision||same(outcome,received)),field)
    const fish=inspect(outcome)
    const name=fish.nameRef
    if(Number.isInteger(fish.count)&&fish.count>=0&&fish.count<=2147483647)result.count=fish.count
    if(name?.table==='fish_elusive_n'&&name.key===c.pair)result.elusiveName=true
    assert(result.elusiveName===true,'elusive-name')
    assert(result.count===1,'elusive-count')
    result.oneFish=true
  }catch(e){
    const allowed=['coverage','children','prior-child','new-fish','preexisting','reservation-settlement','master-link','recipient','elusive-name','elusive-count']
    result.issue=field!=='authentication'&&allowed.includes(e?.message)?e.message:field
  }
  return result
}
