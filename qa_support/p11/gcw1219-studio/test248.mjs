import {test} from 'node:test'
import assert from 'node:assert/strict'
import {decode248,observer248,fallback} from './contribution248.mjs'
function fixture(page,percent){
  const commands=[],push=(code,narrow,...wide)=>commands.push({code,narrow,wide})
  const prop=(w,p,t)=>push(3,[w,p],t)
  for(const n of [9,10])push(5,['',String.fromCharCode(n),'onGcwPersonalContributionTableDictionaryResponse',
    'comp.TablePage.table','LogicalRowIndex','comp.TablePage.table','SelectedRow'])
  prop('btnCancel','Enabled','False')
  prop('btnCancel','Visible','False')
  prop('btnOk','Text','@ok')
  prop('bg.caption.lblTitle','Text','@gcw:gcw_personal_contribution_war_terminal_menu')
  prop('comp.Prompt.lblPrompt','Text','Friendly base bonus at your location: '+percent+'%\n'+fallback)
  prop('btnExport','Visible','true')
  const ds='comp.TablePage.dataTable'
  push(1,[ds])
  for(const [n,label,rows] of [['0','GCW Region/Category',['@gcw_regions:alpha','@gcw_regions:beta']],
    ['1','Time Of Last Contribution',['2026-12-28 13:20:00 UTC','2026-12-28 13:21:00 UTC']]]){
    push(8,[ds,'Name'],n)
    prop(ds+'.'+n,'Label',label)
    prop(ds+'.'+n,'Type','text')
    rows.forEach((v,i)=>{push(4,[ds+'.'+n,'Name'],'data'+i);prop(ds+'.'+n+'.data'+i,'Value',v)})
  }
  return {type:'page',page,update:false,object:'0',range:0,location:Array(3).fill(Math.fround(3.4028234663852886e38)),template:'Script.tablePage',commands}
}
const binding={scope766:'C766AUTO',kind:'ordinary',plan_kind:'protocol',attempt:'a'.repeat(32),
  generation:'b'.repeat(64),build:'c'.repeat(64),authorization_sha:'d'.repeat(64),actor:'101',pad:'102',
  scene:'tatooine',epoch:1,peer:'same',region:'test',header:fallback,
  hqs:['','_pvp'].map((v,i)=>({id:String(103+i),template:'object/building/faction_perk/hq/hq_s04_imp'+v+'.iff',position:[i?900:-900,0,0]}))}
const frame=cursor=>({binding,cursor,current:true,ground:true,ordinary:true,otherEligible:0,eligible:true,faction:'imperial',
  onlyPair:true,loaded:true,awardCursor:50,coverage:cursor<=2?'outside':'inside',position:[0,0,cursor<=2?1210:1190],
  previousClosed:cursor>2,ordinaryCrossing:cursor>2,observedSend:true,onlyOutstanding:true,owner:'101',target:'102',parentMenu:115,menu:113,
  label:'@gcw:gcw_personal_contribution_war_terminal_menu',freshOffer:true,padTemplate:'object/tangible/droid/war_intel_datapad.iff'})
function outside(){
  const r=observer248(binding)
  r.selected(frame(1))
  assert.equal(r.receive(frame(2),fixture(7,0)),true)
  return r
}
test('two populated distinct pages, local calendar and original row order',()=>{
  const r=outside()
  assert.throws(()=>r.result())
  r.selected(frame(3))
  r.receive(frame(4),fixture(8,22))
  const result=r.result()
  assert.deepEqual(result.percent,[0,22]);assert(result.unchanged&&result.expectedPercent)
  assert.deepEqual(result.rows,[2,2])
  assert.throws(()=>r.selected(frame(5)))
})
test('preserve actual unexpected percentage and row drift',()=>{
  const r=outside(),e=fixture(8,10)
  e.commands.at(-1).wide[0]='2026-12-28 13:22:00 UTC'
  r.selected(frame(3));r.receive(frame(4),e)
  assert(!r.result().unchanged&&!r.result().expectedPercent)
})
test('ordered shape, complete columns, no extra callbacks or altered header',()=>{
  const good=fixture(1,0)
  for(const i of good.commands.keys()){
    const e=structuredClone(good);e.commands.splice(i,1);assert.throws(()=>decode248(e))
  }
  for(const bad of [{page:-1},{object:'101'},{range:5},{location:[0,0,0]},{template:'Script.listBox'},{unsupported:true},{update:true}])
    assert.throws(()=>decode248({...good,...bad}))
  for(const i of [0,5,6,10,11,13,15,22]){
    const e=structuredClone(good)
    if(i===0)e.commands[i].narrow[2]='wrong'
    else e.commands[i].wide=['wrong']
    assert.throws(()=>decode248(e))
  }
  const empty=structuredClone(good)
  empty.commands=empty.commands.filter(c=>!(c.code===4||c.narrow[1]==='Value'))
  assert.throws(()=>decode248(empty))
})
test('reject wrong observer, target, intervening contribution, missing 3D coverage, duplicate and stale data',()=>{
  for(const change of [{binding:{...binding,actor:'110'}},{target:'105'},{cursor:2},{awardCursor:51},
    {previousClosed:false},{loaded:false},{ordinaryCrossing:false},{otherEligible:1},{menu:115},{position:[0,0,1200]},
    {position:[0,200,1190]},{position:[0,NaN,1190]},{freshOffer:false},{onlyOutstanding:false}]){
    const r=outside()
    assert.throws(()=>r.selected({...frame(3),...change}))
  }
  const r=outside()
  r.selected(frame(3))
  assert.throws(()=>r.receive(frame(4),fixture(7,22)))
})
test('no answer, never count unrelated pages or early closes',()=>{
  const r=observer248(binding)
  assert.equal(r.receive(frame(0),{type:'pageClose',page:7}),false)
  r.selected(frame(1))
  assert.equal(r.receive(frame(2),{type:'page',template:'Script.messageBox',page:5,commands:[]}),false)
  assert.throws(()=>r.result())
  assert.throws(()=>r.receive({...frame(2),cursor:3},fixture(7,0)))
})
