import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {spawnSync} from 'node:child_process'
import {emptyOwner} from './owner103.mjs'
import {info,quest,announcement,choice,update,receipt,instructions,chronicles} from './notices113.mjs'
import {freshScout,program} from '../fresh_scout.mjs'
import {loginPages} from '../login423.mjs'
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
    range:associated?16:0,location:[0,1,2].map(()=>Math.fround(3.4028234663852886e38)),commands:[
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
  const api=freshScout(task,'11',Index,options.reader??{Reader,opcode},options.sui??sui)
  const send=api.receive,events=[],answers=[]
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
  function ack(result=0){
    api.raw(cat(u(5,2),u(0x80ce5e46),u(11),u(279),net(11),u(0),u(++seq),u(0),u(result),u(0)))
    return seq
  }
  api.bind({armor:{
    name:'Fixture Tester',
    equip(item,key){
      assert.equal(item,'33');assert.equal(key,'gloves_camo')
      events.push('equip')
      if(options.intermediate)send(options.intermediate)
      const box=page(4,options.associated!==false)
      if(options.foreign)box.object='44'
      options.change?.(box)
      const deliver=()=>options.wire?options.wire(box,api):send(box)
      if(options.earlyReceipt){
        const n=ack(options.command)
        queueMicrotask(deliver)
        return n
      }
      deliver()
      return ack(options.command)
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
      answers.push({page,index,values})
      assert.equal(page,4);assert.equal(index,0);assert.deepEqual(values,[])
      events.push('yes'); linked=true
      send({type:'parent',id:'33',parent:'11',arrangement:0})
    }
  }})
  const go=()=>api.advance({op:'worn',stage},g=>{
    assert.equal(g.actorHash,task.actor_binding)
    assert.equal(g.previous,stage.receipt)
    events.push(g.step)
    if(g.step==='answer'&&options.beforeConfirm)send(options.beforeConfirm)
    return options.denied!==g.step
  })
  return {api,events,go,answers}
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
const close=page=>({type:'pageClose',page})
const status=f=>f.api.advance({op:'status',stage:null})
// Same ordered generic-message framing as a receipt, distinct exact producer.
function reset(n=78){
  const e=receipt(n)
  e.commands[2].wide=['@spam:expertise_reset_from_changes']
  return e
}
const startup=()=>loginPages({serverClose:true,expertiseReset:true})
test('expertise version display requires explicit opt-in and never consumes a travel receipt',()=>{
  for(const [pages,e,starting] of [[loginPages(),reset(),true],[loginPages({serverClose:true}),reset(),true],
    [startup(),reset(),false],[startup(),receipt(78),true]]){
    assert.equal(pages.receive(e,starting),false)
    assert.equal(pages.blocked(),true)
    assert.equal(pages.diagnostic().inert,false)
  }
  const p=startup()
  assert.equal(p.receive(reset(),true),true)
  assert.deepEqual(p.diagnostic(),{inert:true,reason:null,template:'message',callback:'generic',event:'create'})
  assert.equal(p.blocked(),false)
  assert.equal(p.pending(),false)
  assert.equal(p.receive(receipt(79),true),false)
  assert.equal(p.diagnostic().reason,'consequential')
  p.receive(close(78),true)
  assert.equal(p.blocked(),true)
})
test('mutating any ordered generic row or the startup framing cannot establish passive status',()=>{
  const changes=[
    {template:'Script.listBox'},{unsupported:true},{object:'33'},{range:1},{location:[0,0,0]},
    {location:Array(3)},{update:true},{update:undefined},{page:-1},{page:0x80000000},{commands:null}]
  const malformed=changes.map(overrides=>({...reset(),...overrides}))
  for(let i=0;i<8;i++){
    for(const change of [
      rows=>rows.splice(i,1), rows=>rows.push(rows[i]),rows=>{rows[i].code=4},
      rows=>{rows[i]=null},rows=>{rows[i].narrow.push('extra')},rows=>rows[i].wide.push('extra'),
      rows=>{rows[i].narrow[1]+='x'},rows=>{rows[i].wide[0]='True'},
      rows=>{const j=(i+1)%8;[rows[j],rows[i]]=[rows[i],rows[j]]}
    ]){
      const e=reset()
      change(e.commands)
      malformed.push(e)
    }
  }
  for(const e of malformed){
    const p=startup()
    assert.equal(p.receive(e,true),false)
    assert.equal(p.blocked(),true)
    assert.equal(p.diagnostic().inert,false)
  }
})
test('reset display cannot be updated, recreated or substituted on any prior page ID',()=>{
  for(const [first,next] of [[reset(),reset()],[reset(),info(78)],[info(78),reset()],
                            [reset(),update(reset())],[reset(),{...reset(),update:true}]]){
    for(const retired of [false,true]){
      const p=startup()
      assert.equal(p.receive(first,true),true)
      if(retired)p.receive(close(78),true)
      assert.equal(p.receive(next,true),false)
      assert.equal(p.blocked(),true)
    }
  }
  const p=startup()
  p.receive(close(78),true)
  assert.equal(p.receive(reset(),true),false)
  assert.equal(p.diagnostic().reason,'stale-or-duplicate')
})
test('only a fresh glove can receive one Confirm alongside an unanswered expertise display',async()=>{
  for(const intermediate of [undefined,close(78)]){
    const f=setup({intermediate})
    f.api.receive(reset())
    assert.equal((await status(f)).eligible,true)
    assert.deepEqual(f.events,[])
    assert.equal((await f.go()).wearer_matches,true)
    assert.deepEqual(f.answers,[{page:4,index:0,values:[]}])
    assert.deepEqual(f.events,['read','transfer','equip','answer','yes','read'])
  }
  for(const intermediate of [reset(79),update(reset()),close(4)]){
    const f=setup({intermediate})
    f.api.receive(reset())
    assert.equal((await status(f)).eligible,true)
    assert.ok((await f.go()).issue)
    assert.deepEqual(f.answers,[])
    assert.ok(!f.events.includes('answer'))
  }
  for(const pages of [[reset(4)],[reset(4),close(4)],[close(4)],[reset(),update(reset())],
                       [reset(),reset()],[reset(),choice(79)],[reset(),announcement(79,true)]]){
    const f=setup()
    pages.forEach(e=>f.api.receive(e))
    assert.ok((await f.go()).issue)
    assert.deepEqual(f.answers,[])
    assert.ok(!f.events.includes('answer'))
  }
})
test('unanswered exact passive notices never receive the glove answer',async()=>{
  const f=setup()
  for(const e of [info(90),quest(91),instructions(92)]){
    f.api.receive(e)
    f.api.receive(update(e))
  }
  assert.equal((await status(f)).eligible,true)
  assert.deepEqual(f.events,[])
  assert.equal((await f.go()).wearer_matches,true)
  assert.deepEqual(f.answers,[{page:4,index:0,values:[]}])
  assert.deepEqual(f.events,['read','transfer','equip','answer','yes','read'])
})
test('glove Confirm cannot inherit an earlier open or server-closed page id',async()=>{
  for(const retired of [true,false]){
    const f=setup()
    f.api.receive(info(4))
    if(retired)f.api.receive(close(4))
    assert.equal((await status(f)).eligible,true)
    assert.ok((await f.go()).issue)
    assert.deepEqual(f.answers,[])
    assert.ok(!f.events.includes('answer'))
  }
})
test('all four consequential callback classes and unknown or hybrid producers block',async()=>{
  function altered(a,b=a){
    const e=info(80)
    e.commands[0].narrow[2]=a
    e.commands[1].narrow[2]=b
    return e
  }
  for(const e of [receipt(81),choice(82),announcement(83,true),altered('payCondemnedFees'),
                      altered('handleSUI'),altered('unrecognized'),altered('noHandler','handleSUI')]){
    const f=setup()
    f.api.receive(e)
    f.api.receive(close(145))
    const row=await status(f)
    assert.equal(row.no_open_prompts,false)
    assert.equal(row.eligible,false)
    assert.ok((await f.go()).issue)
    assert.deepEqual(f.answers,[])
    assert.deepEqual(f.events,[])
    assert.doesNotMatch(JSON.stringify(row),/Synthetic|@|handleSUI|private/)
  }
})
test('a changed passive page or unrelated new choice during equip cannot receive Yes',async()=>{
  for(const intermediate of [choice(99),announcement(99,true),update(info(89))]){
    const f=setup({intermediate})
    f.api.receive(info(89))
    assert.equal((await status(f)).eligible,true)
    if(intermediate.update)intermediate.commands[0].wide=['Changed']
    assert.ok((await f.go()).issue)
    assert.deepEqual(f.answers,[])
    assert.ok(!f.events.includes('answer'))
  }
})
const narrow=s=>cat(u(s.length,2),Buffer.from(s))
const field=(key,...parts)=>cat(u(key,2),...parts)
const bit=value=>field(2,u(value,1))
const delta=(...fields)=>frame(cat(u(fields.length,2),...fields),true)
const effect=field(7,u(1),u(1),u(0,1),narrow('buff'),narrow('fx'),narrow('hp'),z(16))
const set=(key,width)=>field(key,u(1),u(1),u(0,1),z(width))
const command=(name,revision)=>frame(cat(u(1,2),field(14,u(1),u(revision),u(0,1),narrow(name),u(1))),true,11,4)

test('own live mixed deltas cross complete siblings, never assume clear from another field',async()=>{
  const f=setup()
  const wearable=cat(narrow(''),u(1),net(77),u(40),u(0,1))
  f.api.raw(delta(set(3,8),set(5,8),set(6,4),effect,field(33,u(1),u(1),u(1,1),u(0,2),wearable),bit(1)))
  f.api.raw(delta(effect,field(8,u(90,2))))
  assert.ok((await f.go()).issue)
  assert.deepEqual(f.events,[])
  f.api.raw(delta(effect,bit(0)),{type:'details',id:'11',fields:{inCombat:false}})
  f.api.raw(command('stand',1))
  assert.equal((await status(f)).eligible,true)
  assert.equal((await f.go()).wearer_matches,true)
})
test('an invalid delta, conflicting combat, admin command or command gap stays terminal',async()=>{
  for(const [frame,event,why] of [
    [delta(effect.subarray(0,-1),bit(0)),undefined,'combat-delta'],
    [delta(field(3,u(1),u(1),u(3,1)),bit(0)),undefined,'combat-delta'],
    [delta(field(33,u(1),u(1),u(1,1)),bit(0)),undefined,'combat-delta'],
    [delta(field(26,z(9)),bit(0)),undefined,'combat-delta'],
    [delta(effect,bit(1)),{type:'details',id:'11',fields:{inCombat:false}},'combat-conflict'],
    [command('admin',1),undefined,'owner-admin'],
    [command('stand',4),undefined,'owner-command-gap']
  ]){
    const f=setup()
    f.api.raw(frame,event)
    f.api.raw(delta(bit(0)))
    const s=await status(f)
    assert.equal(s.eligible,false)
    assert.equal(s.reason,why)
    assert.ok((await f.go()).issue)
    assert.deepEqual(f.events,[])
  }
})
test('the single complete veteran list remains unanswered beside one independently approved glove',async()=>{
  for(const intermediate of [undefined,close(40),close(41)]){
    const f=setup({intermediate})
    const reminder=announcement(40)
    for(const e of [info(35),reminder,update(reminder),quest(36),reset(37),info(41)])f.api.receive(e)
    const row=await status(f)
    assert.equal(row.eligible,true)
    assert.equal(row.veteran_unanswered,true)
    assert.deepEqual(f.events,[])
    const result=await f.go()
    assert.equal(result.wearer_matches,true)
    assert.equal(result.veteran_unanswered,intermediate?.page===40?undefined:true)
    assert.deepEqual(f.answers,[{page:4,index:0,values:[]}])
    assert.deepEqual(f.events,['read','transfer','equip','answer','yes','read'])
    assert.ok((await f.go()).issue)
    assert.equal(f.answers.length,1)
  }
})
test('Chronicles and veteran remain unanswered in either order alongside one fresh glove',async()=>{
  for(const pages of [[chronicles(39),announcement(40)],[announcement(40),chronicles(39)]]){
    for(const intermediate of [undefined,close(39)]){
      const f=setup({intermediate})
      pages.forEach(f.api.receive)
      const row=await status(f)
      assert.equal(row.eligible,true)
      assert.equal(row.veteran_unanswered,true)
      assert.deepEqual(f.events,[])
      const result=await f.go()
      assert.equal(result.wearer_matches,true)
      assert.equal(result.veteran_unanswered,true)
      assert.deepEqual(f.events,['read','transfer','equip','answer','yes','read'])
      assert.deepEqual(f.answers,[{page:4,index:0,values:[]}])
      assert.ok((await f.go()).issue)
      assert.equal(f.answers.length,1)
    }
  }
})
test('a changed Chronicles producer blocks and exposes only the sanitized dialog category',async()=>{
  for(const mutate of [
    e=>{e.object='33'},
    e=>{e.commands[0].narrow.push('unexpected')},
    e=>{e.commands[2].wide[0]='changed'},
    e=>{e.commands[3].wide[0]='485,312'},
    e=>{e.commands[4].wide[0]='321,256'},
    e=>{e.commands[5].wide[0]='synthetic private title'},
    e=>{e.commands[6].wide[0]='synthetic private prompt'},
    e=>{e.commands.at(-1).wide[0]='@yes'},
    e=>e.commands.pop(),
    e=>e.commands.push(e.commands.at(-1))
  ]){
    const f=setup(),e=chronicles(39)
    mutate(e)
    f.api.receive(announcement(40))
    f.api.receive(e)
    f.api.receive(close(99))
    const row=await status(f)
    assert.equal(row.eligible,false)
    assert.equal(row.no_open_prompts,false)
    assert.deepEqual(row.dialog,{reason:e.object==='0'?'producer-mismatch':'object-associated',
                                 template:'message',callback:'chronicles',event:'create'})
    assert.doesNotMatch(JSON.stringify(row),/private|@|ChroniclesTermsOfServiceCompleted/)
    assert.ok((await f.go()).issue)
    assert.deepEqual(f.events,[])
    assert.deepEqual(f.answers,[])
  }
})
test('a prior Chronicles ID never becomes a glove, including early or later server closes',async()=>{
  for(const pages of [[chronicles(4)],[chronicles(4),close(4)],[close(4),chronicles(4)],
                      [announcement(40),chronicles(4)],[chronicles(4),announcement(40),close(4)],
                      [chronicles(39),chronicles(39)],[chronicles(39),close(39),info(39)],
                      [chronicles(39),announcement(39)],[announcement(39),chronicles(39)],
                      [chronicles(39),chronicles(41)],[chronicles(39),close(39),chronicles(41)]]){
    const f=setup()
    pages.forEach(f.api.receive)
    assert.ok((await f.go()).issue)
    assert.deepEqual(f.answers,[])
    assert.ok(!f.events.includes('answer'))
  }
})
test('Chronicles updates and unrelated choices cannot authorize Confirm, including during an approval',async()=>{
  const changed=update(chronicles(39))
  changed.commands[0].wide=['changed']
  for(const notice of [changed,update(chronicles(39)),choice(41),announcement(42,true)]){
    for(const timing of ['startup','intermediate','beforeConfirm']){
      const f=setup({[timing]:notice})
      f.api.receive(announcement(40))
      f.api.receive(chronicles(39))
      if(timing==='startup')f.api.receive(notice)
      assert.equal((await status(f)).eligible,timing!=='startup')
      assert.ok((await f.go()).issue)
      assert.deepEqual(f.answers,[])
      assert.ok(!f.events.includes('yes'))
    }
  }
})
test('a reminder ID is never a glove even if the server closes it',async()=>{
  for(const pages of [[announcement(4)],[announcement(4),close(4)],[close(4),announcement(4)],
                      [announcement(40),info(4)],[announcement(40),info(4),close(4)]]){
    const f=setup()
    pages.forEach(f.api.receive)
    assert.ok((await f.go()).issue)
    assert.deepEqual(f.answers,[])
    assert.ok(!f.events.includes('answer'))
  }
})
test('only the complete original reminder qualifies, no duplicate list, changed page or foreign choice',async()=>{
  const changed=update(announcement(40))
  changed.commands[0].wide=['Changed']
  const bad=[]
  for(const mutate of [
    e=>{e.object='33'},e=>{e.range=1},e=>{e.template='Script.messageBox'},
    e=>{e.commands[0].narrow.pop()},e=>{e.commands[1].narrow[2]='unknown'},
    e=>{e.commands[3].wide[0]='unrelated'},e=>e.commands.pop(),
    e=>e.commands.push(e.commands[1]),e=>{e.commands[11].wide[0]='another event'}
  ]){
    const e=announcement(40)
    mutate(e)
    bad.push([e])
  }
  const unknown=info(42)
  unknown.commands.slice(0,2).forEach(c=>{c.narrow[2]='unknown'})
  for(const pages of [...bad,[announcement(40),announcement(40)],[announcement(40),announcement(41)],
       [announcement(40),close(40),announcement(41)],[announcement(40),changed],
       [announcement(40),choice(41)],[announcement(40),announcement(41,true)],
       [announcement(40),unknown],[announcement(40),page(42)]]){
    const f=setup()
    pages.forEach(f.api.receive)
    assert.equal((await status(f)).eligible,false)
    assert.ok((await f.go()).issue)
    assert.deepEqual(f.events,[])
    assert.deepEqual(f.answers,[])
  }
})
test('a changed or late list during equip or while awaiting authorization stops the glove answer',async()=>{
  for(const timing of ['intermediate','beforeConfirm']){
    for(const notice of [announcement(41),update(announcement(40)),choice(42),announcement(43,true)]){
      const f=setup({[timing]:notice})
      f.api.receive(announcement(40))
      assert.equal((await status(f)).eligible,true)
      assert.ok((await f.go()).issue)
      assert.deepEqual(f.answers,[])
    }
  }
})
test('an unrelated unanswered choice blocks alongside the independent reminder until its exact server close',async()=>{
  for(const prompt of [announcement(40,true),choice(41)]){
    const f=setup()
    const passive=info(18)
    for(const e of [passive,update(passive),quest(33),announcement(38),prompt,close(18)])f.api.receive(e)
    const row=await status(f)
    assert.equal(row.no_open_prompts,false)
    assert.equal(row.eligible,false)
    assert.equal(row.reason,'prompt-consequential')
    assert.equal(row.in_combat,false)
    assert.deepEqual(f.events,[])
    f.api.receive(close(prompt.page))
    assert.equal((await status(f)).eligible,true)
    assert.deepEqual(f.events,[])
    assert.equal((await f.go()).wearer_matches,true)
  }
})
test('stale or unsupported pages never recover, pending page after status prevents equip',async()=>{
  for(const page of [info(8),{...info(9),unsupported:true}]){
    const f=setup()
    f.api.receive(close(8))
    f.api.receive(page)
    f.api.receive(close(page.page))
    const row=await status(f)
    assert.equal(row.eligible,false)
    assert.match(row.reason,/^prompt-(stale|unsupported)$/)
    assert.ok((await f.go()).issue)
    assert.deepEqual(f.events,[])
  }
  const f=setup()
  assert.equal((await status(f)).eligible,true)
  f.api.receive(choice(19))
  assert.ok((await f.go()).issue)
  assert.deepEqual(f.events,[])
})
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

test('C826 independent late notices cannot take the transfer page slot',async()=>{
  for(const timing of ['intermediate','beforeConfirm']){
    for(const notice of [info(17),quest(18),reset(19),chronicles(20)]){
      const f=setup({[timing]:notice,associated:false})
      f.api.receive(announcement(9))
      const row=await f.go()
      assert.equal(row.prompt_binding,'correlated',JSON.stringify(row))
      assert.equal(row.wearer_matches,true)
      assert.deepEqual(f.answers,[{page:4,index:0,values:[]}])
    }
  }
})
test('C826 raw stock message box, zero association, CM279 before or after the page',{skip:!library},async()=>{
  const sui=await import(library+'/lib/sui.js')
  const raw=await import(library+'/lib/world-messages.js')
  const reader=await import(library+'/lib/login.js')
  const txt=s=>cat(u(s.length,2),Buffer.from(s))
  const wide=s=>cat(u(s.length),Buffer.from(s,'utf16le'))
  const list=(values,encode)=>cat(u(values.length),...values.map(encode))
  function wire(e,api){
    const packet=cat(u(2,2),u(reader.opcode('SuiCreatePageMessage')),u(e.page),txt(e.template),
      list(e.commands,r=>cat(u(r.code,1),list(r.wide,wide),list(r.narrow,txt))),
      net(+e.object),...e.location.map(()=>u(0x7f7fffff)),u(e.range?0x41800000:0))
    const decoded=raw.parseWorld(packet,{id:'11'})
    assert.deepEqual(decoded,e)
    api.raw(packet,decoded)
    api.receive(decoded)
  }
  for(const associated of [false,true])for(const earlyReceipt of [false,true]){
    const f=setup({sui,wire,associated,earlyReceipt})
    const row=await f.go()
    assert.equal(row.wearer_matches,true,JSON.stringify(row))
    assert.equal(row.prompt_binding,associated?'object':'correlated')
    assert.deepEqual(f.answers,[{page:4,index:0,values:[]}])
    assert.equal(raw.pageResponse(4,0,[]).subarray(6).toString('hex'),'04000000000000000000000000000000')
  }
})
test('C826 refusal, missing association, stale close, duplicate and callback mismatch stay unanswered',async()=>{
  for(const opts of [{command:1},{intermediate:close(4)},{intermediate:info(4)},
           {intermediate:page(4,true)},{intermediate:choice(45)},
           {beforeConfirm:close(4)},{beforeConfirm:page(4,true)},
           ...[p=>p.location[0]=0,p=>p.commands[0].narrow[2]='unknown',p=>p.commands[1].narrow[1]='x',
               p=>p.update=true,p=>p.commands.pop(),p=>p.object='44',p=>p.range=0].map(change=>({change}))]){
    const f=setup(opts)
    const result=await f.go()
    assert.equal(result.issue,'unverified')
    assert.equal(typeof result.checkpoint,'string')
    assert.equal(typeof result.detail,'string')
    if(opts.command)assert.equal(result.command,'refused')
    assert.equal(f.events.filter(x=>x==='equip').length,1)
    assert.deepEqual(f.answers,[])
    assert.ok((await f.go()).issue)
    assert.deepEqual(f.answers,[])
  }
})
test('C826 generated worker uses native visible normal transfer sequence, then native target and body',async()=>{
  const line=program().match(/equip:\(item,piece\)=>\{const seq=([^;]+);/)
  assert.ok(line)
  const next=new Function('return new class{#sequence=1;run(){return '+line[1]+'}}')()
  const seq=next.run()
  assert.equal(seq,0x40000040)
  if(!library)return
  const {readFileSync}=await import('node:fs')
  const {extendArmor236}=await import('../swg_test_studio/armor236.mjs')
  const file=library+'/lib/world-messages.js'
  const raw=readFileSync(file,'utf8')
  assert.equal(hash(raw),'4ee89c325183e72a29d2c68af002e4e84b2c42888e5b6aae38c053dd3656c311')
  const src=extendArmor236(raw).replaceAll("from './","from 'file://"+library+"/lib/")
  const {equip236}=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'))
  const frame=equip236('4100000111','5100000112','gloves_camo',seq)
  assert.equal(frame.readUInt32LE(10),278)
  assert.equal(frame.readBigInt64LE(14),4100000111n)
  assert.equal(frame.readUInt32LE(26),seq)
  assert.equal(frame.readUInt32LE(30),0x18726ca1)
  assert.equal(frame.readBigInt64LE(34),5100000112n)
  assert.equal(frame.subarray(46).toString('utf16le'),' 4100000111 0 0.000000 0.000000 0.000000')
})
