// Synchronous inputs from Studio's private current-handle and authenticated native window read.
// No authorization, inferred response, or selected-row state supplied here.
const disk='object/tangible/loot/npc_loot/shared_datadisk_generic.iff'
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
export function join1676(job,creditedGroup,f,v){
  const a=job?.initiator?.actor,b=job?.bidder?.actor
  if(!f||Object.hasOwn(f,'issue1676'))return {issue:'server-cut'}
  const ids=[a,b,job?.corpse,job?.inventory,creditedGroup,f.pending]
  if(!ids.every(id)||new Set(ids).size!==ids.length||job.scene!=='mustafar'||job.endgame!==true||
     job.eligible!==true||typeof job.lottery!=='string'||!job.lottery.trim()||
     f.group!==creditedGroup||f.corpse!==job.corpse||f.inventory!==job.inventory||
     f.parent!==job.inventory||f.template!==disk)return {issue:'scope'}
  if(f.initiator!==a||f.opposite!==b||
     !((f.initiatorFlag==='imperial'&&f.oppositeFlag==='rebel')||
       (f.initiatorFlag==='rebel'&&f.oppositeFlag==='imperial')))return {issue:'roles'}
  if(v?.kind!=='SwgCuiGroupLootLottery'||v.live!==true||v.closing!==false||v.responded!==false||
     v.parent!==f.corpse||v.container!==f.parent||!Array.isArray(v.rows))return {issue:'window'}
  const rows=v.rows.filter(r=>r?.id===f.pending),r=rows[0]
  if(rows.length!==1||r.parent!==f.parent||r.template!==disk||!Number.isSafeInteger(r.life)||r.life<=0||
     r.visible!==true||r.selectable!==true||r.name!=='Data Disk Fragment')return {issue:'entry'}
  const root={corpse:f.corpse,lottery:job.lottery}
  return {uniquePending:true,party:{...root,complete:true,mode:'lottery',initiator:a,
    members:[{actor:a,faction:f.initiatorFlag},{actor:b,faction:f.oppositeFlag}]},
    entry:{...root,id:r.id,life:r.life,parent:r.parent,template:r.template,pending:true}}
}
