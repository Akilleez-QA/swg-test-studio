// Ordinary enrollment on the pinned local service. World verification is
// passive. The worker never selects a character or retries a submission.
import {createHash} from 'node:crypto'
import {createSocket} from 'node:dgram'
import {readFileSync} from 'node:fs'
import {registerHooks} from 'node:module'
import {pathToFileURL} from 'node:url'

const target=Object.freeze({host:'127.0.0.1',port:44453})
const need = ok => { if(!ok) throw new Error('unsupported enrollment') }
const hash = b => createHash('sha256').update(b).digest('hex')
function replace(s,needle,body) {
  need(s.split(needle).length===2)
  return s.replace(needle,body)
}

// The stock selection handoff is only for an existing character. This
// separate method defaults to an empty roster unless explicitly appending.
// The token stays private to this process and can be handed off only once.
export function freshSnapshot(source) {
  source=replace(source,'  #token;', '  #token; #qaStation; #qaName;')
  source=replace(source,'        r.take(4);\n        r.text();',`
        if(this.#accepted)throw new LoginError('account-mismatch');
        this.#qaStation=r.u32();
        this.#qaName=r.text();`)
  return replace(source, '  clear() { this.#token?.fill(0); }', `
  enrollment(username,empty) {
    const snap=this.result();
    if(!this.#token||!snap||!this.#qaStation||this.#qaStation===0xffffffff||
       this.#qaName.toLowerCase()!==username)throw new LoginError('account-mismatch');
    if(empty==='append' && (!Number.isSafeInteger(snap.maxCharacters)||snap.characters.length>=snap.maxCharacters))
      throw new LoginError('account-full');
    if(empty===true && snap.characters.length!==0)throw new LoginError('account-not-empty');
    const galaxy=snap.galaxies[0];
    const gamePort=this.#ports.get(galaxy?.id);
    if(snap.galaxies.length!==1||galaxy.name!=='swg'||galaxy.status!=='Online'||
       ![44463,44464].includes(gamePort))throw new LoginError('galaxy');
    const out={station:this.#qaStation,galaxy:galaxy.id,gamePort,characters:snap.characters};
    if(empty){out.token=this.#token;this.#token=undefined;}
    return out;
  }
  clear() { this.#token?.fill(0); }`)
}

export async function load(library,{ordinaryWorld=false}={}) {
  need(typeof ordinaryWorld==='boolean')
  const base=pathToFileURL(library+'/')
  const hashes=JSON.parse(readFileSync(new URL('swg_test_studio/parity_modules.json',import.meta.url)))
  const files=new Map()
  for (const [path,h] of Object.entries(hashes)) {
    const url=new URL(path,base), bytes=readFileSync(url)
    need(hash(bytes)===h)
    let source=bytes.toString('utf8')
    if(ordinaryWorld&&(path==='lib/game-peer.js'||path==='lib/udp.js')){
      const {ordinaryTransportSource}=await import('../swg_test_studio/ordinary_world.mjs')
      source=ordinaryTransportSource(path,source)
    }
    if(ordinaryWorld&&path==='lib/dialogues.js'){
      // The displayed token rotates before queueing. Carry the selected token
      // only alongside the original response packet, without changing its bytes.
      source=replace(source,'#queue(kind,session,packet,now) {','#queue(kind,session,packet,now,response) {')
      source=replace(source,'this.#send(packet(sequence));','this.#send(packet(sequence),response);')
      source=replace(source,'wire.answerConversation(this.#actor.id,n,index),now);',
        'wire.answerConversation(this.#actor.id,n,index),now,{id:npc.id,life:npc.life,token,index});')
    }
    if(ordinaryWorld&&path==='lib/world.js'){
      const {ordinaryWorldSource}=await import('../swg_test_studio/ordinary_world.mjs')
      const {install1596}=await import('../swg_test_studio/sync1596.mjs')
      source=install1596(ordinaryWorldSource(source))
      source=replace(source,'const send = packet => this.#peer.send(packet);',
        'const send = (packet,response) => this.#peer.send(packet,response);')
    }
    // Preserve the fields stock details() consumed but discarded. The
    // source is hash checked above. No changes to the installed web client.
    if(path==='lib/world-messages.js'){
      source=replace(source,'else if (field === 4 || field === 5) body.u32();',`
      else if (field===4) fields.pvpFaction=body.u32();
      else if (field===5) fields.pvpType=body.int();`)
      source=replace(source,'else if (creature && [9,15,19,20].includes(field)) body.int();',`
      else if (creature && field===20) fields.performanceType=body.int();
      else if (creature && field===19) fields.performanceStart=body.int();
      else if (creature && field===15) fields.guildId=body.int();
      else if (creature && field===9) body.int();`)
      source=replace(source,'else if (creature && [12,13,16,17].includes(field)) body.take(8);',`
      else if (creature && field===13) fields.group=body.id();
      else if (creature && field===12) fields.weapon=body.id();
      else if (creature && field===16) fields.lookAt=body.id();
      else if (creature && field===17) fields.intendedTarget=body.id();`)
      source=replace(source,'else if (creature && field===14) { body.take(8); body.text(); body.take(8); }',
        'else if (creature && field===14) { fields.inviter=body.id(); body.text(); body.take(8); }')
    }
    if(path==='lib/login.js')source=freshSnapshot(source)
    if(path==='lib/exchange.js'){
      // Preserve local OS denial separately from a server rejection. Retain
      // only a bounded category, never account, payload, address or text.
      source=replace(source,"socket.on('error', () => finish(new LoginError('offline')));",
        "socket.on('error', e => finish(new LoginError(['EACCES','EPERM','ERR_ACCESS_DENIED'].includes(e?.code)?'denied':'offline')));")
      source=replace(source,
        'if (result) finish(null, selection ? roster.handoff(selection, target.gamePort) : result);',
        "if (result) finish(null, typeof selection==='function' ? selection(roster) : roster.enrollment(credentials.username,selection==='empty'));")
    }
    files.set(url.href,source)
  }
  // Keep the enrollment adapter out of the stock World module cache.
  const tag=ordinaryWorld?'?studio-ordinary-world':'?studio-enrollment'
  const hooks=registerHooks({
    resolve(specifier,ctx,next){
      const resolved=next(specifier,ctx)
      if(ctx.parentURL?.endsWith(tag)&&!resolved.url.startsWith('node:')){
        need(files.has(resolved.url))
        return {...resolved,url:resolved.url+tag}
      }
      return resolved
    },
    load(url,ctx,next){
      if(!url.endsWith(tag))return next(url,ctx)
      const source=files.get(url.slice(0,-tag.length))
      need(source)
      return {format:'module',source,shortCircuit:true}
    }
  })
  try{
    const [{exchange},{GamePeer},{authenticate,parseWorld,movement,menuRequest,pageResponse,attributeRequest},{opcode,Reader,LoginSnapshot},{buildPage,pageValues},{ItemTemplates},{readPool,mergePool},{Strings}]=await Promise.all(
      ['exchange','game-peer','world-messages','login','sui','inventory','status','strings'].map(f=>import(new URL('lib/'+f+'.js'+tag,base))))
    need(typeof LoginSnapshot.prototype.enrollment==='function')
    const client={Strings,exchange,GamePeer,authenticate,movement,opcode,Reader,LoginSnapshot,parseWorld,menuRequest,pageResponse,buildPage,pageValues,ItemTemplates,attributeRequest,readPool,mergePool}
    if(ordinaryWorld)client.World=(await import(new URL('lib/world.js'+tag,base))).World
    return client
  }finally{hooks.deregister()}

}

const human='object/creature/player/human_male.iff'
const medic=['medic_1a','science_medic','class_medic_phase1_novice']
const ordinary=[null,'combat_marksman','class_commando_phase1_novice']
const presets=new Map([
  ['Controller-P03-727',medic],
  ['Controller-P02-89',['force_sensitive_1a','combat_marksman','class_forcesensitive_phase1_novice']],
  ['W3-1002-scout',ordinary],
  ['Controller-P01-77',ordinary]
])
const le=(n,size=4)=>{const b=Buffer.alloc(size);b.writeUIntLE(n,0,size);return b}
const text=s=>Buffer.concat([le(s.length,2),Buffer.from(s,'ascii')])
const wide=s=>Buffer.concat([le(s.length),Buffer.from(s,'utf16le')])

// Each E825 role uses an existing stock starter. Its creation cannot
// establish current alignment, progression, eligibility or quest state.
function starter(ticket) {
  if(ticket.id==='Controller-P09-400'){
    need(ticket.tester==='W2'&&ticket.recipe==='burst400'&&['actor','partner'].includes(ticket.role))
    return ticket.role==='actor'?medic:ordinary
  }
  if(ticket.id==='Controller-P09-68'){
    need(ticket.tester==='W7'&&ticket.role==='actor'&&
         ['cache68imperial','cache68rebel'].includes(ticket.recipe))
    return ordinary
  }
  need(!Object.hasOwn(ticket,'role'))
  return presets.get(ticket.id)
}

// ClientCentralMessages.cpp (d0cd99e) uses registration order, not the
// constructor argument order. Legacy starters keep the tutorial flag off.
function request(ticket,name,opcode,choice) {
  const [template,profession,skill]=choice ? [choice.roadmap,choice.starter,choice.skill] : starter(ticket)
  need(template===ticket.profession && /^[A-Z][a-z]{9}$/.test(name))
  const scale=Buffer.alloc(4);scale.writeFloatLE(1)
  return Buffer.concat([le(14,2),le(opcode('ClientCreateCharacter')),text(''),wide(name),
    text(choice?.body??human),text('mos_eisley'),text(''),text(''),text(profession),Buffer.of(0),
    scale,wide(''),Buffer.of(choice?.useNewbieTutorial===true?1:0),text(template??'commando_1a'),text(skill)])
}

const blocked=reason=>({status:'blocked',reason})
const uncertain=reason=>({status:'uncertain',reason})
const valid=({expires})=>Number.isSafeInteger(expires)&&expires*1000>Date.now()

// Exactly one submission per authorized owner. Never select a character.
export function enroll(data,client) {
  return submit(data,client,null,()=>true)
}

// The existing host owns authorization and one-shot account allocation. Never
// allow a queue field to change the legacy enrollment branch or its grants.
function rosterKey(rows,galaxy){
  const ids=new Set()
  return JSON.stringify(rows.map(({id,name,template,galaxyId,type})=>{
    need(galaxyId===galaxy&&BigInt(id)>1n&&!ids.has(id))
    ids.add(id)
    return JSON.stringify([id,name,template,galaxyId,type])
  }).sort())
}

export async function createOrdinary(input, client, {catalog,current,signal,roster,useNewbieTutorial,availableScenes}={}) {
  let choice,grant
  try {
    need(input.roster===roster&&(roster===undefined||roster==='append'))
    const {username,name,expires,role,settings}=input
    if(Object.hasOwn(settings,'level'))return blocked('level-setting-unavailable')
    need(Object.keys(settings).every(k=>['profession','species','sex','expectedLevel','useNewbieTutorial'].includes(k)))
    const tutorial=settings.useNewbieTutorial
    need(tutorial===undefined||(Object.hasOwn(settings,'useNewbieTutorial')&&typeof tutorial==='boolean'))
    need(tutorial===useNewbieTutorial)
    if(tutorial)need(Array.isArray(availableScenes)&&availableScenes.includes('tutorial'))
    const {species,sex,profession,expectedLevel}=settings
    const key=x=>typeof x==='string'&&/^[a-z][a-z0-9_]{0,47}$/.test(x)
    const path=profession==='jedi'?'force_sensitive':profession
    need(typeof role==='string'&&/^[A-Za-z][A-Za-z0-9_-]{0,47}$/.test(role)&&key(path)&&key(species)&&['male','female'].includes(sex)&&
      Object.hasOwn(catalog.species,species)&&catalog.species[species].includes(sex)&&
      Object.hasOwn(catalog.professions,path)&&typeof current==='function')
    need(expectedLevel===undefined||(Number.isInteger(expectedLevel)&&catalog.levels.includes(expectedLevel)))
    const {roadmap,starter,skill}=catalog.professions[path]
    need([roadmap,starter,skill].every(key))
    choice=Object.freeze({body:'object/creature/player/'+species+'_'+sex+'.iff',roadmap,starter,skill,
      ...(tutorial===undefined?{}:{useNewbieTutorial:tutorial})})
    grant=Object.freeze({username,name,role,expires,species,sex,profession,expectedLevel,...choice})
  }catch{return blocked('unsupported')}
  const {username,name,expires}=grant
  const authorized=()=>{
    try{return !signal?.aborted && (!useNewbieTutorial||availableScenes.includes('tutorial')) && current(grant)===true}catch{return false}
  }
  const append=roster==='append'
  if(append)grant=Object.freeze({...grant,roster})
  const select=append?snapshot=>{
    need(authorized()&&snapshot instanceof client.LoginSnapshot)
    const view=snapshot.enrollment(username.toLowerCase(),false)
    rosterKey(view.characters,view.galaxy)
    need(!view.characters.some(row=>row.name.toLowerCase()===name.toLowerCase()))
    grant=Object.freeze({...grant,station:view.station,galaxy:view.galaxy,
      existing:Object.freeze(view.characters.map(c=>c.id))})
    need(authorized())
    return snapshot.enrollment(username.toLowerCase(),'append')
  }:undefined
  const outcome=await submit({username,name,ticket:{profession:choice.roadmap,expires}},client,choice,authorized,signal,select)
  if(outcome.status!=='created')return outcome
  const receipt=Object.freeze({status:'created',characterId:outcome.characterId,created_ms:outcome.created_ms,
    species:grant.species,sex:grant.sex,rosterConfirmed:true,requestedRoadmap:choice.roadmap,
    ...tutorialSelection(grant),expectedLevel:grant.expectedLevel,verified:false})
  receipts.add(receipt)
  handoffs.set(receipt,{grant,authorized,current,prior:outcome.prior,station:outcome.station,galaxy:outcome.galaxy})
  return receipt
}

function tutorialSelection(scope){
  return scope.useNewbieTutorial===undefined?{}:{useNewbieTutorial:scope.useNewbieTutorial}
}

const receipts=new WeakSet(),handoffs=new WeakMap(),appended=new WeakMap()

// Private in-process handoff only. No credentials or station in the public
// receipt. Only the original authorized host can consume the binding once.
export function takeEnrollment(receipt, current) {
  const row=handoffs.get(receipt)
  need(row&&receipts.has(receipt)&&row.current===current&&valid(row.grant)&&row.authorized())
  handoffs.delete(receipt)
  const {username,name,role,expires,body,roadmap}=row.grant
  const binding=Object.freeze({username,name,role,expires,body,roadmap,station:row.station,galaxy:row.galaxy,
    ...tutorialSelection(row.grant),characterId:receipt.characterId,created_ms:receipt.created_ms})
  if(row.prior!==undefined)appended.set(binding,row.prior)
  return binding
}

// Integrate into the independently approved World login. The host must
// authenticate the private binding and this session before consuming its token.
// A new login snapshot is required each time, including after ordinary logout.
export function bindWorld(binding,snapshot,client,current,{registered=false,expectedLevel,expectedRoadmap}={}){
  const {username,name,characterId,station,galaxy,body,roadmap}=binding
  need(valid(binding)&&current(binding)===true&&snapshot instanceof client.LoginSnapshot)
  const roster=snapshot.enrollment(username.toLowerCase(),false)
  const matches=roster.characters.filter(row=>row.id===characterId)
  const actor=matches[0]
  need(roster.station===station&&roster.galaxy===galaxy&&matches.length===1&&
    (appended.has(binding)?
      appended.get(binding)===rosterKey(roster.characters.filter(c=>c.id!==characterId),galaxy):
      registered||roster.characters.length===1)&&
    actor.id===characterId&&actor.name===name&&actor.type==='Normal'&&actor.galaxyId===galaxy&&
    [client.opcode(body),client.opcode(body.replace('/player/', '/player/shared_'))].includes(actor.template))
  const receipt=Object.freeze({...tutorialSelection(binding),characterId,requestedRoadmap:expectedRoadmap??roadmap,expectedLevel,rosterConfirmed:true})
  receipts.add(receipt)
  const observation=observeOrdinary(receipt,client)
  const handoff=snapshot.handoff({id:characterId,galaxyId:galaxy},roster.gamePort)
  return {handoff,observation}
}

// Only for an existing private tester profile. A missing actor, mismatch or
// refusal never falls back to enrollment. Run once per approved World session.
export async function loginRegistered({profile,role,expires,previous,transition},client,{catalog,current,signal}){
  const {username,characterId,scene}=profile
  let expected=previous
  if(transition!==undefined){
    const {before,after}=transition
    need(before.sex===after.sex)
    for(const side of [before,after]){
      need(catalog.species[side.species]?.includes(side.sex)&&
        side.body==='object/creature/player/'+side.species+'_'+side.sex+'.iff'&&
        Object.hasOwn(catalog.professions,side.profession)&&
        catalog.professions[side.profession].roadmap===side.roadmap&&
        Number.isInteger(side.level)&&catalog.levels.includes(side.level))
    }
    if(previous)need(previous.body===after.body&&previous.roadmap===after.roadmap&&previous.level===after.level)
    expected=Object.freeze({...previous,body:after.body,level:previous?after.level:before.level,
      roadmap:previous?after.roadmap:before.roadmap})
  }
  const scope=Object.freeze({username,characterId,scene,role,expires})
  const active=()=>valid(scope)&&!signal?.aborted&&current(scope)===true
  need(typeof username==='string'&&/^[a-zA-Z0-9_-]{1,64}$/.test(username)&&
    typeof characterId==='string'&&/^[1-9][0-9]{0,18}$/.test(characterId)&&
    BigInt(characterId)>1n&&BigInt(characterId)<2n**63n&&
    typeof scene==='string'&&/^[a-z][a-z0-9_]{0,63}$/.test(scene)&&
    typeof role==='string'&&/^[A-Za-z][A-Za-z0-9_-]{0,47}$/.test(role)&&active())
  if(previous)need(previous.username===username&&previous.characterId===characterId&&
    previous.role===role&&previous.scene===scene&&Number.isInteger(previous.level)&&
    previous.level>=1&&previous.level<=90&&typeof previous.roadmap==='string'&&previous.roadmap)
  return client.exchange(target,{username},{signal,selection(snapshot){
    need(active()&&snapshot instanceof client.LoginSnapshot)
    const {characters,station,galaxy}=snapshot.enrollment(username.toLowerCase(),false)
    const actors=characters.filter(row=>row.id===characterId)
    need(actors.length===1&&actors[0].type==='Normal'&&actors[0].galaxyId===galaxy)
    const {template,name}=actors[0],bodies=[]
    for(const [species,sexes] of Object.entries(catalog.species))for(const sex of sexes){
      const body='object/creature/player/'+species+'_'+sex+'.iff'
      if([client.opcode(body),client.opcode(body.replace('/player/','/player/shared_'))].includes(template))
        bodies.push(body)
    }
    need(bodies.length===1&&(!expected||bodies[0]===expected.body))
    const binding=Object.freeze({...scope,name,station,galaxy,body:bodies[0]})
    if(previous)need(['name','station','galaxy','body'].every(k=>binding[k]===previous[k]))
    need(active()&&current(binding)===true)
    const session=bindWorld(binding,snapshot,client,()=>active(),{registered:true,
      expectedLevel:expected?.level,expectedRoadmap:expected?.roadmap})
    return {binding,...session}
  }})
}

// PlayerObject baseline 3, including the inherited Object and Intangible fields.
function readRoadmap(r,delta){
  const n=r.u16(),seen=new Set()
  need(delta?n>0&&n<=20:n===20)
  let roadmap
  for(let i=0;i<n;i++){
    const f=delta?r.u16():i
    need(f<20&&!seen.has(f));seen.add(f)
    if(f===0)r.float()
    else if(f===1){r.text();r.u32();r.text()}
    else if(f===2)r.take(2*r.u32())
    else if(f===5||f===6){
      const size=r.int()
      need(size>=0&&size<=Math.floor((r.packet.length-r.pos)/4))
      r.take(4*size)
    }else if(f===7)r.text()
    else if(f===11){
      const name=r.text()
      need(/^[a-z0-9_]+$/.test(name))
      roadmap=name
    }else if(f===14)r.take(8)
    else if(f===16||f===17){
      const bytes=r.int(),bits=r.int()
      need(bits>=0&&bytes===Math.ceil(bits/8))
      r.take(bytes)
    }else if(f>=18)need(r.byte()<=1)
    else r.int()
  }
  need(r.pos===r.packet.length)
  return roadmap
}

// Attach before scene start to the host's separately approved World stream.
// This reader is passive. It never initiates a selection or sends a packet.
export function observeOrdinary(receipt,{Reader,opcode,parseWorld}) {
  need(receipts.delete(receipt))
  const actor=receipt.characterId, players=new Map()
  const path='object/player/shared_player.iff', crc=opcode(path)
  const base=opcode('BaselinesMessage'),delta=opcode('DeltasMessage')
  let scene=false,ready=false,owner,level,result,ended=false
  function receive(packet){
    const e=parseWorld(packet,{id:actor})
    if(e?.type==='scene'){
      need(!scene)
      scene=e.scene
    }
    if(e?.type==='logout')need(false)
    if(!scene)return
    if(e?.id===actor){
      if(e.type==='object')need(e.present)
      if(e.type==='baselines')ready=true
    }
    if(e?.type==='object'&&(players.has(e.id)||e.template===path||e.template===crc)){
      need(e.id!==owner&&e.id!==actor&&players.size<512)
      players.set(e.id,{invalid:players.has(e.id)||!e.present})
    }
    const player=players.get(e?.id)
    if(player&&e.type==='parent'){
      if(e.parent===actor){
        need(!player.invalid&&(!owner||owner===e.id)&&(!player.parent||player.parent===actor))
        owner=e.id
      }else need(e.id!==owner)
      player.parent=e.parent
    }
    if(player&&e.type==='baselines')player.ready=true
    const op=packet.readUInt32LE(2)
    if(op!==base&&op!==delta)return
    const id=String(packet.readBigInt64LE(6)),p=players.get(id)
    if(id===actor&&packet[18]===6){
      need(packet.readUInt16LE(0)===5&&packet.toString('latin1',14,18)==='OERC'&&
        packet.readUInt32LE(19)===packet.length-23)
      const value=e?.fields?.level
      if(op===base||value!==undefined){
        need((op===base)===(level===undefined)&&Number.isInteger(value)&&value>=1&&value<=90)
        level=value
      }
    }
    if(!p||p.invalid||p.parent&&p.parent!==actor||packet[18]!==3)return
    try{
      need(packet.readUInt16LE(0)===5&&packet.toString('latin1',14,18)==='YALP'&&
        packet.readUInt32LE(19)===packet.length-23&&(op===base)===(p.roadmap===undefined))
      const value=readRoadmap(new Reader(packet.subarray(23)),op===delta)
      if(value!==undefined)p.roadmap=value
    }catch{
      p.invalid=true
      need(id!==owner)
    }
  }
  function read(){
    if(result)return result
    const p=players.get(owner)
    if(!ready||!level||!p?.ready||!p.roadmap)return {status:'pending',verified:false}
    const verified=(!receipt.useNewbieTutorial||scene==='terrain/tutorial.trn'||scene==='tutorial')&&
      (receipt.requestedRoadmap===undefined||p.roadmap===receipt.requestedRoadmap)&&
      (receipt.expectedLevel===undefined||receipt.expectedLevel===level)
    return result=Object.freeze({...receipt,status:verified?'verified':'mismatch',verified,
      scene,level,roadmap:p.roadmap})
  }
  // Keep the original login receipt immutable while following owner deltas.
  function current(){
    need(!ended)
    const p=players.get(owner)
    return {characterId:actor,level:ready?level??null:null,roadmap:p?.ready?p.roadmap??null:null}
  }
  return Object.freeze({read,current,raw(packet){
    if(!ended){
      try{receive(packet)}catch{ended=true;result??=Object.freeze({status:'invalid',verified:false})}
    }
    return read()
  },close(){
    ended=true
    return result??=Object.freeze({status:'incomplete',verified:false})
  }})
}

async function submit({username,name,ticket},{exchange,GamePeer,authenticate,opcode,Reader},choice,current,signal,select) {
  let packet,login
  if(!current())return blocked('permission')
  if (!valid(ticket))return blocked('expired')
  try {
    need(select ? typeof username==='string'&&/^[A-Za-z0-9_-]{1,15}$/.test(username) : /^qa[0-9a-z]{13}$/.test(username))
    packet=request(ticket,name,opcode,choice)
  } catch {return blocked('unsupported')}
  try {
    login=await exchange(target,{username},{selection:select??'empty',signal})
    if(!select&&login.characters.length){login.token?.fill(0);return blocked('account-not-empty')}
    if(![44463,44464].includes(login.gamePort)||!login.token?.length||!login.station){
      login.token?.fill(0)
      return blocked('authentication')
    }
  } catch(e) {
    const code=e?.code
    if(['account-full','account-not-empty','account-mismatch','galaxy'].includes(code))return blocked(code)
    if(['EPERM','EACCES','ERR_ACCESS_DENIED','denied'].includes(code))return blocked('login-denied')
    if(['ECONNREFUSED','ENETUNREACH','EHOSTUNREACH','offline'].includes(code))return blocked('login-offline')
    const known=['invalid','version','rejected','closed','incomplete','protocol','cancelled']
    return blocked('login-'+(known.includes(code)?code:'unexpected'))
  }
  let started=false
  const fail=reason=>started?uncertain(reason):blocked('authentication')
  try {
    if(!current())return blocked('permission')
    if(!valid(ticket))return blocked('expired')
    const ack=await new Promise(resolve=>{
      let peer,done=false,authenticated=false,terminal=false
      const end=value=>{
        if(done)return
        done=true
        clearTimeout(timer)
        signal?.removeEventListener('abort',cancel)
        try{peer?.close()}catch{value=fail('peer')}
        resolve(value)
      }
      const response=value=>{
        if(terminal)return end(uncertain('protocol'))
        terminal=true
        // Complete the current reliable delivery batch before accepting it.
        setImmediate(()=>end(value))
      }
      // Authorization expiry is a hard boundary. A responsive GamePeer
      // completes on its reply, transport failure or explicit cancellation.
      const cancel=()=>end(started?uncertain('peer'):blocked('permission'))
      let timer
      function expire(){
        const left=ticket.expires*1000-Date.now()
        if(left<=0)return end(started?uncertain('timeout'):blocked('expired'))
        timer=setTimeout(expire,Math.min(left,2147483647))
      }
      expire()
      if(done)return
      if(signal?.aborted)return cancel()
      signal?.addEventListener('abort',cancel,{once:true})
      try {
        peer=new GamePeer({host:target.host,gamePort:login.gamePort},{
          open() {
            if(done)return
            if(authenticated||!current()||!valid(ticket))return end(fail('protocol'))
            authenticated=true
            peer.send(authenticate(login.token))
            login.token.fill(0)
          },
          receive(packetIn) {
            if(done)return
            try{
              need(authenticated)
              const r=new Reader(packetIn), count=r.u16(), op=r.u32()
              if(!valid(ticket))return end(started?uncertain('timeout'):blocked('expired'))
              if(op===opcode('ClientPermissionsMessage')){
                need(!started&&count===6&&packetIn.length===11)
                const [allowed,regular,jedi,skip,admin]=r.take(5)
                if(allowed!==1||regular!==1||jedi>1||skip>1||(!choice?.useNewbieTutorial&&skip!==1)||admin!==0)
                  return end(blocked('permission'))
                if(!current())return cancel()
                started=true
                peer.send(packet)
              }else if(op===opcode('ClientCreateCharacterSuccess')){
                need(started&&count===2&&packetIn.length===14)
                const id=r.id()
                need(BigInt(id)>1n&&BigInt(id)<2n**63n)
                response({id,at:Date.now()})
              }else if(op===opcode('ClientCreateCharacterFailed')){
                need(started&&count===3&&r.wide()===name)
                r.text();r.u32();r.text()
                need(r.pos===packetIn.length)
                response({status:'rejected',reason:'creation-refused'})
              }else if(['ErrorMessage','CmdStartScene','LoginIncorrectClientId','LogoutMessage']
                .some(k=>op===opcode(k)))end(fail('protocol'))
            }catch{end(fail('protocol'))}
          },
          fail(){end(fail('network'))}
        })
      }catch{end(fail('peer'))}
    })
    if(ack.status)return ack
    if(!valid(ticket)||!current())return uncertain('timeout')
    const next=await exchange(target,{username},{selection:'confirm',signal})
    const actor=next.characters.find(c=>c.id===ack.id)
    const prior=select?rosterKey(login.characters,login.galaxy):undefined
    if(select&&(login.characters.some(c=>c.id===ack.id)||
      rosterKey(next.characters.filter(c=>c.id!==ack.id),next.galaxy)!==prior))return uncertain('roster')
    const body=choice?.body??human
    if(!valid(ticket)||!current()||next.station!==login.station||next.galaxy!==login.galaxy||
        next.characters.length!==login.characters.length+1||!actor||actor.id!==ack.id||actor.galaxyId!==next.galaxy||
        actor.name!==name||actor.type!=='Normal'||(!choice&&actor.species!=='Human')||
        ![opcode(body),opcode(body.replace('/player/', '/player/shared_'))].includes(actor.template))
      return uncertain('roster')
    return {status:'created',verified:true,characterId:actor.id,created_ms:ack.at,
      ...(choice?{prior,station:login.station,galaxy:login.galaxy}:{})}
  } catch {return fail('roster')}
  finally {login.token.fill(0)}
}

// Local UDP connect sets a peer in the kernel. No send, handshake, login,
// request or profile. Failures here leave the assignment unspent.
export async function localRoute(open=createSocket){
  return await new Promise(resolve=>{
    let s,done=false
    const finish=e=>{
      if(done)return
      done=true
      try{s?.close()}catch{}
      resolve(!e?'ready':['EPERM','EACCES','ERR_ACCESS_DENIED'].includes(e.code)?'denied':'unavailable')
    }
    try {
      s=open('udp4')
      s.once('error',finish)
      s.connect(target.port,target.host,()=>finish())
    }catch(e){finish(e)}
  })
}

if(import.meta.main && process.argv[2]==='--local-route'){
  process.stdout.write(await localRoute())
}else if(import.meta.main) {
  let out=blocked('library')
  try {
    const data=JSON.parse(readFileSync(0,'utf8'))
    const lib=await load(data.library)
    out=uncertain('protocol')
    out=await enroll(data,lib)
  } catch {}
  process.stdout.write(JSON.stringify(out))
}
