// Execute only the source registration with an inert local transport.
// Never import the stock worker, call start or resolve an operator profile.
import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {join} from 'node:path'
import {pathToFileURL} from 'node:url'

const entry=new URL('../ordinary_worker727.mjs',import.meta.url)
const fragment=(s,a,b)=>{const i=s.indexOf(a),j=s.indexOf(b,i+1); assert.ok(i>=0&&j>i);return s.slice(i,j)}
const code=fragment(readFileSync(entry,'utf8'),'const need=','await import(worker.href)')
const globals={}
let registration
Function('entry','globalThis','readFileSync','createHash','registerHooks','medic725',
  code.replace('import.meta.url','entry.href'))(entry,globals,readFileSync,createHash,
    x=>{registration=x.load(new URL('./swg_test_studio/parity_worker.mjs',entry).href)},()=>true)
const {source}=registration
test('typed assignment bound before any exchange and no other client entry',()=>{
  assert.doesNotThrow(()=>Function(source.replace(/^import .*$/gm,'')))
  assert.match(source,/globalThis\.bind727\(task,profile,entities\.EntityIndex,\{\.\.\.reader,readPool\},messages,step723\)[^]*?await exchange/)
  const actor='11',profile={characterId:actor,scene:'tatooine',username:'synthetic'}
  const sha=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex')
  const task={kind:'ordinary',tester:'W2',slot:'epsilon',id:'Controller-P03-727',mode:'medic725',plan_kind:'protocol',
    command:'me_reckless_stimulation_1',generation:sha('generation'),digest:sha('role'),scope:sha('scope'),
    scene:'tatooine',actor_binding:sha(['object',actor]),profile:sha(profile),expires:Math.ceil(Date.now()/1000)+60}
  assert.equal(globals.bind727(task,profile),true)
  const iota={...task,tester:'W3',slot:'iota',command:'me_reckless_stimulation'}
  assert.equal(globals.bind727(iota,profile),true)
  const fresh={...task,tester:'W3',slot:'qa01',scope766:'C766AUTO'}
  assert.equal(globals.bind727(fresh,profile),true)
  for(const change of [{scope762:'C762POOL'},{slot:'iota'},{slot:'qa11'},{actor_binding:null},
    {command:'me_reckless_stimulation_2'}])assert.throws(()=>globals.bind727({...fresh,...change},profile))
  assert.throws(()=>globals.bind727({...iota,slot:'kappa'},profile))
  for(const change of [{actor_binding:sha(['object','22'])},{profile:sha(0)},{id:'Controller-P01-77'},
    {plan_kind:'manual'},{expires:1},{command:'other'}])assert.throws(()=>globals.bind727({...task,...change},profile))
})
test('one live gate only after both clocks, correct reply and bounded actions',async()=>{
  const body=fragment(source,'async function advance','function leave()')
  const events=[],game={begin:()=>({sequence:1}),send:r=>({sent:r.ok}),finish:()=>null}
  const make=samples=>Function('game','samples','check','mark',
    'let approved,stopping=false,ended=false,issued=false;'+body+
    'return {step:advance,reply:r=>approved(r)}')(game,samples,assert.ok,(...x)=>events.push(x))
  const cast={op:'cast'},d=make(2)
  await assert.rejects(make(1).step(cast))
  await assert.rejects(d.step({...cast,actor:'22'}))
  const end=d.step(cast)
  assert.deepEqual(events,[['medic_gate',{sequence:1}]])
  d.reply({ok:true})
  assert.deepEqual(await end,{sent:true})
  await assert.rejects(d.step(cast))
  assert.deepEqual(await d.step({op:'finish'}),{observation:null})
})
const library=process.env.STUDIO_TEST_LIBRARY
test('pinned sender targets zero, excludes other commands and allocates one real priority sequence',{skip:!library},()=>{
  const pins=JSON.parse(readFileSync(new URL('../swg_test_studio/parity_modules.json',import.meta.url)))
  const load=fragment(source,'function loadLibrary(','  registerHooks({load(')
  const files=Function('pathToFileURL','readFileSync','createHash','check',load+'return files}\nreturn loadLibrary')(
    pathToFileURL,readFileSync,createHash,assert.ok)(library,pins,true)
  const body=k=>files.get(pathToFileURL(join(library,'lib',k+'.js')).href)
    .replace(/^import .*$/gm,'').replace(/^export /gm,'')
  const opcode=Function(body('login')+'\nreturn opcode')()
  const wire=Function('opcode',body('world-messages')+'\nreturn {self725, stand}')(opcode)
  const bus=fragment(body('world'),'let submitted=false,trained=false,stood=false;','        });')+'        });'
  const sent=[]
  let controls
  const local={studioGame:{bind:v=>{controls=v}}}
  Function('globalThis','wire','sink','return new(class {#sequence=0;#closed=false;#phase="ready";#actor={id:"11"};#peer={send:sink};constructor(){'+bus+'}})')(local,wire,p=>sent.push(p))
  const command='me_reckless_stimulation_6',seq=0x40000001
  const send=controls
  const testOnly=[]
  Function('globalThis','wire','sink','return new(class {#sequence=0;#closed=false;#phase="ready";#actor={id:"11"};#peer={send:sink};constructor(){'+bus+'}})')(local,wire,p=>testOnly.push(p))
  const request=Buffer.alloc(10)
  request.writeUInt16LE(3,0)
  request.writeUInt32LE(0xc19085d5,2)
  request.writeUInt32LE(13,6)
  const names='hot_duration_1 hot_duration_2 hot_duration_3 hot_duration_4 heal_damage_1 heal_damage_2 heal_damage_3 heal_damage_4 enhance_duration_1 enhance_duration_2 enhance_duration_3 enhancement_specialist_1 reckless_stimulation_1'.split(' ').map(k=>Buffer.from('expertise_me_'+k))
  const payload=Buffer.concat([request,...names.flatMap(k=>[Buffer.of(k.length,0),k]),Buffer.of(0)])
  assert.throws(()=>controls.stand(2))
  assert.equal(controls.stand(1),true)
  assert.equal(testOnly[0].readUInt32LE(30),opcode('stand'))
  assert.throws(()=>controls.stand(2))
  assert.throws(()=>controls.train(Buffer.from('wrong')))
  assert.equal(controls.train(payload),true)
  assert.throws(()=>controls.train(payload))
  assert.equal(controls.send(seq+1,command,0),true)
  assert.deepEqual(testOnly[1],payload)
  assert.equal(testOnly.length,3)
  controls=send
  assert.equal(controls.next(),1)
  for(const args of [[seq+1,command,0],[seq,command,11],[seq,'other',0],[seq,'me_reckless_stimulation_7',0]])assert.throws(()=>controls.send(...args))
  assert.equal(controls.send(seq,command,0),true)
  assert.throws(()=>controls.send(seq+1,command,0))
  assert.equal(sent.length,1)
  const p=sent[0]
  assert.equal(p.readUInt32LE(10),278)
  assert.equal(p.readBigInt64LE(14),11n)
  assert.equal(p.readUInt32LE(26),seq)
  assert.equal(p.readUInt32LE(30),opcode(command))
  assert.equal(p.readBigInt64LE(34),0n)
  assert.equal(p.subarray(46).toString('utf16le'),'c')
  local.studioGame.fresh766=true
  const fresh=[]
  Function('globalThis','wire','sink','return new(class {#sequence=0;#closed=false;#phase="ready";#actor={id:"11"};#peer={send:sink};constructor(){'+bus+'}})')(local,wire,p=>fresh.push(p))
  assert.throws(()=>controls.train(payload))
  assert.throws(()=>controls.stand(1))
  assert.throws(()=>controls.send(seq,command,0))
  assert.equal(controls.send(seq,'me_reckless_stimulation_1',0),true)
  assert.throws(()=>controls.send(seq+1,'me_reckless_stimulation_1',0))
  assert.equal(fresh.length,1)
  assert.equal(fresh[0].readUInt32LE(30),opcode('me_reckless_stimulation_1'))
  assert.equal(fresh[0].readBigInt64LE(34),0n)
  assert.equal(fresh[0].subarray(46).toString('utf16le'),'c')
})

test('only one signed pre-walk placement can load again and never repeats the supervisor sequence',()=>{
  const initial=fragment(source,'let started =','function step723')
  const callback=fragment(source,'  let announcedObjects=false','  }, finish)')
    .replace('world = new World(ticket, e => {','const state=e=>{')+'\n}\n'
  for(const early of [true,false]){
    const marks=[]
    let arrived=false
    const step=Function('profile','peer','mark','fail','leave',initial+
      'game=peer;\n'+callback+'return state')({scene:'tatooine'},
      {palace:true,fresh766:true,arrival:()=>{if(arrived)return false;return arrived=true}},
      label=>marks.push(label),()=>marks.push('failed'),assert.fail)
    const state=phase=>step({type:'state',phase,scene:'terrain/tatooine.trn',position:[1,2,3]})
    for(const phase of ['connecting','authorizing','selecting','loading'])state(phase)
    if(!early){state('ready');step({type:'objects',count:1})}
    state('loading')
    state('ready')
    step({type:'objects',count:1})
    assert.deepEqual(marks,['connecting','authorizing','selecting','loading','ready','objects'])
    state('loading')
    assert.equal(marks.at(-1),'failed')
  }
})
