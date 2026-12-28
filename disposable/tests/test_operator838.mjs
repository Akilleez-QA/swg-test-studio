// Offline private-pipe and ordinary-exit orchestration. No client loaded.
import {readFileSync} from 'node:fs'
import {EventEmitter} from 'node:events'
import assert from 'node:assert/strict'
import test from 'node:test'

const text=readFileSync(new URL('../operator838.mjs',import.meta.url),'utf8')
const codec="import {setTimeout as sleep} from 'node:timers/promises'\n"+
  "const {runtime838,solo838,runCache838,result838,owners838,world838,wire825,pair838,pairGuard838}=globalThis.test838\n"+
  text.slice(text.indexOf('const need='),text.indexOf('if(process.argv'))+
  '\nexport {operate,channel}'
let index=0
async function run(pair=false,opts={}){
  const sent=[],requested=[]
  const task={id:pair?'Controller-P09-400':'Controller-P09-68',attempt:'synthetic',generation:'local',
    profiles:{actor:{characterId:'72'}}}
  const tasks={actor:{mode:'cache68imperial',expires:Math.floor(Date.now()/1000)+60}}
  const setup={actor:'72',attempt:task.attempt,generation:task.generation,recipe:'cache68imperial'}
  const input=new EventEmitter()
  input.close=()=>input.emit('close')
  const give=x=>input.emit('line',typeof x==='string'?x:JSON.stringify(x))
  const ownerState={phase:'inside',issue:null,settled:true}
  const receipts={attempted:0}
  const client={measured:true,issue:null,response:'s_20'}
  let active=false,reloading=false,settles=0,attachment,leaveCalls=0,placed=false,arrivalChecks=0
  const exits={actor:'loggedOut',...(pair?{partner:opts.drop?'disconnected':'loggedOut'}:{})}
  globalThis.test838={
    async runtime838({bind,fail,end}){
      return {
        async start(){
          if(opts.fail){fail('clock-timeout');throw Error('sensitive')}
          attachment=bind()
          active=true
          return true
        },
        current:()=>active&&!reloading,
        async settle(){settles++;reloading=false;return true},
        async placed(){
          assert(!pair&&!placed)
          await this.settle()
          placed=true
        },
        async leave(){
          if(!leaveCalls++){
            active=false
            attachment?.close()
            end(exits)
          }
          return exits
        }
      }
    },
    solo838({self}){
      return {arrived(row){
        assert.deepEqual(row,setup)
        arrivalChecks++
        if(opts.late&&arrivalChecks===1){reloading=true;return false}
        return !(opts.lost&&placed)
      },client:()=>{assert(placed&&!reloading);return {self}},bind:()=>({close(){
        if(opts.contradiction)Object.assign(client,{issue:'directed',measured:false,response:null})
      }})}
    },
    async runCache838({client:actor,call,guard}){
      assert.equal(guard(),true)
      assert.equal(await call('arrival',{}),true)
      await actor.self({index:1,sequence:11})
      return {...client}
    },
    result838(){return {...client}},
    owners838(){return {status:()=>ownerState,report:()=>receipts,close(){}}},
    pairGuard838:guard=>guard,
    async pair838({call,guard}){
      assert.equal(guard(),true)
      ownerState.phase='moving'
      await call('arm',{phase:'inside'})
      assert.equal(guard(),true)
      assert.equal(reloading,false)
      ownerState.phase='armed'
      await call('issue',{phase:'inside'})
      return {recipe:'burst400',attempted:1,sent:1,measured:false,issue:'pair-effects'}
    }
  }
  const {channel,operate}=await import('data:text/javascript;base64,'+Buffer.from(codec).toString('base64')+'#'+ ++index)
  delete globalThis.test838
  const done=channel(input,p=>{
    sent.push(p)
    if(p.event==='ends')return
    requested.push(p.op)
    queueMicrotask(()=>{
      if(opts.deny===p.op){
        if(opts.mode==='eof')return input.close()
        return give(opts.mode??{ok:false})
      }
      let value=true
      if(!pair&&p.op==='setup'){value=setup;reloading=!!opts.reload}
      if(p.op==='arm'){
        assert.equal(attachment.transit('partner',{phase:'loading',position:[2484,8,4785],scene:'terrain/tatooine.trn'}),true)
        assert.equal(attachment.transit('partner',{phase:'loading',position:[2484,8,4795],scene:'terrain/tatooine.trn'}),false)
        reloading=true
        value={expires_ms:Date.now()+1000}
      }
      give({ok:true,value})
      if(opts.duplicate===p.op)give({ok:true,value})
    })
  },operate)
  give({task,tasks,events:{},root:'unused',hashes:{}})
  const frame=await done
  assert.equal(sent.filter(e=>e.event==='ends').length,1)
  assert.deepEqual(frame.exits,exits)
  assert(!JSON.stringify(frame).includes('sensitive'))
  return {requested,frame,settles,arrivalChecks}
}
test('single setup and walk callback followed by post-logout recheck',async()=>{
  const {requested,frame}=await run(false,{contradiction:true})
  assert.deepEqual(requested,['setup','arrival','self'])
  assert.equal(frame.result.measured,false)
  assert.equal(frame.result.issue,'directed')
})
test('Cache waits for the entry scene and its clocks regardless of setup reply order',async()=>{
  for(const opt of [{late:true},{reload:true}]){
    const {requested,frame,settles,arrivalChecks}=await run(false,opt)
    assert.deepEqual(requested,['setup','arrival','self'])
    assert.equal(frame.result.measured,true)
    assert.equal(settles,1)
    assert.equal(arrivalChecks,opt.late?3:2)
  }
  const {requested,frame}=await run(false,{reload:true,lost:true})
  assert.deepEqual(requested,['setup'])
  assert.equal(frame.result.stage,'setup')
  assert.equal(frame.result.measured,false)
})
test('Burst settles both owners after authorized placement before issuing',async()=>{
  const {requested,frame,settles}=await run(true,{drop:true})
  assert.deepEqual(requested,['setup','arm','issue'])
  assert.equal(settles,1)
  assert.equal(frame.exits.partner,'disconnected')
  assert.equal(frame.result.sent,1)
})
test('denial, EOF, explicit leave, malformed and extra replies cannot advance',async()=>{
  for(const option of [{},{mode:'eof'},{mode:'leave'},{mode:'not JSON'},
    {mode:{ok:true,value:true,extra:1}},{mode:{ok:true}}]){
    const {requested,frame}=await run(false,{deny:'setup',...option})
    assert.deepEqual(requested,['setup'])
    assert.deepEqual(frame.result,{measured:false,issue:'scope',stage:'setup'})
  }
  const {requested,frame}=await run(false,{duplicate:'setup'})
  assert.deepEqual(requested,['setup'])
  assert.equal(frame.result.measured,false)
})
test('an early clock failure is classified without a setup request',async()=>{
  const {requested,frame}=await run(false,{fail:true})
  assert.deepEqual(requested,[])
  assert.deepEqual(frame.result,{measured:false,issue:'scope',stage:'clock-timeout'})
})
