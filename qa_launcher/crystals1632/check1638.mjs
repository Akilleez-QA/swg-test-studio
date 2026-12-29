import {owner1638} from './owner1638.mjs'
import assert from 'node:assert/strict'
import {pathToFileURL} from 'node:url'
const {radial}=await import(pathToFileURL(process.argv[2]+'/radial.mjs'))
const sui=await import(pathToFileURL(process.argv[3]+'/sui.js'))
const h=x=>x.repeat(64),g={caseId:'SWG-1199',owner:'11',peer:'12',ownerBag:'13',peerBag:'14',ownerSession:h('a'),peerSession:h('b'),sha:h('c'),generation:h('d'),issuedAt:1,expiresAt:500}
const title='@jedi_spam:confirm_tune_title',prompt='@jedi_spam:confirm_tune_prompt'
const prop=(w,k,v)=>({code:3,narrow:[w,k],wide:[v]})
const page={type:'page',object:'0',range:0,template:'Script.messageBox',page:17,update:false,commands:[
 ...[9,10].map(n=>({code:5,narrow:['',String.fromCharCode(n),'handleVerifyTune'],wide:[]})),
 prop('','Size','250,175'),prop('bg.caption.lblTitle','Text',title),prop('Prompt.lblPrompt','Text',prompt),
 prop('btnRevert','Enabled','False'),prop('btnRevert','Visible','False'),prop('btnCancel','Text','@cancel'),prop('btnOk','Text','@ok')]}
async function check(stop,mutate){
 let x,clock=10
 const calls=[],index=new Map([['13',{parent:'11'}],['15',{id:'15',parent:'13',arrangement:-1,present:true,ready:true,life:1}]])
 const send=name=>(r,q,c)=>{calls.push(name);if(name==='ok')assert.equal(c.index,0);return {name}}
 const consumer=owner1638(g,{capture:()=>x,now:()=>clock,tune283:send('tune'),tuneOK:send('ok'),remove157:send('remove')},{radial,sui})
 for(const [kind,n] of [['tune',3],['ok',5],['remove',11]]){
  const epoch=kind==='remove'?h('e'):g.ownerSession,key=g.sha+'/'+n+'/'+kind,life=epoch+'1',sequence=kind==='remove'?0:255
  const entries=[{item:1,type:157,parent:0,label:'@ui_radial:no_trade_removable',flags:3}]
  if(kind==='tune')entries.push({item:2,type:283,parent:0,label:'@jedi_spam:tune_crystal',flags:3})
  const menu={id:'15',life,actor:'11',epoch,visible:true,fresh:true,parent:'13',onlyDirect:true,examineLife:life,examineId:'15',freshAttributes:true,entries,sequence,replySequence:sequence}
  const args=kind==='ok'?{actor:'11',button:'OK',pid:17}:{actor:'11',item:'15',menu,type:kind==='tune'?283:157}
  const q={scope:g,key,kind,epoch,maul:'15',windu:'16',args}
  x={key,maul:'15',windu:'16',peerSession:g.peerSession,life,indexLife:1,fresh:true,until:100,sequence,
   view:{actor:'11',session:epoch,attempt:g.sha,generation:g.generation,current:true,ordinary:true,clear:true,complete:true,scene:'tatooine',index:kind==='remove'?structuredClone(index):index},
   snapshotKey:g.sha+(kind==='remove'?'/9/locked':'/2/issued'),snapshotMenu:structuredClone(menu),reply:{type:'menu',id:'15',sequence,entries:structuredClone(entries)},
   page:structuredClone(page),questionPage:structuredClone(page),uniquePending:true,questionLife:1,pageLife:1,questionKey:g.sha+'/4/question',tuneKey:g.sha+'/3/tune',
   question:{kind:'question',sha:g.sha,generation:g.generation,epoch,actor:'11',item:'15',life,correlated:true,pid:17,title,prompt,buttons:'OK_CANCEL',template:page.template,at:15}}
  const run=()=>consumer[kind==='ok'?'confirmCurrent':'selectCurrent']({key},q)
  if(stop===kind){
   mutate(x,q)
   const before=calls.length
   await assert.rejects(run);await assert.rejects(run);assert.equal(calls.length,before)
   assert.equal(consumer.issue().kind,kind)
   return
  }
  assert.deepEqual(await run(),{name:kind})
  clock+=10
  if(kind==='remove')await assert.rejects(run)
 }
 assert.deepEqual(calls,['tune','ok','remove'])
}
await check()
for(const f of [x=>x.view.actor='12',x=>x.indexLife++,x=>x.reply.sequence--,x=>x.fresh=false,x=>x.until=10,
 (x,q)=>q.args.item='16', (x,q)=>{for(const a of [x.reply,x.snapshotMenu,q.args.menu])a.entries[1].flags=2}])await check('tune',f)
for(const f of [x=>x.page.commands[0].narrow[2]=x.questionPage.commands[0].narrow[2]='other',x=>x.questionLife++,x=>x.page.commands[2].wide[0]=x.questionPage.commands[2].wide[0]='other',x=>x.page.update=true,x=>x.uniquePending=false,x=>x.sequence++,x=>x.question.pid++])await check('ok',f)
for(const f of [x=>x.reply.sequence++,x=>x.view.session=g.ownerSession,x=>x.snapshotKey=g.sha+'/2/issued'])await check('remove',f)
console.log('owner1638 offline checks passed')
