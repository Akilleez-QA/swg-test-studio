// Passive current-actor quest observations. No command, query or role change.
const playerTemplate='object/player/shared_player.iff'
const valid=id=>typeof id==='string'&&/^[1-9][0-9]{0,18}$/.test(id)&&BigInt(id)<2n**63n
const need=condition=>{if(!condition)throw Error('Unverified quest journal')}
const scenes={'P01-77':'terrain/tatooine.trn','P06-80':'terrain/corellia.trn',
  'P03-669':'terrain/naboo.trn','P09-68':'terrain/tatooine.trn'}
const unknown={jabba_credit:null,jabba_active:null,legacy:null,space:null,clone_relics_active:null,
  clone_relics_completed:null,mtp_hideout_access_07:null,mtp_hideout_access_high_07:null}

// W1-A464. Full quest/ paths from quest_crc_string_table.iff, not display labels.
const palace={
  jabba_barada:0x39b7e68c,jabba_barada_v2:0x9e3a90f0,
  jabba_bib_fortuna:0xc2e84b3a,jabba_bib_fortuna_v2:0xb406213b,
  jabba_ephant_mon:0xf042eeff,jabba_porcellus:0x2f4364ac,
  jabba_ree_yees:0x70588f3f,jabba_ree_yees_v2:0x848ef0cd,
  jabba_reelo_baruk:0x41a5084c,jabba_romo_vax:0x9fb2b584,
  jabba_the_hutt:0x4253839e,jabba_the_hutt_v2:0xcd0f76b6
}
const clone='ep3_clone_relics_clone_trooper_mort_neutral'
const named={
  'P01-77':{...palace,pointer_jabba:0x3fdf9e7f,[clone]:0xb35299e5},
  'P06-80':{
    mtp_hideout_access_07:0x627c226b,mtp_hideout_access_high_07:0x854afce5,
    mtp_hideout_instance_kill_all_droids:0x54962128,
    mtp_hideout_instance_kill_specific_droids:0x898d7ca3,
    mtp_hideout_instance_recover_supplies:0x6da5fd7d,
    mtp_hideout_instance_escort_trapped_meatlump:0x2de3a1b7
  }
}
function bool(r){
  const value=r.byte()
  need(value<2)
  return value===1
}
// Sibling AutoDeltaMaps are ordinary incremental maps. Even erases carry a value.
function skipMap(r,delta,waypoints){
  const count=r.u32()
  r.u32()
  for(let i=0;i<count;i++){
    need(r.byte()<=(delta?2:0))
    if(!waypoints){r.text();r.int();continue}
    const key=r.id()
    r.take(28) // appearance CRC and Location
    r.take(2*r.u32())
    need(r.id()===key)
    r.byte()
    bool(r)
  }
}
function view8(r,delta){
  const fields=r.u16(),seen=new Set()
  need(delta?fields>0&&fields<=9:fields===9)
  let packed
  for(let i=0;i<fields;i++){
    const f=delta?r.u16():i
    need(f<9&&!seen.has(f))
    seen.add(f)
    if(f<2)skipMap(r,delta,f===1)
    else if(f===2||f===3||f===6)r.take(4)
    else if(f===4||f===5){
      const bytes=r.int(),bits=r.int()
      need(bits>=0&&bytes===Math.ceil(bits/8))
      r.take(bytes)
    }else if(f===7){
      // AutoDeltaPackedMap::packDelta calls pack. Each dirty field 7 is a
      // complete replacement. The counter can advance by several commands.
      const count=r.u32(),revision=r.u32(),rows=new Map()
      need(count*23<=r.packet.length-r.pos)
      for(let j=0;j<count;j++){
        need(r.byte()===0)
        const key=r.u32()
        need(!rows.has(key))
        r.take(8) // giver
        rows.set(key,{activeMask:r.u16(),doneMask:r.u16(),completed:bool(r)})
        r.take(4) // relative age
        bool(r) // reward receipt is independent of completion
      }
      packed={revision,rows}
    }else r.text()
  }
  need(r.pos===r.packet.length)
  return packed
}
function project(rows,key,task){
  const row=rows?.get(key),active=!!row&&!row.completed
  const status=rows?{present:!!row,active,completed:!!row?.completed}:
    {present:null,active:null,completed:null}
  if(task!==undefined){
    need(Number.isInteger(task)&&task>=0&&task<16)
    status.task_active=rows?active&&!!(row.activeMask&(1<<task)):null
    status.task_completed=rows?!!row&&(row.completed||!!(row.doneMask&(1<<task))):null
  }
  return status
}
const same=(a,b)=>a?.completed===b?.completed&&a?.activeMask===b?.activeMask&&a?.doneMask===b?.doneMask
function namedQuest(rows,name,key){
  const status=project(rows,key,name.startsWith('mtp_hideout_instance_')?0:undefined)
  if(name===clone){
    status.jabbaMeeting1=project(rows,key,3).task_active
    status.datapadToJabba=project(rows,key,5).task_active
  }
  return status
}
function update(p,map,scope){
  const before=p.map
  if(before){
    need(map.revision>=before.revision)
    if(map.revision===before.revision){
      need(map.rows.size===before.rows.size)
      for(const [key,row] of map.rows)need(same(row,before.rows.get(key)))
      return
    }
    for(const [name,key] of Object.entries(named[scope]??{})){
      if(same(before.rows.get(key),map.rows.get(key)))continue
      need(p.changes.length<512)
      p.changes.push({revision:map.revision,name,...namedQuest(map.rows,name,key)})
    }
  }
  p.map=map
}

export function journal464({actor,reader:{Reader,opcode},scope}){
  need(valid(actor)&&Object.hasOwn(scenes,scope))
  const playerCrc=opcode(playerTemplate),base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  const players=new Map()
  let scene=false,present=false,ready=false,owner,issue
  function stop(){issue??='stopped'}
  function event(e){
    if(e.type==='scene'){
      need(!scene&&e.scene===scenes[scope])
      scene=true
    }else if(e.type==='logout')stop()
    else if(e.id===actor){
      if(e.type==='object'){
        need(scene&&e.present===true&&!present)
        present=true
      }else if(e.type==='baselines'){
        need(present&&!ready)
        ready=true
      }
    }else if(e.type==='object'&&(players.has(e.id)||e.template===playerTemplate||e.template===playerCrc)){
      need(scene&&valid(e.id))
      if(owner===e.id)throw Error()
      if(e.present!==true||players.has(e.id))players.set(e.id,{retired:true})
      else{
        need(players.size<512)
        players.set(e.id,{ready:false,changes:[]})
      }
    }else if(players.has(e.id)){
      const p=players.get(e.id)
      if(e.type==='parent'){
        if(e.parent===actor){
          need(present&&!p.retired&&(!owner||owner===e.id)&&(!p.parent||p.parent===actor))
          owner=e.id
        }else need(owner!==e.id)
        p.parent=e.parent
      }else if(e.type==='baselines')p.ready=true
    }
  }
  function receive(packet,e){
    if(issue)return
    let candidate
    try{
      if(e)event(e)
      if(!Buffer.isBuffer(packet)||packet.length<6)return
      const op=packet.readUInt32LE(2)
      if(op!==base&&op!==delta)return
      need(packet.length>=14)
      const id=String(packet.readBigInt64LE(6)),p=players.get(id)
      if(!p||p.retired||p.parent&&p.parent!==actor)return
      candidate=p
      need(packet.length>=19)
      if(packet[18]!==8)return
      need(packet.length>=25&&packet.readUInt16LE(0)===5&&packet.readUInt32LE(19)===packet.length-23&&
        packet.toString('latin1',14,18)==='YALP')
      const map=view8(new Reader(packet.subarray(23)),op===delta)
      if(map)update(p,map,scope)
    }catch{
      if(candidate)candidate.invalid=true
      else issue='invalid'
    }
  }
  function current(){
    const p=players.get(owner)
    if(!issue&&ready&&p?.ready&&!p.invalid&&p.parent===actor&&p.map)return p
  }
  // Explicit, independently identified uint32 quest key (or signed equivalent).
  // No reverse lookup or enumeration of unrelated personal history.
  function quest(crc,task){
    need(Number.isInteger(crc)&&crc>=-0x80000000&&crc<=0xffffffff)
    return project(current()?.map.rows,crc>>>0,task)
  }
  function read(){
    const p=current()
    if(!p)return {...unknown,status:issue??(players.get(owner)?.invalid?'invalid':'loading')}
    const quests={}
    for(const [name,key] of Object.entries(named[scope]??{}))
      quests[name]=namedQuest(p.map.rows,name,key)
    const facts={...unknown,status:'current',revision:p.map.revision,quests,changes:structuredClone(p.changes)}
    if(scope==='P01-77'){
      // The two server variables theme_park_jabba and space_access_jabba are
      // not PLAY8 history. A retained empty map cannot certify either one.
      facts.jabba_credit=Object.keys(palace).some(name=>quests[name].completed)
      facts.jabba_active=Object.keys(palace).some(name=>quests[name].active)
      facts.clone_relics_active=quests[clone].active
      facts.clone_relics_completed=quests[clone].completed
    }else if(scope==='P06-80'){
      facts.mtp_hideout_access_07=quests.mtp_hideout_access_07.completed
      facts.mtp_hideout_access_high_07=quests.mtp_hideout_access_high_07.completed
    }
    return facts
  }
  return Object.freeze({receive,read,quest,stop})
}
