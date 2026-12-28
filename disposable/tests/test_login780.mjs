// Isolated Node test process. Replace dgram before loading the pinned modules.
// No UDP socket, game peer or character creation is permitted in this test.
import test, {after} from 'node:test'
import assert from 'node:assert/strict'
import dgram from 'node:dgram'
import {EventEmitter} from 'node:events'
import {syncBuiltinESMExports} from 'node:module'
import {load,enroll} from '../fresh_create.mjs'

const username='qa'+'e'.repeat(28)
const input={username,name:'Badogihaku',ticket:{id:'Controller-P03-727',
  profession:'medic_1a',expires:Math.floor(Date.now()/1000)+300}}
const u=(n,size=4)=>{const b=Buffer.alloc(size);b.writeUIntLE(n,0,size);return b}
const cat=(...parts)=>Buffer.concat(parts)
const text=s=>cat(u(s.length,2),Buffer.from(s))
const msg=(op,...fields)=>cat(u(fields.length+1,2),u(opcode(op)),...fields)
let scenario,opened=0,requests=0,closed=0,game=0

class Offline extends EventEmitter {
  connect(port,host,ready){
    assert.deepEqual([port,host],[44453,'127.0.0.1'])
    queueMicrotask(ready)
  }
  close(){++closed}
  send(packet,callback){
    const incoming=data=>queueMicrotask(()=>this.emit('message',data))
    let seq=0
    const push=data=>incoming(cat(Buffer.of(0,9,0,seq++),data))
    switch(packet.readUInt16BE()){
      case 1:
        if(['EPERM','EACCES','ECONNREFUSED'].includes(scenario)){
          const error=Object.assign(new Error('synthetic socket failure'),{code:scenario})
          queueMicrotask(()=>this.emit('error',error))
          return
        }
        // Confirm the generated handshake code with a synthetic 496-byte MTU.
        incoming(cat(Buffer.of(0,2),packet.subarray(6,10),Buffer.alloc(7),Buffer.of(0,0,1,240)))
        return
      case 9: {
        ++requests
        const r=new Reader(packet.subarray(4))
        assert.equal(r.u16(),4)
        assert.equal(r.u32(),opcode('LoginClientId'))
        assert.equal(r.text(),username)
        assert.equal(r.text(),'')
        assert.equal(r.text(),'20100225-17:43')
        assert.equal(r.pos,r.packet.length)
        if(scenario==='closed')return incoming(Buffer.of(0,29))
        if(scenario==='rejected')return push(msg('ErrorMessage'))
        push(msg('LoginClientToken',cat(u(4),Buffer.alloc(4,1)),u(37),text(username)))
        push(msg('LoginEnumCluster',cat(u(1),u(7),text('swg'),u(0)),u(8)))
        push(msg('LoginClusterStatus',cat(u(1),u(7),text('synthetic'),u(44463,2),u(49153,2),
          u(1),u(0),u(8),u(0),u(2),Buffer.of(0),u(100),u(10))))
        if(scenario==='occupied'){
          const name=Buffer.from('Other','utf16le')
          return push(msg('EnumerateCharacterId',cat(u(1),u(5),name,u(0),u(22),u(0),u(7),u(1))))
        }
        if(scenario!=='missing')push(msg('EnumerateCharacterId',scenario==='truncated'?u(0,2):u(0)))
        return
      }
      case 5: callback?.();return
      case 21: return
      default: assert.fail('Unexpected transport packet')
    }
  }
}

const original=dgram.createSocket
after(()=>{dgram.createSocket=original;syncBuiltinESMExports()})
dgram.createSocket=()=>{++opened;return new Offline()}
syncBuiltinESMExports()
const {opcode,Reader,exchange}=await load(process.env.STUDIO_TEST_LIBRARY)
const target={host:'127.0.0.1',port:44453}
const login=(where,account,options)=>exchange(where,account,{...options,timeoutMs:100})
const deps={opcode,Reader,exchange:login,GamePeer:class {
  constructor(){++game;throw Error('Unexpected game handoff')}
}}

test('explicit empty roster preserves the fresh enrollment handoff',async()=>{
  scenario='empty'
  const prev=requests
  const out=await login(target,{username},{selection:'empty'})
  assert.deepEqual(out.characters,[])
  assert.equal(out.station,37)
  assert.equal(out.gamePort,44463)
  assert.deepEqual(out.token,Buffer.alloc(4,1))
  out.token.fill(0)
  assert.equal(requests,prev+1)
  assert.equal(closed,opened)
})

test('an occupied roster is refused without selecting any existing character',async()=>{
  scenario='occupied'
  await assert.rejects(login(target,{username},{selection:'empty'}),{code:'account-not-empty'})
  assert.deepEqual(await enroll(input,deps),{status:'blocked',reason:'account-not-empty'})
  assert.equal(closed,opened)
  assert.equal(game,0)
})

for(const [mode,code] of [['missing','incomplete'],['truncated','protocol'],['rejected','rejected'],
  ['closed','closed'],['EPERM','denied'],['EACCES','denied'],['ECONNREFUSED','offline']]){
  test('login stops before enrollment on '+mode,async()=>{
    scenario=mode
    await assert.rejects(login(target,{username},{selection:'empty'}),{code})
    const prev=opened
    assert.deepEqual(await enroll(input,deps),{status:'blocked',reason:'login-'+code})
    assert.equal(opened,prev+1)
    assert.equal(closed,opened)
    assert.equal(game,0)
  })
}
test('unexpected exception retains no raw detail and cannot start the game peer',async()=>{
  const prev=opened
  const result=await enroll(input,{...deps,exchange:()=>{throw Error('synthetic detail')}})
  assert.deepEqual(result,{status:'blocked',reason:'login-unexpected'})
  assert.equal(opened,prev)
  assert.equal(game,0)
})

test('local admission sends no packet and distinguishes OS refusals before accepting',async()=>{
  const {localRoute}=await import('../fresh_create.mjs')
  let closed=0
  class Local extends EventEmitter{
    constructor(code){super();this.code=code}
    connect(port,host,cb){
      assert.deepEqual([port,host],[44453,'127.0.0.1'])
      if(this.code)this.emit('error',{code:this.code})
      else cb()
    }
    close(){closed++}
  }
  for(const [code,want] of [[null,'ready'],['EACCES','denied'],['EPERM','denied'],['EHOSTUNREACH','unavailable']])
    assert.equal(await localRoute(()=>new Local(code)),want)
  assert.equal(closed,4)
})
