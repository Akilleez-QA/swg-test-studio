// One P05-846 icon drag. No input, capture, listener or timer.
// Trust only the host's authenticated, continuous single-gesture observations.
import {isDeepStrictEqual as same} from 'node:util'
const token=x=>typeof x==='string'&&x.trim().length>0
const pin=x=>token(x)&&/^[0-9a-f]{64}$/.test(x)
const id=x=>token(x)&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const seq=x=>Number.isSafeInteger(x)&&x>=0
const rect=r=>Array.isArray(r)&&r.length===4&&[0,1,2,3].every(i=>Number.isFinite(r[i]))&&r[2]>r[0]&&r[3]>r[1]
const hit=([x,y],[l,t,r,b])=>x>=l&&x<r&&y>=t&&y<b
export function cursor1714(record,authenticate){
 const out={issues:[],frames:[],cursor:null,release:null,association:null}
 const stop=Symbol()
 let stage='binding'
 function note(field,expected,actual){out.issues.push({stage,field,expected,actual:actual??null})}
 function need(field,expected,actual){
   if(!same(expected,actual)){note(field,expected,actual);throw stop}
 }
 try{
   const {binding:b,pairs915,icons,frames,send}=structuredClone(authenticate(record))
   for(const k of ['attempt','generation','build','ownerLife','session','window','gesture','inventoryLife'])
     need(k,true,token(b[k]))
   for(const k of ['ordinary','foreground','exclusive','continuous'])need(k,true,b[k])
   need('setup',true,pin(b.setup))
   need('pair',true,b.index===1||b.index===2)
   need('pairs',2,pairs915.length)
   const ids=[b.owner,b.bag]
   for(const [i,p] of pairs915.entries()){
     const [launcher,pack,empty,t]=p
     ids.push(launcher,pack)
     need('empty',true,['zero','absent'].includes(empty))
     need('original pack',true,Array.isArray(t)&&t.length===5&&Number.isSafeInteger(t[0])&&t[0]>0&&
       t[1]===[0,4][i]&&[2,3,4].every(k=>Number.isFinite(t[k]))&&t[2]>=0&&t[3]>=t[2])
   }
   need('unique IDs',true,ids.every(id)&&new Set(ids).size===6)
   const [launcher,pack]=pairs915[b.index-1]
   stage='icons'
   need('four pre-drag icons',4,icons.length)
   const viewers=new Set()
   for(const x of icons){
     need('unique viewer',true,token(x.viewer)&&!viewers.has(x.viewer))
     viewers.add(x.viewer)
     need('identity',true,ids.slice(2).includes(x.id)&&icons.filter(y=>y.id===x.id).length===1&&
       token(x.life)&&x.parent===b.bag&&x.resolved===true&&rect(x.bounds))
   }
   out.selection={launcher,pack,index:b.index}
   let last=-1
   const phases=['press','hover','release']
   for(const [i,name] of phases.entries()){
     stage=name
     const f=frames?.[name]
     need('binding',b,f?.binding)
     out.frames.push(f)
     need('order',true,seq(f.ordinal)&&f.ordinal>last)
     last=f.ordinal
     need('evidence',true,pin(f.evidence))
     need('icon view','icons',f.view)
     need('stable mapping',icons,f.icons)
     for(const k of ['foreground','unobscured','inventoryVisible','current'])need(k,true,f[k])
     const p=f.hotspot
     need('hotspot',true,Array.isArray(p)&&p.length===2&&Number.isFinite(p[0])&&Number.isFinite(p[1]))
     const hits=icons.filter(x=>hit(p,x.bounds))
     need('single hit',1,hits.length)
     const x=hits[0]
     need('viewer object',i===0?pack:launcher,x.id)
     need('viewer',x.viewer,f.viewer)
     need('life',x.life,f.life)
     need('held',i!==2,f.held)
     if(i>0){
       need('source',pack,f.dragged)
       need('source lifetime',icons.find(y=>y.id===pack).life,f.dragLife)
       need('child target',x.viewer,f.context)
       need('target',launcher,f.target)
     }
     if(name==='hover'){
       if(f.hoverUpdated===true&&f.pointerVisible===true&&f.distinguishable===true&&
          ['accepted','rejected'].includes(f.cursor)){
         out.cursor=f.cursor
         if(f.cursor!=='accepted')note('cursor','accepted',f.cursor)
       }else note('cursor','distinct visible cursor after hover update',f.cursor)
     }
     if(name==='release'){
       need('event','DragEnd',f.event)
       need('release count',1,f.releaseCount)
       out.release=f.ordinal
     }
   }
   stage='send'
   need('scope',b,send?.binding)
   need('complete',true,send.complete)
   need('coverage',true,seq(send.start)&&send.start<=frames.press.ordinal&&seq(send.end)&&send.settled===true)
   need('send issues',[],send.issues)
   need('complete count',1,send?.count)
   need('outbound rows',1,send?.sends?.length)
   const link={attempt:b.attempt,owner:b.owner,gesture:b.gesture,session:b.session,
     build:b.build,generation:b.generation,index:b.index,launcher,pack,releaseOrdinal:last}
   for(const [k,v] of Object.entries(link))need(k,v,send.join?.[k])
   const row=send.sends[0]
   for(const k of ['launcher','pack','reliable','transport','sendOrdinal','outboundOrdinal'])
     need(k,send.join[k],row[k])
   need('send ordinal',true,seq(row.sendOrdinal)&&row.sendOrdinal>last)
   need('logical ordinal',true,seq(row.outboundOrdinal))
   need('reliable',true,row.reliable)
   need('through settlement',true,row.sendOrdinal<send.end)
   need('outbound projection',[{source:'logical-outbound',name:'LoadGroundMissileLauncher',
     reliable:true,ids:[launcher,pack],release:last,ordinal:row.sendOrdinal,outboundOrdinal:row.outboundOrdinal}],send.rows)
   out.association={...send.join,cursor:out.cursor}
 }catch(e){
   if(e!==stop)note('provider','authenticated complete record',null)
 }
 return out
}
