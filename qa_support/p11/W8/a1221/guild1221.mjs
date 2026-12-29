// Drop-in for host1220 founders. No network or general packet sender.
// The host authenticates both streams and retains its own live consent and emit checks.
import {isDeepStrictEqual as same} from 'node:util'
const need=(ok,tag='guild-evidence')=>{if(!ok)throw Error(tag)}
const roles=['actor','partner']
const positive=x=>Number.isSafeInteger(x)&&x>0
const word=x=>typeof x==='string'&&x.length>0&&x.length<=256&&!/[\x00-\x1f\ufffd]/.test(x)
const avatar=r=>({game:r.text(),cluster:r.text(),name:r.text()})
const wireTypes=['ChatRoomList','ChatOnEnteredRoom','ChatOnLeaveRoom','ChatOnDestroyRoom','DeltasMessage','BaselinesMessage']
const paths={remote:'object/intangible/data_item/guild_stone.iff',registry:'object/tangible/furniture/technical/guild_registry_initial.iff'}

// Full game message including count and opcode. Only consume a validated owner
// CREO6 stream. Field 15 is an int. Do not scan unknown delta fields for a match.
export function decodeWire292(packet,{Reader,opcode},owner){
 need(packet instanceof Uint8Array&&packet.length>=6&&packet.length<=1048576,'frame')
 const r=new Reader(Buffer.from(packet)),members=r.u16(),op=r.u32()
 const type=wireTypes.find(k=>(opcode(k)>>>0)===op)
 need(type,'wire-type')
 const end=()=>need(r.pos===r.packet.length,'trailing')
 if(type==='ChatRoomList'){
   need(members===2,'room-count')
   const rooms=r.array(()=>{
     const room=r.u32(),privacy=r.u32(),moderated=r.byte(),path=r.text()
     need(room>0&&privacy<=1&&moderated<=1&&word(path),'room-data')
     // Skip owner, creator, title and both rosters. Neither list proves a join.
     avatar(r);avatar(r);r.wide()
     for(let j=0;j<2;j++){
       const n=r.int();need(n>=0&&n<=4096,'roster')
       for(let i=0;i<n;i++)avatar(r)
     }
     return {room,privacy,path}
   })
   end();return {type,rooms}
 }
 need(members===5,'member-count')
 if(type.startsWith('ChatOn')){
   const who=avatar(r),result=r.u32(),room=r.u32(),sequence=r.u32()
   end();return {type,who,result,room,sequence}
 }
 need(r.id()===owner&&r.take(4).toString('ascii')==='OERC'&&r.byte()===6,'owner-view')
 const size=r.u32();need(size===r.packet.length-r.pos,'owner-length')
 const delta=type==='DeltasMessage',count=r.u16(),seen=new Set()
 need(count>0&&count<=35&&(delta||count>=23),'fields')
 let guild=null
 for(let i=0;i<(delta?count:16);i++){
   const k=delta?r.u16():i
   need(k<=34&&!seen.has(k),'field')
   seen.add(k)
   if(k===15){guild=r.int();need(guild>=0,'guild-id')}
   else if([0,4,9,19,20,29].includes(k))r.u32()
   else if(k===1){r.text();r.u32();r.text()}
   else if(k===2)need(r.byte()<=1,'combat-bit')
   else if([3,5,6,7].includes(k)&&!delta){
     const n=r.u32();r.u32();need(n<=1024,'list')
     for(let j=0;j<n;j++){
       if(k===7){need(r.byte()===0,'effect');r.text();r.text();r.text();r.take(16)}
       else r.take(k===6?4:8)
     }
   }else if(k===8)r.take(2)
   else if([10,11,24].includes(k))r.text()
   else if([12,13,16,17,34].includes(k))r.take(8)
   else if(k===14){r.take(8);r.text();r.take(8)}
   else if([18,25,27,28,30,31,32].includes(k))r.byte()
   else throw Error('unsupported-owner-delta')
 }
 if(delta)end()
 else need(r.packet.length-r.pos>=8+8+1+4+4+8+8,'short-baseline')
 // Baseline prefix only. Host must have already accepted the whole owner frame.
 return {type,guild}
}

function observe(b,x,self){
 const roomMap=new Map(),joins=new Set()
 let guild=null,confirmed=null,leader=false,departed=false,warLeft=false
 const prefix='SWG.'+b.cluster+'.guild.'
 function wire(d){
   if(d.type==='ChatRoomList'){
     for(const {room,path,privacy} of d.rooms){
       const key=path.toLowerCase(),old=roomMap.get(room)
       if(old)need(old.path.toLowerCase()===key&&privacy===1,'room-replaced')
       if(!key.startsWith(prefix.toLowerCase()))continue
       const match=/^([1-9]\d{0,9})\.(guildchat|guildwar)$/i.exec(path.slice(prefix.length))
       if(!match)continue
       const g=Number(match[1]),kind=match[2].toLowerCase()
       need(g<=2147483647&&privacy===1&&roomMap.size<1024,'private-room')
       for(const [id,v] of roomMap)need(id===room||v.path.toLowerCase()!==key,'ambiguous-room')
       roomMap.set(room,{path,guild:g,kind})
     }
   }else if(d.type.startsWith('ChatOn')){
     const room=roomMap.get(d.room)
     if(d.result!==0||!room)return
     if(d.type==='ChatOnDestroyRoom'){
       joins.delete(d.room);roomMap.delete(d.room)
       if(confirmed&&room.guild===confirmed.guild)throw Error('room-destroyed-not-self-leave')
       return
     }
     if(!same(d.who,self))return
     if(d.type==='ChatOnEnteredRoom'){
       need(!departed&&!warLeft,'unexpected-rejoin')
       joins.add(d.room)
     }else if(joins.delete(d.room)&&confirmed&&d.room===confirmed.room)warLeft=true
   }else if(d.guild!==null){
     if(guild!==null&&guild!==d.guild){
       need(!departed&&(guild===0&&!confirmed||confirmed&&d.guild===0),'guild-replacement')
       leader=false
     }
     guild=d.guild
   }
 }
 function attributes(e){
   need(positive(guild)&&e.id===x.remote&&Array.isArray(e.rows)&&e.rows.length<=1024,'remote-read')
   for(const [k,want] of [['guild_name',x.name],['guild_abbrev',x.abbrev],['guild_leader',x.character]]){
     const rows=e.rows.filter(row=>Array.isArray(row)&&row[0]===k)
     need(word(want)&&rows.length===1&&rows[0].length===2&&rows[0][1]===want,'identity-unknown')
   }
   leader=true
 }
 function change(){
   if(confirmed){
     if(!departed&&warLeft&&guild===0){
       departed=true;return {type:'departure',guild:confirmed.guild,room:confirmed.room,left:true}
     }
     return null
   }
   if(!positive(guild)||!leader)return null
   const joined=[...joins].filter(id=>roomMap.get(id)?.guild===guild)
   const room=joined.find(id=>roomMap.get(id).kind==='guildwar')
   const guildRoom=joined.find(id=>roomMap.get(id).kind==='guildchat')
   if(!room||!guildRoom)return null
   confirmed={type:'membership',guild,name:x.name,abbrev:x.abbrev,leader:true,joined:true,
     room,guildRoom,path:prefix+guild+'.GuildWar'}
   return {...confirmed}
 }
 return {wire,attributes,change,summary:()=>({guild,leader:leader?true:null,warLeft,departed,
    joined:!!confirmed&&guild===confirmed.guild&&joins.has(confirmed.room)&&joins.has(confirmed.guildRoom)})}
}

// A1220 already validates the exact raw table subscriptions, controls, titles,
// columns, both identities, war stage and candidate row. Read actual native
// properties, including the minus-one string only when it really was observed.
function tableValues(ticket,event,control){
 need(ticket.display===true&&ticket.page===event.page&&['active','ended'].includes(ticket.action)&&
   ticket.action===ticket.step&&control?.current===true&&control.okEnabled===true&&
   control.okVisible===true&&control.page===ticket.page&&control.cursor===ticket.cursor&&
   same(control.event,event),'current-table')
 const sub=event.commands[0],w='comp.TablePage.table'
 const cb=ticket.action==='active'?'onMasterGuildWarTableDictionaryResponse':'onInactiveGuildWarTableDictionaryResponse'
 need(event.type==='page'&&event.template==='Script.tablePage'&&event.update===false&&sub.code===5&&
   same(sub.narrow,['',String.fromCharCode(9),cb,w,'LogicalRowIndex',w,'SelectedRow'])&&same(sub.wide,[]),'close-ok')
 const n=event.commands.filter(c=>c.code===4&&c.narrow[0]==='comp.TablePage.dataTable.0').length
 const values=[control.LogicalRowIndex,control.SelectedRow]
 need(n>0&&values.every(x=>typeof x==='string'&&/^(?:-1|0|[1-9]\d*)$/.test(x)&&Number(x)<n)&&
   (values[0]==='-1')===(values[1]==='-1'),'table-properties')
 return values
}

export function extend292(pair292,{view,roomSelf,Reader,opcode}){
 return (binding,sui)=>{
   const b=structuredClone(binding),base=pair292(b,sui),side={}
   let serial=0,forwarded=0,held=false,bound=false,busy=false
   const safe=fn=>{
     need(!held&&!busy,'held-or-reentrant')
     busy=true
     try{return fn()}catch(e){held=true;throw e}finally{busy=false}
   }
   function current(role,registry=false){
     need(roles.includes(role),'role')
     const v=view(role),x=b[role],s=side[role]
     need(v.actor===x.owner&&v.peer===x.peer&&v.epoch===x.epoch&&v.current===true&&
       v.ordinary===true&&v.clear===true,'view')
     for(const k of registry?['remote','registry']:['remote']){
       const o=v.index.get(x[k]),parent=k==='remote'?'datapad':'inventory'
       need(o?.present===true&&o.ready===true&&o.id===x[k]&&o.parent===x[parent]&&
         v[parent]===x[parent]&&o.template===paths[k]&&positive(o.life),'direct-item')
       if(!bound)s[k]=o.life
       need(s[k]===o.life,'life')
     }
     return v
   }
   function bind(receipts){return safe(()=>{
     need(!bound,'already-bound')
     for(const role of roles){
       const x=b[role],self=structuredClone(roomSelf(role))
       need(self?.game==='SWG'&&self.cluster===b.cluster&&word(self.name)&&word(x.character)&&
         self.name.toLowerCase()===x.character.split(' ')[0].toLowerCase(),'chat-identity')
       side[role]={self,read:observe(b,x,self),cursor:-1,closing:null}
       current(role,true)
     }
     need(side.actor.self.name.toLowerCase()!==side.partner.self.name.toLowerCase(),'alias')
     bound=base.bind(receipts)===true
     return bound
   })}
   function request(role,action,seq){return safe(()=>{
     need(bound&&!roles.some(r=>side[r].closing!==null),'unconfirmed-dismissal')
     const v=current(role,action==='create'),s=side[role]
     const m=s.read.summary()
     if(action==='create')need(v.guild_id===0&&!s.creation,'creation')
     else need((m.joined&&v.guild_id===m.guild)||(action==='ended'&&role==='actor'&&m.departed&&v.guild_id===0),'membership')
     return base.request(role,action,seq)
   })}
   function receive(role,f,n){return safe(()=>{
     need(bound&&roles.includes(role)&&n===serial+1,'serial')
     serial=n
     const x=b[role],s=side[role],e=f.event,v=current(role)
     need(f.attempt===b.attempt&&f.generation===b.generation&&f.actor===x.owner&&
       f.peer===x.peer&&f.epoch===x.epoch&&Number.isSafeInteger(f.cursor)&&f.cursor>s.cursor,'stream')
     s.cursor=f.cursor
     let out=e
     if(e.type==='guild-wire'||e.type==='attributes'){
       if(e.type==='guild-wire'){
         const d=decodeWire292(e.packet,{Reader,opcode},x.owner)
         if(d.type==='BaselinesMessage')need(e.validated===true,'full-owner-required')
         if(positive(d.guild))need(s.creation,'unexpected-member')
         s.read.wire(d)
       }else{
         need(s.creation&&f.currentRemote===true&&e.id===x.remote&&Number.isInteger(e.revision)&&
           v.guild_id===s.read.summary().guild,'remote-epoch')
         s.read.attributes(e)
       }
       out=s.read.change()
       if(!out)return true
       need(s.creation&&v.guild_id===(out.type==='departure'?0:out.guild),'owner-conflict')
     }else if(e.type==='table-closed'||(e.type==='pageClose'&&s.closing===e.page)){
       need(s.closing!==null&&s.closing===e.page&&v.table===null&&
         (e.type==='pageClose'||v.closedTable===e.page),'dismissal-unknown')
       s.closing=null
       return true
     }else{
       need(['menu','page','pageClose','mutual','chat'].includes(e.type),'unverified-projection')
       if(e.type==='mutual')need(s.read.summary().joined,'war-before-join')
       if(e.type==='chat'&&e.kind==='room'&&e.room===base.snapshot().streams.find(z=>z.role===role)?.membership?.room)
         need(!s.read.summary().warLeft,'after-leave')
     }
     const accepted=base.receive(role,{...f,event:out},++forwarded)
     if(e.type==='page'||e.type==='menu')s.event=structuredClone(e)
     return accepted
   })}
   function take(role,ticket,consent){return safe(()=>{
     need(bound&&roles.includes(role)&&ticket&&same(ticket,base.pending(role)),'ticket')
     const s=side[role],x=b[role]
     function verify(){
       const v=current(role,ticket.action==='create'),m=s.read.summary()
       need(ticket.role===role&&ticket.owner===x.owner&&ticket.cursor===s.cursor&&
         ticket.peer===x.peer&&ticket.epoch===x.epoch&&s.closing===null,'stale-ticket')
       if(ticket.action==='create')need(v.guild_id===0&&v.screen_room>0&&!s.creation,'registry')
       else need(m.joined&&m.guild===v.guild_id||
         ticket.action==='ended'&&role==='actor'&&m.departed&&v.guild_id===0,'guild-changed')
       if(ticket.target!==undefined)need(ticket.target===(ticket.step==='create'?x.registry:x.remote)&&
         s.event.type==='menu'&&s.event.id===ticket.target&&s.event.sequence===ticket.sequence,'current-menu')
       if(ticket.display)return tableValues(ticket,s.event,v.table)
       return null
     }
     const values=verify()
     const t=base.take(role,ticket,proof=>{
       const decision=values?{...proof,kind:'table-ok',index:0,values:[...values],remote:x.remote}:proof
       return consent(decision)===true&&same(values,verify())
     })
     if(t.step==='abbrev')s.creation=true
     if(!t.display)return t
     s.closing=t.page
     return {...t,display:false,index:0,values}
   })}
   function ready(){return bound&&!held&&roles.every(r=>side[r].closing===null)&&base.ready()}
   return Object.freeze({bind,request,receive,take,pending:r=>safe(()=>base.pending(r)),ready,
     record:()=>safe(()=>{need(ready(),'incomplete');return base.record()}),
     snapshot:()=>({...base.snapshot(),extensionHeld:held,received:serial,roomState:Object.fromEntries(
       Object.entries(side).map(([r,s])=>[r,{...s.read.summary(),closing:s.closing,cursor:s.cursor}]))})})
 }
}
