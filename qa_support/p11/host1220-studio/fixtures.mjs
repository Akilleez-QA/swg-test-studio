import {decode248,observer248,fallback} from '../gcw1219-studio/contribution248.mjs'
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
export {fixture,frame,binding}
