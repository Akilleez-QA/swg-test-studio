// One factory per admitted A1632 pair. Bind the same closures across owner reload.
// Studio retains authorization, sequence allocation, send, journal and receipts.
import {isDeepStrictEqual as same} from 'node:util'
class Hold extends Error {}
const need=(ok,k)=>{if(!ok)throw new Hold(k)}
const title='@jedi_spam:confirm_tune_title',prompt='@jedi_spam:confirm_tune_prompt'
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const digest=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x)&&!/^0+$/.test(x)
const props=[['','Size','250,175'],['bg.caption.lblTitle','Text',title],['Prompt.lblPrompt','Text',prompt],
 ['btnRevert','Enabled','False'],['btnRevert','Visible','False'],['btnCancel','Text','@cancel'],['btnOk','Text','@ok']]
function okOnly(page,pid,sui){
 need(Number.isInteger(pid)&&pid>0&&pid<=0x7fffffff&&page?.type==='page'&&page.page===pid&&
  page.template==='Script.messageBox'&&page.update===false&&!page.unsupported&&page.object==='0'&&page.range===0,'page')
 const c=page.commands
 need(Array.isArray(c)&&c.length===9,'commands')
 for(let i=0;i<9;i++){
  const [widget,key,value]=props[i-2]??[]
  need(i<2?c[i].code===5&&same(c[i].wide,[])&&same(c[i].narrow,['',String.fromCharCode(9+i),'handleVerifyTune']):
   c[i].code===3&&same(c[i].narrow,[widget,key])&&same(c[i].wide,[value]),i<2?'subscription':'properties')
 }
 // Stock lib/sui rejects layout Size. Validate it above, omit only that property
 // in the read-only projection. Subscription positions are unchanged.
 const state=sui.buildPage({...page,commands:c.filter((_,i)=>i!==2)},undefined,x=>x)
 const v=state.view
 need(v.layout==='message'&&v.title===title&&v.prompt===prompt&&!v.disabled&&!v.input&&!v.list&&
  v.buttons.length===2&&v.buttons.every((b,i)=>!b.disabled&&b.role===(i?'cancel':'ok')&&b.label===(i?'@cancel':'@ok')),'controls')
 const response=sui.pageValues(state,{event:v.buttons[0].event})
 need(response.close===true&&response.index===0&&same(response.values,[]),'ok')
 return response
}
export function owner1638(grant,studio,{radial,sui}){
 const g=structuredClone(grant)
 need(g.caseId==='SWG-1199'&&[g.sha,g.generation,g.ownerSession,g.peerSession].every(digest)&&
  g.ownerSession!==g.peerSession&&Number.isSafeInteger(g.issuedAt)&&Number.isSafeInteger(g.expiresAt)&&
  typeof radial==='function'&&typeof sui?.buildPage==='function'&&typeof sui.pageValues==='function'&&
  ['capture','now','tune283','tuneOK','remove157'].every(k=>typeof studio?.[k]==='function'),'unsupported-1199')
 let next='tune',tune,last=g.issuedAt,first=null
 async function use(method,res,req){
  const kind=next
  next=null
  let phase='order'
  try{
   need(kind&&method===(kind==='ok'?'confirm':'select')&&req?.kind===kind,'order')
   const q=structuredClone(req),r=structuredClone(res),a=q.args
   const prefix=g.sha+'/',key=prefix+({tune:3,ok:5,remove:11}[kind])+'/'+kind
   const ids=[g.owner,g.peer,g.ownerBag,g.peerBag,q.maul,q.windu]
   need(r.key===key&&q.key===key&&same(q.scope,g)&&a.actor===g.owner&&ids.every(id)&&new Set(ids).size===6,'binding')
   need(kind==='remove'?digest(q.epoch)&&![g.ownerSession,g.peerSession].includes(q.epoch):q.epoch===g.ownerSession,'session')
   phase='capture'
   const x=studio.capture(structuredClone(r),structuredClone(q)),v=x.view,o=v.index.get(q.maul)
   need(x.key===key&&x.peerSession===g.peerSession&&v.attempt===g.sha&&v.generation===g.generation&&
    v.session===q.epoch&&v.actor===g.owner&&v.scene==='tatooine'&&v.current===true&&v.ordinary===true&&
    v.clear===true&&v.complete===true&&x.maul===q.maul&&x.windu===q.windu&&
    (!tune||tune.maul===q.maul&&tune.windu===q.windu),'current')
   need(o?.id===q.maul&&o.present===true&&o.ready===true&&o.visible!==false&&o.parent===g.ownerBag&&
    o.arrangement===-1&&v.index.get(g.ownerBag)?.parent===g.owner&&Number.isSafeInteger(o.life)&&o.life>0&&
    x.indexLife===o.life&&typeof x.life==='string'&&x.life&&x.fresh===true,'life')
   phase='match'
   let control,action
   if(kind==='ok'){
    const e=x.question
    need(x.questionKey===prefix+'4/question'&&x.tuneKey===tune.key&&x.sequence===tune.sequence&&
     x.life===tune.life&&o.life===tune.indexLife&&v.index===tune.index&&x.uniquePending===true&&
     same(x.page,x.questionPage)&&x.pageLife===x.questionLife&&Number.isSafeInteger(x.pageLife)&&x.pageLife>0&&
     e?.kind==='question'&&e.sha===g.sha&&e.generation===g.generation&&e.epoch===q.epoch&&e.actor===g.owner&&
     e.item===q.maul&&e.life===tune.life&&e.correlated===true&&e.pid===a.pid&&a.button==='OK'&&
     e.title===title&&e.prompt===prompt&&e.buttons==='OK_CANCEL'&&e.template==='Script.messageBox'&&
     Number.isSafeInteger(e.at)&&e.at>last,'question')
    control=okOnly(x.page,a.pid,sui)
    action='tuneOK'
   }else{
    const type=kind==='tune'?283:157,m=a.menu,b=x.reply
    need(a.type===type&&a.item===q.maul&&m.id===q.maul&&m.actor===g.owner&&m.epoch===q.epoch&&
     m.fresh===true&&m.visible===true&&m.onlyDirect===true&&m.parent===g.ownerBag&&m.life===x.life&&
     m.examineLife===m.life&&m.examineId===m.id&&m.freshAttributes===true&&b?.type==='menu'&&b.id===m.id&&
     Number.isInteger(m.sequence)&&m.sequence>=0&&m.sequence<=255&&m.sequence===m.replySequence&&
     x.sequence===m.sequence&&b.sequence===m.sequence&&same(b.entries,m.entries)&&
     same(x.snapshotMenu,m)&&x.snapshotKey===prefix+(type===283?'2/issued':'9/locked'),'menu')
    need(radial(b.entries,type)==='enabled'&&radial(b.entries,157)==='enabled'&&
     (type===283||radial(b.entries,283)==='absent'),'availability')
    const row=b.entries.find(z=>z.type===type)
    need(row.parent===0&&(type===283?row.label==='@jedi_spam:tune_crystal'||(row.flags&2)!==0:
     row.label==='@ui_radial:no_trade_removable'),'root')
    control={sequence:m.sequence,life:m.life,type,item:q.maul}
    action=type===283?'tune283':'remove157'
    if(type===283)tune={...control,key,indexLife:o.life,index:v.index,maul:q.maul,windu:q.windu}
   }
   const now=studio.now()
   need(Number.isSafeInteger(now)&&now>=last&&now<g.expiresAt&&(kind!=='ok'||now>=x.question.at)&&
    Number.isSafeInteger(x.until)&&now<x.until,'deadline')
   last=now
   phase='studio-send'
   const original=await studio[action](r,q,control)
   need(original!=null&&original!==false&&!first,'missing-result')
   next=kind==='tune'?'ok':kind==='ok'?'remove':null
   return original
  }catch(e){
   first??={kind,phase,reason:phase==='studio-send'?'delivery-unknown':e instanceof Hold?e.message:'incomplete'}
   throw Error('owner-1199-hold')
  }
 }
 return Object.freeze({selectCurrent:(r,q)=>use('select',r,q),confirmCurrent:(r,q)=>use('confirm',r,q),
  issue:()=>structuredClone(first)})
}
