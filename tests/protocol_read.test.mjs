import { test } from 'node:test'
import assert from 'node:assert/strict'
import { baseline } from '../swg_test_studio/protocol_read.mjs'

class Reader {
  pos=0
  constructor(packet){this.packet=packet}
  read(n){const i=this.pos; this.pos+=n; if(this.pos>this.packet.length) throw Error(); return i}
  u16(){return this.packet.readUInt16LE(this.read(2))}
  u32(){return this.packet.readUInt32LE(this.read(4))}
  int(){return this.packet.readInt32LE(this.read(4))}
  byte(){return this.packet[this.read(1)]}
  text(){const count=this.u16(),i=this.read(count); return this.packet.subarray(i,i+count).toString()}
  float(){return this.packet.readFloatLE(this.read(4))}
  id(){return String(this.packet.readBigInt64LE(this.read(8)))}
}
const z=n=>Buffer.alloc(n)
const cat=(...parts)=>Buffer.concat(parts)
const u=n=>{const b=z(4);b.writeUInt32LE(n);return b}
const count=n=>Buffer.from([n,0])
const str=s=>cat(count(s.length),Buffer.from(s))
test('complete owner command baseline required for presence and absence',()=>{
 const prefix=cat(count(16),z(8),u(2),z(12),u(1),z(5),str('mod'),z(8),z(44),z(8))
 const present=cat(prefix,u(1),z(5),str('place_streetlamp'),u(1),u(8))
 assert.equal(baseline(new Reader(present),'OERC'),'present')
 assert.equal(baseline(new Reader(cat(prefix,z(12))),'OERC'),'absent')
 assert.throws(()=>baseline(new Reader(present.subarray(0,-1)),'OERC'))
 assert.throws(()=>baseline(new Reader(cat(prefix,u(1),z(4),u(1))),'OERC'))
})
test('city role requires a complete, consistent player package',()=>{
 for (const [role,title] of ['not_citizen','mayor','militia','citizen'].entries()){
   const packet=cat(count(17),z(4),str(''),z(4),str(''),z(21),str(role?'town':''),Buffer.from([role]),z(28))
   assert.equal(baseline(new Reader(packet),'YALP'),title)
   assert.throws(()=>baseline(new Reader(packet.subarray(0,-1)),'YALP'))
 }
})

import { packedDatapad, shipTerminal } from '../swg_test_studio/ship_terminal.mjs'

test('own packed slot is bounded and rejects duplicate identity or truncated data',()=>{
 const slot=cat(str(''),u(1),u(42),u(0),u(123),z(1))
 const prefix=cat(count(34),z(12+1+8+4+24),z(2+4+4+24+2+8+4+16+1+8+16))
 const read=(n,entries)=>packedDatapad(new Reader(cat(prefix,u(n),u(1),entries)),123,99)
 assert.equal(read(1,slot),'42')
 assert.throws(()=>read(2,cat(slot,slot)))
 assert.throws(()=>read(1,slot.subarray(0,-1)))
 assert.throws(()=>read(129,z(0)))
})

test('No non-notifying use, stale, reordered or uncorrelated terminal actions',async()=>{
 for (const reason of ['disabled','nonotify','stale','expiry','wrong','moved','duplicate','update']) {
   const sent=[]
   const state={view:{title:'Test Center Terminal',prompt:'Current Testing Options:',rows:Array(9).fill('no').concat('Ships'),
      buttons:[{role:'ok',event:0}],layout:'list',list:true},options:new Map(),subscriptions:[]}
   if (reason==='moved') state.view.rows.reverse()
   if (reason==='duplicate') state.view.rows.push('Ships')
   const controls={use:id=>{
     sent.push(id)
     machine.receive({type:'page',page:1,object:reason==='wrong'?'9':id,range:16,update:reason==='update'})
     if(reason==='stale') machine.receive({type:'pageClose',page:2})
   },answer:()=>sent.push('unexpected')}
   const machine=shipTerminal({actor:'1',valid:()=>reason!=='expiry',controls,sui:{buildPage:()=>state}})
   const r=await machine.inspect('2',[{type:21,item:1,parent:0,label:'',flags:reason==='disabled'?2:reason==='nonotify'?1:3}])
   assert.equal(r.yt2400,'unknown')
   assert.deepEqual(sent,['expiry','disabled','nonotify'].includes(reason)?[]:['2'])
 }
})

import { ordinary } from '../swg_test_studio/protocol_read.mjs'
test('the one new Jedi banner must stay in the watched bag and use the same fresh menu',async()=>{
  class Index extends Map {
    constructor(resolve) { super(); this.resolve=resolve }
    children(parent){ return [...this.values()].filter(row=>row.parent===parent) }
    apply(e){ this.set(e.id,{...e,ready:true,template:this.resolve(e.template)}) }
  }
  for(const scenario of ['offered','wrongBag','retired','oldMenu','existing','wrongTemplate']) {
    const task={mode:'city',fixture636:true,attempt:'sample',expires:Date.now()/1000+20}
    const client=ordinary(task,'1',Index,{opcode:x=>x})
    const spawn=(id,parent,template,present=true)=>client.receive({type:'object',present,id,parent,template})
    const jedi='object/tangible/furniture/decorative/shared_banner_jedi.iff'
    spawn('1','0','player')
    spawn('2','1','object/tangible/inventory/shared_character_inventory.iff')
    if(scenario==='existing') spawn('3','2',jedi)
    const sent=[]
    client.bind({menu:(id,sequence)=>{
      sent.push(id)
      const entries=[7,111].map((type,n)=>({item:n+1,parent:0,type,flags:1,label:''}))
      client.receive({type:'menu',id,sequence,entries})
    }})
    const watch=await client.run()
    if(scenario==='existing') {
      assert.equal(watch.watching,null)
      await assert.rejects(client.banner636('3'))
      continue
    }
    assert.equal(watch.actor_ready,true)
    if(scenario==='retired') spawn('3','2',jedi,false)
    if(scenario==='oldMenu') client.receive({type:'menu',id:'3',sequence:1,entries:[]})
    spawn('3',scenario==='wrongBag'?'9':'2',scenario==='wrongTemplate'?'different':jedi)
    const response=await client.banner636('3')
    assert.equal(response.menu111,scenario==='offered'?'enabled':'unknown')
    assert.deepEqual(sent,scenario==='offered'?['3']:[])
    await assert.rejects(client.banner636('3'))
  }
})

test('passive inspection recognizes a caller-selected ship without terminal access', async () => {
  class Index extends Map {
    constructor(resolve) { super(); this.resolve = resolve }
    children(parent) { return [...this.values()].filter(row => row.parent === parent) }
    apply(e) { this.set(e.id, {...e, ready:true, template:this.resolve(e.template)}) }
  }
  const shipTemplates = {device:'object/intangible/ship/shared_custom.iff'}
  const task = {mode:'ship', shipTemplates, attempt:'sample', expires:Date.now()/1000+5}
  const create = t => ordinary(t, '1', Index, {opcode:x=>x})
  assert.throws(() => create({...task, terminal:true}))
  assert.throws(() => create({...task, shipTemplates:{device:'object/player/shared_player.iff'}}))
  const client = create(task)
  const spawn = (id, parent, template) => client.receive({type:'object',present:true,id,parent,template})
  spawn('1','0','player')
  spawn('2','1','object/tangible/datapad/shared_character_datapad.iff')
  spawn('3','2',shipTemplates.device)
  client.bind({menu:() => assert.fail('unexpected menu')})
  const result = await client.run()
  assert.deepEqual(result.ship_templates.map(row => row.kind), ['device'])
  assert.equal(result.yt_templates, undefined)
})
