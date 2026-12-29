// Offline C766 adapter. No network, timers, credentials or packet send.
// Input is lib/world-messages.js output, before UI localization.
import {isDeepStrictEqual as same} from 'node:util'
const need=(v,why='guild-format')=>{if(!v)throw Error(why)}
const nat=n=>Number.isSafeInteger(n)&&n>=0
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const pin=(x,n)=>typeof x==='string'&&x.length===n&&/^[a-f0-9]+$/.test(x)&&!/^0+$/.test(x)
const text=x=>typeof x==='string'&&x.length<=4096&&!/[\0\r]/.test(x)
const roles=['actor','partner']
const other=r=>r==='actor'?'partner':'actor'
const ds='comp.TablePage.dataTable', table='comp.TablePage.table'
const title='bg.caption.lblTitle',prompt='Prompt.lblPrompt'
const labels={active:'menu_list_of_guild_wars_active',ended:'menu_list_of_guild_wars_inactive'}
const tabs={active:'onMasterGuildWarTableDictionaryResponse',ended:'onInactiveGuildWarTableDictionaryResponse'}
const names={create:[268,'menu_create'],enemies:[272,'menu_enemies',276,'menu_guild_management'],
 disband:[274,'menu_disband',276,'menu_guild_management'],active:[122,labels.active,118,'menu_list_of_guild_wars'],
 ended:[123,labels.ended,118,'menu_list_of_guild_wars']}
const max=Math.fround(3.4028234663852886e38)
function page(e,template){
 need(e?.type==='page'&&nat(e.page)&&e.page<=0x7fffffff&&e.update===false&&!e.unsupported&&
   e.template===template&&Array.isArray(e.commands)&&e.commands.length<=20000,'page')
 let i=0
 function take(code,narrow,wide=[]){
   const c=e.commands[i++]
   need(c?.code===code&&same(c.narrow,narrow)&&Array.isArray(c.wide),'command')
   if(wide===null){need(c.wide.length===1&&text(c.wide[0]));return c.wide[0]}
   need(same(c.wide,wide),'value')
 }
 const prop=(w,k,v)=>take(3,[w,k],v===undefined?null:[v])
 const callbacks=(cb,...args)=>{for(const t of [9,10])take(5,['',String.fromCharCode(t),cb,...args])}
 return {take,prop,callbacks,next:()=>e.commands[i]?.code,done:()=>need(i===e.commands.length,'trailing')}
}
function selfPage(e){need(e.object==='0'&&same(e.location,[max,max,max])&&e.range===0,'association')}
function count(v){
 need(typeof v==='string'&&/^(0|[1-9]\d{0,9})$/.test(v)&&Number(v)<=2147483647,'count')
 return Number(v)
}
export function decode292(e,kind){
 need(Object.hasOwn(tabs,kind),'table-kind')
 const {take,prop,callbacks,next,done}=page(e,'Script.tablePage')
 selfPage(e)
 callbacks(tabs[kind],table,'LogicalRowIndex',table,'SelectedRow')
 prop('btnCancel','Enabled','False');prop('btnCancel','Visible','False')
 prop('btnOk','Text','@ok');prop(title,'Text','@guild:'+labels[kind])
 prop('comp.Prompt','Visible','False');prop('btnExport','Visible','false')
 take(1,[ds])
 const active=kind==='active',width=active?4:3
 const headings=['A','B'].flatMap(x=>['Name','Abbrev','Kill Count',...(active?['Guild War PvP Enabled Count']:[])].map(y=>y+' - Guild '+x))
 headings.push(active?'Last Updated':'Time Ended','Status')
 const cols=headings.map((label,i)=>{
   const key=ds+'.'+i,values=[]
   take(8,[ds,'Name'],[String(i)])
   prop(key,'Label',label);prop(key,'Type',i<width*2&&i%width>=2?'integer':'text')
   while(next()===4){
     const row='data'+values.length
     take(4,[key,'Name'],[row]);values.push(prop(key+'.'+row,'Value'))
   }
   return values
 })
 done()
 need(cols[0].length>0&&cols.every(c=>c.length===cols[0].length),'ragged')
 const rows=cols[0].map((_,j)=>{
   const side=i=>{
     const name=cols[i][j],abbrev=cols[i+1][j]
     need(name&&abbrev,'guild')
     return {name,abbrev,kills:count(cols[i+2][j]),...(active?{enabled:count(cols[i+3][j])}:{})}
   }
   return {left:side(0),right:side(width),time:cols.at(-2)[j],status:cols.at(-1)[j]}
 })
 return {kind,page:e.page,rows}
}
function only(rows,why){need(rows.length===1,why);return rows[0]}
export function menu292(e,target,sequence,kind){
 need(Object.hasOwn(names,kind)&&id(target)&&nat(sequence)&&sequence<=255&&e?.type==='menu'&&
   e.id===target&&e.sequence===sequence&&Array.isArray(e.entries)&&e.entries.length<=255,'radial')
 const seen=new Set()
 for(const x of e.entries){
   need(nat(x.item)&&x.item>0&&x.item<=255&&!seen.has(x.item)&&nat(x.parent)&&x.parent<=255&&
     nat(x.type)&&x.type<=65535&&nat(x.flags)&&x.flags<=255&&text(x.label),'row')
   seen.add(x.item)
 }
 const [type,label,parent,root]=names[kind]
 function item(t,l,p){
   const row=only(e.entries.filter(x=>x.type===t),'ambiguous-menu')
   need(row.parent===p&&row.label==='@guild:'+l&&row.flags===3,'disabled-or-misbound')
   return row.item
 }
 item(type,label,parent?item(parent,root,0):0)
 return {target,type,sequence}
}
function sideMatch(x,b){return x.name===b.name&&x.abbrev===b.abbrev}
function score(e,kind,b,status){
 const rows=decode292(e,kind).rows.flatMap(row=>{
   const {left:l,right:r}=row
   const pair=sideMatch(l,b.actor)&&sideMatch(r,b.partner)?[l,r]:
     sideMatch(r,b.actor)&&sideMatch(l,b.partner)?[r,l]:null
   if(!pair||kind==='ended'&&row.status!==status)return []
   need(row.status===status&&(kind==='active'||row.time.trim()),'status-or-time')
   return [{status,time:row.time,kills:pair.map(x=>x.kills),...(kind==='active'?{enabled:pair.map(x=>x.enabled)}:{})}]
 })
 return only(rows,'missing-or-ambiguous-war')
}

const inputs={name:['create_name','onGuildCreateNameResponse'],abbrev:['create_abbrev','onGuildCreateAbbrevResponse'],
 challenge:['war_enemy_name','onGuildWarEnemyNameResponse']}
const choices={offer:'Offer truce',accept:'Accept truce',surrender:'Surrender'}
function choice(e,step,own,foe,sui){
 const input=Object.hasOwn(inputs,step),yes=step==='disband'
 const {callbacks,prop,take,done,next}=page(e,input?'Script.inputBox':yes?'Script.messageBox':'Script.listBox')
 let value='',row=-1,rows=[]
 if(input&&step!=='challenge'){
   // The script associates the registry *after* showSUIPage. Never infer a target from zero.
   if(e.object==='0')selfPage(e)
   else need(e.object===own.registry&&e.range===16&&same(e.location,[max,max,max]),'registry')
 }else selfPage(e)
 if(input){
   const [key,callback]=inputs[step]
   callbacks(callback,'txtInput','LocalText','cmbInput','SelectedText')
   prop(prompt,'Text','@guild:'+key+'_prompt');prop(title,'Text','@guild:'+key+'_title')
   prop('btnCancel','Text','@cancel');prop('btnOk','Text','@ok')
   for(const [w,v] of [['txtInput','true'],['cmbInput','false']]){
     prop(w,'Enabled',v);prop(w,'Visible',v)
   }
   for(const w of ['txtInput','cmbInput'])prop(w,'MaxLength','127')
   value=step==='challenge'?foe.name:own[step]
 }else if(yes){
   callbacks('onGuildDisbandResponse')
   prop(prompt,'Text','@guild:disband_prompt');prop(title,'Text','@guild:disband_title')
   prop('btnRevert','Enabled','False');prop('btnRevert','Visible','False')
   prop('btnCancel','Text','@no');prop('btnOk','Text','@yes')
 }else{
   const decision=Object.hasOwn(choices,step)
   callbacks(decision?'onGuildWarDecision':'onGuildEnemiesResponse','List.lstList','SelectedRow',title,'Text')
   prop(title,'Text','@guild:enemies_title')
   const p=prop(prompt,'Text')
   prop('btnCancel','Text','@cancel');prop('btnOk','Text','@ok')
   take(1,['List.dataList'])
   while(next()===4){
     const i=String(rows.length)
     take(4,['List.dataList','Name'],[i]);rows.push(prop('List.dataList.'+i,'Text'))
   }
   if(decision){
     const accept=step==='accept'
     const suffix=accept?'The other guild offered a truce. Acceptance ends the war immediately.':
       'An offer cannot be withdrawn. Without acceptance the war ends on the first restart after seven days.'
     need(p==='War with '+foe.name+'. Surrender ends the war immediately.\n'+suffix&&
       same(rows,['Surrender',accept?'Accept truce':'Offer truce']),'decision')
     row=rows.indexOf(choices[step])
   }else{
     need(/^Your guild currently has \d+ members who are enabled for guild war PvP\.\n\n/.test(p)&&
       rows[0]==='@guild:add_enemy','enemies')
     const target=foe.name+' <'+foe.abbrev+'>'
     if(step==='add'){need(rows.length===1,'not-fresh');row=0}
     else if(step==='incoming'){
       const prefix='< '+target+' '
       need(rows.length===2&&rows[1].startsWith(prefix)&&/^\(\d+\)$/.test(rows[1].slice(prefix.length)),'incoming')
       row=1
     }else if(step==='mutual'){
       const prefix='= '+target+' '
       need(rows.length===2&&rows[1].startsWith(prefix)&&
         /^\(\d+\) \(\d+ kills vs \d+ kills(?: - last updated [^\n]+)?\)$/.test(rows[1].slice(prefix.length)),'mutual')
       row=1
     }else{
       // Only the expected partner or an empty list during asynchronous propagation.
       const shown=rows[1],incoming='< '+target+' ',mutual='= '+target+' '
       need(step==='refresh'&&(rows.length===1||rows.length===2&&(
         shown==='> '+target||shown.startsWith(incoming)&&/^\(\d+\)$/.test(shown.slice(incoming.length))||
         shown.startsWith(mutual)&&/^\(\d+\) \(\d+ kills vs \d+ kills(?: - last updated [^\n]+)?\)$/.test(shown.slice(mutual.length)))),'refresh')
       row=-1
     }
   }
 }
 done()
 const state=sui.buildPage(e,undefined,x=>x)
 const cancel=step==='refresh'
 need(!state.view.disabled&&same(state.view.rows,rows),'layout')
 const button=only(state.view.buttons.filter(b=>b.role===(cancel?'cancel':'ok')&&!b.disabled),'button')
 const result=sui.pageValues(state,{event:button.event,row,value})
 need(result.close&&result.index===(cancel?1:0),'response')
 return {page:e.page,index:result.index,values:result.values}
}

const outcomes=['offer','accept','surrender','disband']
function expected(b,kind){
 const a=b.actor.name,z=b.partner.name
 return {
   offer:[a+' offered truce',a+' offered a truce to '+z+'.'],
   accept:[a+' offered truce - accepted',z+' accepted the truce offered by '+a+'.'],
   surrender:[a+' surrendered',a+' surrendered to '+z+'.'],
   disband:[a+' disbanded',a+' disbanded, ending its war with '+z+'.']
 }[kind]
}
const pos=n=>nat(n)&&n>0&&n<=0xffffffff
function validateBinding(b){
 need(pin(b.attempt,32)&&pin(b.generation,64)&&text(b.cluster)&&/^[^.\s]+$/.test(b.cluster),'scope')
 const ids=new Set(),aliases=new Set()
 for(const r of roles){
   const x=b[r]
   need(text(x.peer)&&x.peer&&pos(x.epoch)&&x.guild_id===0&&nat(x.screen_room)&&x.screen_room>0,'founder')
   for(const k of ['owner','registry','inventory','remote','datapad']){
     need(id(x[k])&&!ids.has(x[k]),'object-alias');ids.add(x[k])
   }
   for(const [v,n] of [[x.name,25],[x.abbrev,5]]){
     need(text(v)&&v.length>0&&v.length<=n&&v.trim()===v&&!/[\n<>]/.test(v)&&!aliases.has(v.toLowerCase()),'name')
     aliases.add(v.toLowerCase())
   }
 }
 need(b.actor.peer!==b.partner.peer,'same-peer')
}

// Only returns one-shot descriptors. Live host rechecks ownership, guard and current
// server state synchronously in consent. No send, automatic acceptance or retry.
export function pair292(binding,sui){
 const b=structuredClone(binding)
 validateBinding(b)
 const plans={create:['create','name','abbrev'],declare:['enemies','add','challenge','refresh'],
   join:['enemies','incoming','refresh'],offer:['enemies','mutual','offer'],
   accept:['enemies','mutual','accept'],surrender:['enemies','mutual','surrender'],
   disband:['disband','disband'],active:['active','active'],ended:['ended','ended']}
 const state=Object.fromEntries(roles.map(r=>[r,{cursor:-1,pages:new Set(),seq:new Set()}]))
 let bound=false,held=false,serial=0,phase=0,round=null,transition=null,declared=false,joined=false
 const history=[],wars=new Set()
 function guard(fn){
   need(!held,'held')
   try{return fn()}catch(err){held=true;throw err}
 }
 function bind(receipts){return guard(()=>{
   need(!bound&&same(Object.keys(receipts).sort(),roles),'already-bound')
   for(const r of roles){
     const x=receipts[r]
     need(x.actor===b[r].owner&&x.status==='ready'&&x.recipe==='guild292'&&x.attempt===b.attempt&&
       x.generation===b.generation&&['registry','inventory','remote','datapad','screen_room','guild_id']
       .every(k=>x[k]===b[r][k]),'receipt')
   }
   bound=true;return true
 })}
 const idle=()=>roles.every(r=>!state[r].plan)
 const both=()=>roles.every(r=>state[r].membership&&!state[r].departed)
 function request(role,action,sequence){return guard(()=>{
   need(bound&&roles.includes(role)&&Object.hasOwn(plans,action)&&nat(sequence)&&sequence<=255,'request')
   const s=state[role],next=outcomes[phase]
   need(!s.plan&&!s.seq.has(sequence)&&next,'busy-or-replay')
   if(action==='create')need(!s.created&&!s.membership&&!phase,'already-created')
   else if(Object.hasOwn(tabs,action)){
     need(transition&&action===transition.kind&&!transition[role]&&
       (both()||transition.action==='disband'),'wrong-table')
   }else{
     need(idle()&&both()&&!transition,'pair-busy')
     if(action==='declare')need(role==='actor'&&!round&&!declared&&!joined,'declare')
     else if(action==='join')need(role==='partner'&&declared&&!joined&&!round,'join')
     else need(action===next&&role===(action==='accept'?'partner':'actor')&&round,'wrong-war-action')
   }
   s.seq.add(sequence)
   const target=action==='create'?b[role].registry:b[role].remote
   s.plan={action,sequence,target,steps:[...plans[action]],menu:true}
   return {character:b[role].owner,target,sequence}
 })}
 function membership(role,e){
   const s=state[role],x=b[role],z=state[other(role)].membership
   need(s.created&&!s.membership&&e.name===x.name&&e.abbrev===x.abbrev&&pos(e.guild)&&
     e.joined===true&&e.leader===true&&pos(e.room)&&pos(e.guildRoom)&&e.room!==e.guildRoom&&
     e.path==='SWG.'+b.cluster+'.guild.'+e.guild+'.GuildWar','membership')
   if(z)need(e.guild!==z.guild&&new Set([e.room,e.guildRoom,z.room,z.guildRoom]).size===4,'room-alias')
   s.membership={guild:e.guild,room:e.room,path:e.path,guildRoom:e.guildRoom}
 }
 function mutual(role,e){
   need(both()&&joined&&!round&&!transition&&!state[role].war&&e.mutual===true&&
     e.own===state[role].membership.guild&&e.enemy===state[other(role)].membership.guild&&
     text(e.war)&&e.war.length>0&&!wars.has(e.war),'war-binding')
   state[role].war=e.war
   if(state[other(role)].war){
     need(state[other(role)].war===e.war,'war-mismatch')
     round=e.war;wars.add(round)
   }
 }
 function notice(r,e,cursor){
   const s=state[r],m=s.membership
   const hit=outcomes.find(k=>expected(b,k)[1]===e.text)
   if(!hit&&(!m||e.room!==m.room)){
     need(!roles.some(k=>state[k].membership?.room===e.room),'foreign-room')
     return
   }
   need(m&&!s.departed&&e.from==='SYSTEM'&&e.room===m.room&&text(e.text),'sender-or-room')
   if(!hit){
     // Accept only the optional shared kill's actual two player names from
     // the admitted views. No kill verdict without separate score attribution.
     const a=b.actor,z=b.partner
     need(phase===0&&round&&!transition&&!s.kill&&[a,z].every(x=>text(x.character)&&x.character.length)&&
       a.character!==z.character,'unexpected-notice')
     const winner=roles.find(k=>{
       const x=b[k],y=b[other(k)]
       return e.text===x.character+' ('+x.name+') defeated '+y.character+' ('+y.name+').'
     })
     need(winner,'kill-identity');s.kill={winner,cursor,serial,war:round};return
   }
   need(transition?.action===hit&&!transition.notices[r]&&transition.war===round,'early-or-duplicate')
   transition.notices[r]={cursor,serial,room:e.room}
 }
 function receive(role,f,n){return guard(()=>{
   need(bound&&roles.includes(role)&&n===serial+1,'order')
   const s=state[role],x=b[role],e=f.event
   need(f.actor===x.owner&&f.peer===x.peer&&f.epoch===x.epoch&&nat(f.cursor)&&f.cursor>s.cursor&&
     (f.attempt===undefined||f.attempt===b.attempt)&&(f.generation===undefined||f.generation===b.generation),'stream')
   serial=n;s.cursor=f.cursor
   if(e.type==='membership')membership(role,e)
   else if(e.type==='mutual')mutual(role,e)
   else if(e.type==='departure'){
     need(role==='actor'&&(transition?.action==='disband'||phase===4)&&!s.departed&&
       e.guild===s.membership.guild&&e.room===s.membership.room&&e.left===true,'unexpected-exit')
     s.departed=true
   }else if(e.type==='chat'&&e.kind==='room')notice(role,e,f.cursor)
   else if(e.type==='pageClose'){
     need(s.pages.has(e.page)&&s.pending?.page!==e.page,'closed-current')
   }else{
     const p=s.plan
     need(p&&!s.pending,'unsolicited-ui')
     const step=p.steps[0]
     let result
     if(p.menu)result=menu292(e,p.target,p.sequence,step)
     else{
       need(e.type==='page'&&!s.pages.has(e.page),'stale-page')
       s.pages.add(e.page)
       if(Object.hasOwn(tabs,step)){
         const data=score(e,step,b,expected(b,transition.action)[0])
         transition[role]={data,page:e.page,cursor:f.cursor,serial}
         // Table display only. The host closes it normally, no manufactured row.
         result={page:e.page,display:true}
       }else result=choice(e,step,x,b[other(role)],sui)
     }
     s.pending={role,owner:x.owner,peer:x.peer,epoch:x.epoch,attempt:b.attempt,generation:b.generation,
       action:p.action,step,cursor:f.cursor,serial,war:round,...result}
   }
   return true
 })}
 function pending(role){
   need(!held&&roles.includes(role),'role')
   const p=state[role].pending
   if(!p)return null
   const {values,...metadata}=p
   return structuredClone(metadata)
 }
 function take(role,ticket,consent){return guard(()=>{
   need(roles.includes(role)&&ticket&&same(ticket,pending(role)),'stale-consent')
   const s=state[role],p=s.plan,t=s.pending
   need(t&&t.war===round&&s.cursor===t.cursor&&!s.consenting,'not-current')
   const before=serial
   s.consenting=true
   need(consent(structuredClone(ticket))===true&&before===serial&&s.pending===t&&!held,'not-current')
   s.consenting=false
   s.pending=null;p.steps.shift();p.menu=false
   if(t.step==='challenge')declared=true
   if(t.step==='incoming')joined=true
   if(!p.steps.length){
     s.plan=null
     if(p.action==='create')s.created=true
     if(outcomes.includes(p.action)){
       need(!transition&&both()&&round&&outcomes[phase]===p.action,'event')
       transition={action:p.action,kind:phase===0?'active':'ended',war:round,serial,notices:{}}
     }
   }
   return structuredClone(t)
 })}
 function complete(){
   return transition&&idle()&&roles.every(r=>transition[r]&&transition.notices[r])
 }
 function record(){return guard(()=>{
   need(complete(),'incomplete')
   const t=transition
   need(same(t.actor.data,t.partner.data),'view-difference')
   if(t.action==='accept')need(history[0].war===t.war&&same(history[0].actor.data.kills,t.actor.data.kills),'score-drift')
   if(t.action==='offer'&&(state.actor.kill||state.partner.kill)){
     need(state.actor.kill&&state.partner.kill&&state.actor.kill.winner===state.partner.kill.winner,'kill-asymmetry')
     t.kill={actor:state.actor.kill,partner:state.partner.kill}
   }
   history.push(t);phase++;transition=null
   if(t.kind==='ended'){
     round=null;declared=false;joined=false
     for(const r of roles)state[r].war=null
   }
   return structuredClone(t)
 })}
 function snapshot(){return structuredClone({held,phase,serial,history,transition,
   streams:roles.map(role=>({role,cursor:state[role].cursor,membership:state[role].membership,
     kill:state[role].kill,departed:state[role].departed}))})}
 return Object.freeze({bind,receive,request,pending,take,record,ready:()=>!!(!held&&complete()),snapshot})
}
