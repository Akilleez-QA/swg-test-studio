// Passive observations on the original receiver. Never materialize a peer
// profile or equate a missing object with a stopped activity.
export function peerViews({actor,peers,objects,onPeer,guard,valid,arrangements,pathFor}){
  const check=b=>{if(!b)throw Error('Invalid peer observation')}
  const subjects=new Set(peers),seen=new Map(),last=new Map(),hidden=new Set()
  check(Array.isArray(peers)&&peers.length<=9&&subjects.size===peers.length&&
    peers.every(id=>valid(id)&&id!==actor))
  const childLinks=new Map()
  function snapshot(id,scene){
    const row=seen.get(id)
    if(!row||hidden.has(id)||!objects.get(id)?.ready)return null
    const {parent,pose,group,performanceStart,performanceType}=row
    const room=objects.get(parent)
    const cell=room?.ready&&!hidden.has(parent)&&room.index>0?
      {id:parent,index:room.index,building:objects.get(room.parent)?.ready&&
        !hidden.has(room.parent)?room.parent:null}:null
    const equipment=[]
    for(const key of childLinks.get(id)??[]){
      const entry=objects.get(key)
      if(!entry?.ready||entry.parent!==id||hidden.has(key)||!(entry.arrangement>=0))continue
      equipment.push({id:key,template:pathFor(entry)??entry.template,arrangement:entry.arrangement,
        slots:arrangements(entry)?.[entry.arrangement]??null})
    }
    return structuredClone({subject:id,scene,parent,cell,pose,group,performanceStart,performanceType,equipment})
  }
  function report(id,scene){
    const observation=snapshot(id,scene)
    const digest=JSON.stringify(observation)
    if(digest===(last.get(id)??'null'))return
    last.set(id,digest)
    onPeer?.({subject:id,observation})
  }
  function observe(e,scene,oldParent,order){
    if(!subjects.size||!scene||!e?.id)return
    const {type,id}=e
    if(type==='object'||type==='parent')childLinks.get(oldParent)?.delete(id)
    if(type==='parent'&&subjects.has(e.parent)){
      if(!childLinks.has(e.parent))childLinks.set(e.parent,new Set())
      childLinks.get(e.parent).add(id)
    }
    if(type==='object'){
      hidden.delete(id)
      if(subjects.has(id)){
        seen.delete(id)
        childLinks.delete(id)
        report(id,scene)
        if(e.present)seen.set(id,{parent:null,pose:null,group:null,performanceStart:null,performanceType:null})
      }
    }
    if(type==='details'&&e.fields.visible!==undefined){
      if(e.fields.visible){
        if(hidden.delete(id)&&subjects.has(id)&&objects.has(id))
          seen.set(id,{parent:null,pose:null,group:null,performanceStart:null,performanceType:null})
      }
      else{
        hidden.add(id)
        if(subjects.has(id)){seen.delete(id);childLinks.delete(id)}
      }
    }
    if(type==='object'&&!e.present){
      for(const tracked of seen.values()){
        if(tracked.parent===id){tracked.parent=null;tracked.pose=null}
      }
    }
    const row=seen.get(id)
    if(row){
      if(type==='details'){
        row.status??={}
        for(const k of ['pvpFaction','pvpType','inCombat','posture','level','lookAt','intendedTarget','group'])
          if(Object.hasOwn(e.fields,k))row.status[k]={value:e.fields[k],order}
        for(const k of ['group','performanceStart','performanceType'])
          if(Object.hasOwn(e.fields,k))row[k]=e.fields[k]
      }
      if(type==='motion'){
        const diff=(e.sequence-row.sequence)>>>0
        if(row.sequence!==undefined&&(!diff||diff>=0x80000000))return
        row.sequence=e.sequence
      }
      if(type==='transform'&&e.sequence<0)return
      if(['motion','transform','parent'].includes(type)&&e.parent!==row.parent){
        row.parent=e.parent
        row.pose=null
      }
      if(['motion','transform','object'].includes(type)&&e.rotation&&e.position){
        const [x,y,z,w]=e.rotation
        row.poseOrder=order
        row.pose={source:type,position:[...e.position],yaw:Math.atan2(2*(w*y+x*z),1-2*(x*x+y*y)),
          speed:e.speed??null}
      }
    }
    if(!onPeer)return
    for(const subject of subjects){
      const parent=seen.get(subject)?.parent
      if(type==='object'&&!e.present||id===subject||id===parent||objects.get(parent)?.parent===id||
        oldParent===subject||objects.get(id)?.parent===subject)report(subject,scene)
    }
  }
  function close(){
    seen.clear()
    childLinks.clear()
    for(const subject of subjects)report(subject,null)
  }
  function readPeer(id){
    check(subjects.has(id))
    return snapshot(id,guard().scene)
  }
  function status(id){
    const peer=readPeer(id)
    if(!peer)return null
    const row=seen.get(id)
    return {peer,poseOrder:peer.pose?row.poseOrder:null,fields:structuredClone(row.status??{})}
  }
  return {observe,close,readPeer,status}
}
