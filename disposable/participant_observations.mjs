// One authenticated host channel per pair and lifetime. No channel creation,
// action forwarding, free-form payloads or acceptance of claimed authority.
const check=b=>{if(!b)throw Error('Invalid or lost participant observation')}
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)<2n**63n
const list=x=>Array.isArray(x)&&Reflect.ownKeys(x).length===x.length+1&&
  Object.keys(x).every((key,i)=>key===String(i))
const tag=x=>typeof x==='string'&&/^[A-Za-z0-9_-]{1,96}$/.test(x)
const exact=(value,keys)=>check(value&&Object.getPrototypeOf(value)===Object.prototype&&
  Reflect.ownKeys(value).length===keys.length&&keys.every(k=>Object.hasOwn(value,k)))
function endpoint(value){
  const {actor,session,attempt,items=[]}=value
  check(id(actor)&&tag(session)&&tag(attempt)&&list(items)&&items.length<=64&&
    items.every(x=>id(x)&&x!==actor)&&new Set(items).size===items.length)
  return {actor,session,attempt,items:[...items]}
}
function validate(data,subject){
  exact(data,['scene','parent','cell','pose','group','performanceStart','performanceType','equipment'])
  const {scene,parent,cell,pose,group,equipment}=data
  check(typeof scene==='string'&&/^(terrain\/)?[a-z0-9_]{1,64}(\.trn)?$/.test(scene))
  for(const n of [parent,group])check(n===null||n==='0'||id(n))
  for(const n of [data.performanceStart,data.performanceType])
    check(n===null||Number.isInteger(n)&&n>=-2147483648&&n<=2147483647)
  if(cell!==null){
    exact(cell,['id','index','building'])
    check(id(cell.id)&&cell.id===parent&&Number.isSafeInteger(cell.index)&&cell.index>0&&
      (cell.building===null||id(cell.building)))
  }
  if(pose!==null){
    exact(pose,['source','position','yaw','speed'])
    check(['scene','motion','transform','object','owner'].includes(pose.source)&&
      list(pose.position)&&pose.position.length===3&&Array.from(pose.position).every(Number.isFinite)&&
      Number.isFinite(pose.yaw)&&(pose.speed===null||Number.isFinite(pose.speed)))
  }
  check(list(equipment)&&equipment.length===subject.items.length)
  for(const [i,row] of equipment.entries()){
    if(row===null)continue
    exact(row,['id','arrangement','slots'])
    check(row.id===subject.items[i]&&Number.isInteger(row.arrangement)&&row.arrangement>=0&&
      (row.slots===null||list(row.slots)&&row.slots.length<=64&&row.slots.every(tag)))
  }
  return structuredClone(data)
}

export function participantObservations({actions,assignment,self,peer,current,send}){
  const local=endpoint(self),remote=endpoint(peer)
  check(tag(assignment)&&local.actor!==remote.actor&&local.session!==remote.session&&
    local.attempt!==remote.attempt&&typeof send==='function'&&typeof current==='function')
  let outgoing=0,incoming=0,latest=null,ended=false
  function lost(){ended=true;latest=null}
  function active(fn){
    try{
      check(!ended&&current(structuredClone({assignment,self:local,peer:remote}))===true)
      check(!ended&&actions.readLocation().actor===local.actor)
      return fn()
    }catch(error){lost();throw error}
  }
  function publish(){
    return active(()=>{
      const {actor,scene,parent,cell,pose}=actions.readLocation()
      check(actor===local.actor)
      const {group,performanceStart,performanceType}=actions.readStatus()
      const equipment=local.items.map(id=>{
        const item=actions.readEquipment(id)
        if(!item||item.parent!==actor||!(item.arrangement>=0))return null
        return {id,arrangement:item.arrangement,slots:item.slots}
      })
      const data=validate({scene,parent,cell,pose:pose&&{source:pose.source,position:pose.position,
        yaw:pose.yaw,speed:pose.speed},group,performanceStart,performanceType,equipment},local)
      check(send({assignment,from:structuredClone(local),to:structuredClone(remote),
        sequence:++outgoing,data})===true)
      return outgoing
    })
  }
  function receive(input){
    return active(()=>{
      const frame=structuredClone(input)
      exact(frame,['assignment','from','to','sequence','data'])
      check(frame.assignment===assignment&&Number.isSafeInteger(frame.sequence)&&frame.sequence===incoming+1)
      for(const [subject,expected] of [[frame.from,remote],[frame.to,local]]){
        exact(subject,['actor','session','attempt','items'])
        check(subject.actor===expected.actor&&subject.session===expected.session&&
          subject.attempt===expected.attempt&&list(subject.items)&&
          subject.items.length===expected.items.length&&
          expected.items.every((x,i)=>x===subject.items[i]))
      }
      const observation=validate(frame.data,remote)
      incoming=frame.sequence
      latest={subject:remote.actor,sequence:incoming,observation}
      return structuredClone(latest)
    })
  }
  return Object.freeze({publish,receive,lost,read:()=>ended?null:active(()=>structuredClone(latest))})
}
