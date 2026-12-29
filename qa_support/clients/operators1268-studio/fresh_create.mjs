// One C766 ordinary enrollment on the pinned local service. This worker
// has no World, SelectCharacter, commands, movement or retry path.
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
// separate method requires a fresh empty roster on the same online galaxy.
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
    if(empty && snap.characters.length!==0)throw new LoginError('account-not-empty');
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

export async function load(library) {
  const base=pathToFileURL(library+'/')
  const hashes=JSON.parse(readFileSync(new URL('swg_test_studio/parity_modules.json',import.meta.url)))
  const files=new Map()
  for (const [path,h] of Object.entries(hashes)) {
    const url=new URL(path,base), bytes=readFileSync(url)
    need(hash(bytes)===h)
    let source=bytes.toString('utf8')
    if(path==='lib/login.js')source=freshSnapshot(source)
    if(path==='lib/exchange.js'){
      // Preserve local OS denial separately from a server rejection. Retain
      // only a bounded category, never account, payload, address or text.
      source=replace(source,"socket.on('error', () => finish(new LoginError('offline')));",
        "socket.on('error', e => finish(new LoginError(['EACCES','EPERM','ERR_ACCESS_DENIED'].includes(e?.code)?'denied':'offline')));")
      source=replace(source,
        'if (result) finish(null, selection ? roster.handoff(selection, target.gamePort) : result);',
        "if (result) finish(null, roster.enrollment(credentials.username,selection==='empty'));")
    }
    files.set(url.href,source)
  }
  const hooks=registerHooks({load(url,ctx,next) {
    if(url.startsWith('node:'))return next(url,ctx)
    need(files.has(url))
    return {format:'module',source:files.get(url),shortCircuit:true}
  }})
  const [{exchange},{GamePeer},{authenticate},{opcode,Reader,LoginSnapshot}]=await Promise.all(
    ['exchange','game-peer','world-messages','login'].map(f=>import(new URL('lib/'+f+'.js',base))))
  hooks.deregister()
  return {exchange,GamePeer,authenticate,opcode,Reader,LoginSnapshot}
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
import {starter1041} from '../draft1040/smuggler_birth1041.mjs'
import {starter1049} from '../draft1049/birth1049.mjs'
import {birth1198} from './birth1198.mjs'
function starter(ticket) {
  if(ticket.id==='Controller-P05-687'||ticket.recipe==='smuggler687')return starter1041(ticket)
  if(ticket.id==='P20-79-HUNT'||ticket.recipe==='hunt79')return starter1049(ticket)
  if(ticket.id==='Controller-P14-769'||ticket.recipe==='market769'){
    need(ticket.id==='Controller-P14-769'&&ticket.tester==='W7'&&ticket.recipe==='market769'&&ticket.profession===null&&
      Object.keys(ticket).sort().join(',')==='expires,id,profession,recipe,tester')
    return ordinary
  }
  if(ticket.id==='Controller-P06-403'){
    need(ticket.tester==='W8'&&ticket.recipe==='medic403'&&!Object.hasOwn(ticket,'role'))
    return medic
  }
  if(ticket.id==='Controller-P07-407'){
    need(ticket.tester==='W3'&&ticket.recipe==='medic407'&&!Object.hasOwn(ticket,'role'))
    return medic
  }
  if(ticket.id==='Controller-P09-400'){
    need(ticket.tester==='W2'&&['burst400','burst400out'].includes(ticket.recipe)&&['actor','partner'].includes(ticket.role))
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
// constructor argument order. All are regular, non-tutorial starters.
function request(ticket,name,opcode) {
  const [template,profession,skill]=starter(ticket)
  need(template===ticket.profession && /^[A-Z][a-z]{9}$/.test(name))
  const scale=Buffer.alloc(4);scale.writeFloatLE(1)
  return Buffer.concat([le(14,2),le(opcode('ClientCreateCharacter')),text(''),wide(name),
    text(human),text('mos_eisley'),text(''),text(''),text(profession),Buffer.of(0),
    scale,wide(''),Buffer.of(0),text(template??'commando_1a'),text(skill)])
}

const blocked=reason=>({status:'blocked',reason})
const uncertain=reason=>({status:'uncertain',reason})
const valid=({expires})=>Number.isSafeInteger(expires)&&expires*1000>Date.now()

// A862. Match the complete canonical named StringId, including index zero.
// Never forward a dynamic name-rule key, localized text or an indexed alias.
const refusals=new Map([
  ['name_declined_empty','name-empty'],
  ['name_declined_racially_inappropriate','name-species-rule'],
  ['name_declined_in_use','name-in-use'],
  ['name_declined_retry','creation-pending'],
  ['name_declined_too_fast','creation-cooldown'],
  ['name_declined_no_template','template-missing'],
  ['name_declined_not_creature_template','template-not-creature'],
  ['name_declined_cant_create_avatar','template-not-creatable'],
  ['name_declined_not_authorized_for_species','species-permission'],
  ['name_declined_internal_error','internal'],
  ['name_declined_syntax','name-syntax'],
  ['name_declined_fictionally_inappropriate','name-fiction-rule'],
  ['name_declined_profane','name-profanity'],
  ['name_declined_reserved','name-reserved'],
  ['name_declined_no_name_generator','name-generator-unavailable']
])
function refusal(table,key){
  if(table==='ui')return refusals.get(key)
  if(table==='shared'&&key==='character_create_failed_bad_location')return 'starting-location'
}

// Exactly one submission per authorized owner. Never select a character.
export async function enroll({username,name,ticket},{exchange,GamePeer,authenticate,opcode,Reader}) {
  let packet,login,birth
  if (!valid(ticket))return blocked('expired')
  try {
    need(/^qa[0-9a-z]{13}$/.test(username))
    if(['Controller-P13-367','Controller-P13-219'].includes(ticket.id)||
       ['entertainer367','chronicles219'].includes(ticket.recipe)){
      // The P13 adapter consumes the actual empty roster and permissions
      // together. Only the case selects the Human or Sullustan preset.
      birth=birth1198(ticket,name,opcode)
    }else packet=request(ticket,name,opcode)
  } catch {return blocked('unsupported')}
  try {
    login=await exchange(target,{username},{selection:'empty'})
    if(login.characters.length)return blocked('account-not-empty')
    if(![44463,44464].includes(login.gamePort)||!login.token?.length||!login.station)
      return blocked('authentication')
  } catch(e) {
    const code=e?.code
    if(['account-not-empty','account-mismatch','galaxy'].includes(code))return blocked(code)
    if(['EPERM','EACCES','ERR_ACCESS_DENIED','denied'].includes(code))return blocked('login-denied')
    if(['ECONNREFUSED','ENETUNREACH','EHOSTUNREACH','offline'].includes(code))return blocked('login-offline')
    const known=['invalid','version','rejected','closed','incomplete','protocol','cancelled']
    return blocked('login-'+(known.includes(code)?code:'unexpected'))
  }
  let started=false
  const fail=reason=>started?uncertain(reason):blocked('authentication')
  try {
    if(!valid(ticket))return blocked('expired')
    const ack=await new Promise(resolve=>{
      let peer,done=false,authenticated=false,terminal=false
      const end=value=>{
        if(done)return
        done=true
        clearTimeout(timer)
        try{peer?.close()}catch{value=fail('peer')}
        resolve(value)
      }
      const response=value=>{
        if(terminal)return end(uncertain('protocol'))
        terminal=true
        // Complete the current reliable delivery batch before accepting it.
        setImmediate(()=>end(value))
      }
      const timer=setTimeout(()=>end(fail('timeout')),Math.min(18000,ticket.expires*1000-Date.now()))
      try {
        peer=new GamePeer({host:target.host,gamePort:login.gamePort},{
          open() {
            if(done)return
            if(authenticated||!valid(ticket))return end(fail('protocol'))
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
                if(allowed!==1||regular!==1||jedi>1||skip!==1||admin!==0)
                  return end(blocked('permission'))
                if(birth)packet=birth.request(login,packetIn)
                started=true
                peer.send(packet)
              }else if(birth&&(op===opcode('ClientCreateCharacterSuccess')||op===opcode('ClientCreateCharacterFailed'))){
                need(started)
                response(birth.response(packetIn))
              }else if(op===opcode('ClientCreateCharacterSuccess')){
                need(started&&count===2&&packetIn.length===14)
                const id=r.id()
                need(BigInt(id)>1n)
                response({id,at:Date.now()})
              }else if(op===opcode('ClientCreateCharacterFailed')){
                need(started&&count===3&&r.wide()===name)
                const offset=r.pos,table=r.text(),index=r.u32(),key=r.text()
                need(r.pos===packetIn.length)
                const result={status:'rejected',reason:'creation-refused'}
                if(ticket.id==='Controller-P09-68'&&ticket.recipe==='cache68imperial'){
                  const category=refusal(table,key)
                  result.refusal=category&&index===0&&packetIn.subarray(offset).equals(
                    Buffer.concat([text(table),le(0),text(key)]))?category:'creation-refused-other'
                }
                response(result)
              }else if(['ErrorMessage','CmdStartScene','LoginIncorrectClientId','LogoutMessage']
                .some(k=>op===opcode(k)))end(fail('protocol'))
            }catch{end(fail('protocol'))}
          },
          fail(){end(fail('network'))}
        })
      }catch{end(fail('peer'))}
    })
    if(ack.status&&ack.status!=='awaiting-roster')return ack
    if(!valid(ticket))return uncertain('timeout')
    const next=await exchange(target,{username},{selection:'confirm'})
    if(birth)return birth.confirm(next)
    const actor=next.characters[0]
    if(!valid(ticket)||next.station!==login.station||next.galaxy!==login.galaxy||
        next.characters.length!==1||actor.id!==ack.id||actor.galaxyId!==next.galaxy||
        actor.name!==name||actor.type!=='Normal'||actor.species!=='Human'||
        ![opcode(human),opcode(human.replace('/human_', '/shared_human_'))].includes(actor.template))
      return uncertain('roster')
    return {status:'created',verified:true,characterId:actor.id,created_ms:ack.at}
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
