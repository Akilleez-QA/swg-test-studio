// Read only. No page selection, reply, state cache, transport or close operation.
import {isDeepStrictEqual as same} from 'node:util'
import {decode292} from '../a1220/guild292.mjs'
const callbacks = new Map([
  ['onMasterGuildWarTableDictionaryResponse','active'],
  ['onInactiveGuildWarTableDictionaryResponse','ended']
])
const pin=(s,n)=>typeof s==='string'&&s.length===n&&/^[a-f0-9]+$/.test(s)&&!/^0+$/.test(s)
const digit=s=>typeof s==='string'&&/^(?:-1|0|[1-9]\d{0,8})$/.test(s)
const keys=['attempt','generation','role','actor','peer','epoch','cursor']
const matches=(a,b)=>keys.every(k=>a?.[k]===b[k])

// One immutable reference to the open, already admitted page. readCurrent()
// must independently return the signed-in client's *current* UI projection
// on every call. Never fill missing live data from the captured create page.
export function currentTable292(binding,frame,readCurrent){
  const b=structuredClone(binding), e=structuredClone(frame?.event)
  if(!pin(b?.attempt,32)||!pin(b.generation,64)||!['actor','partner'].includes(b.role)||
     typeof b.actor!=='string'||!/^\d{1,19}$/.test(b.actor)||BigInt(b.actor)<=1n||BigInt(b.actor)>=2n**63n||
     typeof b.peer!=='string'||!b.peer||!Number.isSafeInteger(b.epoch)||b.epoch<=0||
     !Number.isSafeInteger(b.cursor)||b.cursor<0||!matches(frame,b)||typeof readCurrent!=='function')
    throw Error('unbound-guild-table')
  const kind=callbacks.get(e?.commands?.[0]?.narrow?.[2])
  if(!kind)throw Error('unrelated-table')
  const {page,rows}=decode292(e,kind)
  let invalid=false
  return function read(){
    if(invalid)return undefined
    invalid=true
    const v=readCurrent()
    if(!matches(v,b)||v.page!==page||v.current!==true||!same(v.event,e)||
       typeof v.okEnabled!=='boolean'||typeof v.okVisible!=='boolean')return undefined
    const {LogicalRowIndex,SelectedRow,okEnabled,okVisible}=v
    if(![LogicalRowIndex,SelectedRow].every(s=>digit(s)&&Number(s)<rows.length)||
       (LogicalRowIndex==='-1')!==(SelectedRow==='-1'))return undefined
    invalid=false
    return {page,cursor:b.cursor,current:true,event:structuredClone(e),
      okEnabled,okVisible,LogicalRowIndex,SelectedRow}
  }
}
