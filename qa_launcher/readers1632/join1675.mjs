// One authenticated original award, custody, server callback and recipient window.
// No wire decoding or inventory projection here. Keep all partial observations.
import {isDeepStrictEqual as same} from 'node:util'
export function join1675(record,{authenticate,opening1665,chest1665,opcode}){
  const out={issue:null,award:null,server:null,custody:null,receipt:null,attribution:null}
  let stage='authentication'
  function check(field,expected,actual){
    if(!same(expected,actual)){
      out.issue={stage,field,expected,actual:actual??null}
      throw Error('hold')
    }
  }
  try{
    const {custody,window,server}=authenticate(record)
    out.award=custody?.award??null
    out.server=server??null
    stage='receipt'
    const cut=()=>out.custody??=chest1665(custody,x=>x)
    out.receipt=opening1665({custody,window},{authenticate:x=>x,opcode,chest1665:cut})
    cut()
    const {job,opening,award}=custody
    const a=award.row,s=server?.data
    stage='award'
    check('bound award',a,out.custody.award)
    check('tracked',job.corpse,a.tracked)
    check('active',1,a.active)
    check('number',true,Number.isSafeInteger(a.number)&&a.number>0)
    check('matched',true,a.matched)
    check('script',true,a.gcw===true||(a.gcw===false&&a.generic===true))
    check('attacker','@faction/faction_names:imperial',a.attacker)
    check('lastPresent',true,a.lastPresent)
    check('last',job.chest,a.last)
    check('marker',true,a.marker)
    stage='binding'
    check('job',job,server?.job)
    check('openSequence',opening.sequence,server.openSequence)
    check('chestLife',opening.life,server.chestLife)
    check('chest',job.chest,s?.chest)
    check('actor',job.recipient.actor,s.actor)
    check('rarityIndex',job.quality-1,s.rarityIndex)
    check('origin',a.marker,s.marker)
    check('capture',null,s.issue??null)
    stage='opening'
    check('count',true,[1,2].includes(s.count))
    check('attempts',true,Array.isArray(s.attempts)&&s.attempts.length<=16)
    const slots=[]
    for(const t of s.attempts){
      check('slot',slots.length,t.slot)
      check('pending slot',true,t.slot<s.count)
      if(t.returned===null)continue
      check('normal result',true,typeof t.returned==='string'&&!!t.choice)
      slots.push({kind:'normal',id:t.returned,attempt:t})
    }
    check('normal count',s.count,slots.length)
    check('savedPresent',true,typeof s.savedPresent==='boolean')
    check('saved field',s.savedPresent,Object.hasOwn(s,'saved'))
    if(s.count===1){
      check('bonusCalled',true,s.bonusCalled)
      check('bonus result recorded',true,Object.hasOwn(s,'bonusReturned')&&s.bonusReturned!==undefined)
      if(s.savedPresent){
        check('saved recorded',true,Object.hasOwn(s,'saved')&&Object.hasOwn(s,'consumedKey'))
        check('key read',s.saved,s.consumedKey)
      }else{
        check('unsaved',false,['saved','consumedKey','duplicate','bonusCreate','firstStatic'].some(k=>Object.hasOwn(s,k)))
      }
      if(typeof s.bonusReturned==='string'&&/^[1-9]\d*$/.test(s.bonusReturned)&&BigInt(s.bonusReturned)>1n)
        check('positive bonus return',s.bonusReturned,s.bonusAdded)
      if(Object.hasOwn(s,'bonusAdded')){
        check('saved',true,s.savedPresent&&typeof s.saved==='string'&&s.saved.length>0)
        check('duplicate',false,s.duplicate)
        check('comparison recorded',true,Object.hasOwn(s,'firstStatic')&&s.firstStatic!==s.saved)
        check('creation',true,s.bonusCreate)
        check('added',s.bonusReturned,s.bonusAdded)
        slots.push({kind:'bonus',id:s.bonusAdded,key:s.consumedKey})
      }
    }else{
      check('unexpected bonus evidence',false,['bonusCalled','bonusReturned','bonusAdded','bonusCreate',
        'consumedKey','firstStatic','duplicate'].some(k=>Object.hasOwn(s,k)))
    }
    const ids=slots.map(x=>x.id)
    check('openingItems',ids,s.openingItems)
    check('showReturned',true,s.showReturned)
    stage='receipt'
    check('exclusive vector',null,out.receipt.issue)
    check('ordered box',ids,out.receipt.boxes[0].ids)
    check('delivered',ids,out.receipt.delivery.map(x=>x.id))
    out.attribution=slots.map((x,i)=>({...x,delivery:out.receipt.delivery[i]}))
  }catch{
    out.issue??={stage,field:'input',expected:'complete authenticated '+stage,actual:null}
  }
  return out
}
