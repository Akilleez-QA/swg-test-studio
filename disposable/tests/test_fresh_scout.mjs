import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {spawnSync} from 'node:child_process'
import {emptyOwner} from './owner103.mjs'
import {freshScout,program} from '../fresh_scout.mjs'
const hash=x=>createHash('sha256').update(x).digest('hex')
const cat=(...p)=>Buffer.concat(p), z=n=>Buffer.alloc(n)
const u=(n,width=4)=>{const b=z(width);b.writeUIntLE(n,0,width);return b}
const net=n=>cat(u(n),u(0))
const opcode=s=>s==='BaselinesMessage'?21:s==='DeltasMessage'?22:23
const frame=(bytes,delta=false,id=11,group=6)=>cat(u(5,2),u(delta?22:21),net(id),
  Buffer.from('OERC'),u(group,1),u(bytes.length),bytes)
class Reader {
  pos=0
  constructor(packet){this.packet=packet}
  take(n){this.pos+=n;if(this.pos>this.packet.length)throw Error();return this.packet.subarray(this.pos-n,this.pos)}
  byte(){return this.take(1)[0]}
  u16(){return this.take(2).readUInt16LE()}
  u32(){return this.take(4).readUInt32LE()}
  int(){return this.take(4).readInt32LE()}
  float(){return this.take(4).readFloatLE()}
  text(){return this.take(this.u16()).toString()}
  id(){return String(this.take(8).readBigInt64LE())}
}
class Index extends Map {
  constructor(resolve){super();this.resolve=resolve}
  children(id){return [...this.values()].filter(o=>o.parent===id)}
  apply(e){
    if(e.type==='object')return e.present?this.set(e.id,{...e,template:this.resolve(e.template)}):this.delete(e.id)
    if(e.type==='parent')Object.assign(this.get(e.id),e)
    if(e.type==='baselines')this.get(e.id).ready=true
    if(e.type==='details')Object.assign(this.get(e.id),e.fields)
  }
}
function page(n,associated=false) {
  const property=(key,what,v)=>({code:3,narrow:[key,what],wide:[v]})
  return {type:'page',page:n,update:false,template:'Script.messageBox',object:associated?'33':'0',
    range:associated?16:0,commands:[
      ...[9,10].map(t=>({code:5,narrow:['',String.fromCharCode(t),'handleEquipBioLinkSui'],wide:[]})),
      property('Prompt.lblPrompt','Text','@sui:bio_link_item_prompt'),
      property('bg.caption.lblTitle','Text','@sui:bio_link_item_title'),
      ...['Enabled','Visible'].map(p=>property('btnRevert',p,'False')),
      property('btnCancel','Text','@no'),property('btnOk','Text','@yes')]}
}
const attributes=linked=>({type:'attributes',id:'33',rows:[['no_trade',''],
  ['bio_link',linked?'Fixture Tester':'@obj_attr_n:bio_link_pending'],['condition','40000/40000'],
  ['cat_skill_mod_bonus.@stat_n:constitution_modified','15'],
  ['@proc/proc:required_combat_level','80'],['cat_armor_standard_protection.armor_eff_energy','5440']]})

const task={kind:'ordinary',mode:'scout1002',scope766:'C766AUTO',plan_kind:'protocol',
  scene:'tatooine',id:'W3-1002-scout',tester:'W7',slot:'qa01',piece:'gloves_camo',
  attempt:'a'.repeat(32),build:'b'.repeat(64),generation:'c'.repeat(64),digest:hash('task'),
  setup:hash('setup'),profile:hash('profile'),actor_binding:hash('["object","11"]'),
  expires:Math.floor(Date.now()/1000)+120,scope:hash('grant'),player_utility:hash('class')}
const stage={action:'setup',piece:'gloves_camo',receipt:hash('proof'),item:hash(task.attempt+':33'),
  bag:'22',type:1,level:90,faction:-615855020,pending:true,no_trade:true}
const sui={
  buildPage(){return {view:{layout:'message',title:'@sui:bio_link_item_title',prompt:'@sui:bio_link_item_prompt',
    buttons:[{role:'ok',label:'@yes',event:0},{role:'cancel',label:'@no',event:1}]}}},
  pageValues(_,event){return {index:event.event,values:[],close:true}}
}
function setup(options={}){
  const api=freshScout(task,'11',Index,{Reader,opcode},sui)
  const send=api.receive,events=[]
  send({type:'scene',scene:'terrain/tatooine.trn'})
  for (const [id,parent,template] of [['11','0','self'],
          ['22','11','object/tangible/inventory/shared_character_inventory.iff'],
          ['33','22','object/tangible/wearables/armor/scout_trooper/shared_armor_scout_trooper_gloves_camo.iff']]){
    send({type:'object',id,template,parent,arrangement:-1,present:true})
    send({type:'baselines',id})
  }
  send({type:'details',id:'11',fields:{customName:'Fixture Tester',posture:0}})
  api.raw(frame(emptyOwner(),false,11,4))
  api.raw(frame(cat(u(18,2),z(12),u(0,1),z(28),z(8),u(5,2),z(62))))
  api.raw(frame(cat(u(2,2),u(23,2),u(1),u(9),u(0,1),u(0,2),u(2,2),u(0,1)),true))
  let seq=0,linked=false
  function ack(){
    api.raw(cat(u(5,2),u(0x80ce5e46),u(11),u(279),net(11),u(0),u(++seq),u(0),u(0),u(0)))
    return seq
  }
  api.bind({armor:{
    name:'Fixture Tester',
    equip(item,key){
      assert.equal(item,'33');assert.equal(key,'gloves_camo')
      events.push('equip')
      const box=page(4,true)
      if(options.foreign)box.object='44'
      send(box)
      return ack()
    },
    attributes(item){
      assert.equal(item,'33');events.push('read')
      const e=attributes(linked)
      if(options.tradeable)e.rows.shift()
      if(linked&&options.wrongWearer)e.rows[1][1]='Other Tester'
      send(e)
      return ack()
    },
    answer(page,index,values){
      assert.equal(page,4);assert.equal(index,0);assert.deepEqual(values,[])
      events.push('yes'); linked=true
      send({type:'parent',id:'33',parent:'11',arrangement:0})
    }
  }})
  const go=()=>api.advance({op:'worn',stage},g=>{
    assert.equal(g.actorHash,task.actor_binding)
    assert.equal(g.previous,stage.receipt)
    events.push(g.step)
    return options.denied!==g.step
  })
  return {api,events,go}
}

test('ordinary worker compiles with only two allowed observation operations',()=>{
  const src=program()
  assert.equal(spawnSync(process.execPath,['--input-type=module','--check'],{input:src}).status,0)
  assert.match(src,/\['status','worn'\]\.includes/)
  assert.doesNotMatch(src,/store236|scout_handoff|scout-go/)
  for(const change of [{slot:'eta'},{scope766:'old'},{actor_binding:hash('foreign')},{tester:'W1'}])
    assert.throws(()=>freshScout({...task,...change},'11',Index,{Reader,opcode},sui))
})

test('one direct pending, gated Yes and genuine worn re-examine',async()=>{
  const f=setup()
  assert.equal((await f.api.advance({op:'status'})).eligible,true)
  const result=await f.go()
  assert.equal(result.wearer_matches,true,JSON.stringify(result))
  assert.equal(result.no_trade,true)
  assert.equal(result.before.link,'pending')
  assert.equal(result.after.link,'wearer')
  assert.deepEqual(result.regular_slots,['gloves'])
  assert.ok((await f.go()).issue)
  assert.deepEqual(f.events,['read','transfer','equip','answer','yes','read'])
  assert.ok(!JSON.stringify(result).includes('Fixture Tester'))
})

test('wrong holder, unverified grant or unrelated dialog never invents wear',async()=>{
  for(const options of [{foreign:true},{tradeable:true},{denied:'answer'},{denied:'transfer'},{wrongWearer:true}]){
    const f=setup(options)
    const result=await f.go()
    assert.ok(result.issue)
    assert.notEqual(result.wearer_matches,true)
    if(!options.wrongWearer)assert.ok(!f.events.includes('yes'))
  }
  const f=setup()
  f.api.receive(page(99))
  assert.ok((await f.go()).issue)
  assert.deepEqual(f.events,[])
})

const library=process.env.STUDIO_TEST_LIBRARY
test('generated Scout imports and pinned protocol loader resolve without starting a peer',{skip:!library},()=>{
  // Only load module declarations and the pinned source adapter. Deliberately
  // exclude stdin, UDP, start(), selection, the watchdog and command handling.
  const source=program()
  const script=source.slice(0,source.indexOf('const input ='))+
    source.slice(source.indexOf('const check ='),source.indexOf('const mark ='))+
    source.slice(source.indexOf('function loadLibrary'),source.indexOf('// A destroyed'))+
    `const [roster,world,entities,reader,sui]=await loadLibrary(process.env.STUDIO_TEST_LIBRARY,expectedHashes,'scout236')
      check([roster.exchange,world.World,entities.EntityIndex,reader.Reader,sui.buildPage,freshScout,pending766]
        .every(f=>typeof f==='function'))`
  assert.doesNotMatch(script,/\.start\(|process\.stdin|await exchange\(/)
  const child=spawnSync(process.execPath,['--input-type=module'],{
    cwd:new URL('../swg_test_studio/',import.meta.url),input:script,encoding:'utf8'})
  assert.equal(child.status,0,child.stderr)
})
