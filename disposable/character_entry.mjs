// The trusted host supplies a mode-specific reservation and current callback.
// Preserve callback identity for takeEnrollment and never retry another mode.
import {createHash} from 'node:crypto'
import {createOrdinary, loginRegistered, takeEnrollment} from './fresh_create.mjs'

export async function beginCharacter(mode, request, client, authorization) {
  if (!request || mode !== authorization?.mode || typeof authorization?.current !== 'function')
    throw new Error('Missing matching character authorization')
  const fields = mode === 'create' ? ['username','name','settings','role','expires','roster']
    : mode === 'modify' ? ['profile','role','expires','previous','transition'] : []
  if (!fields.length || Object.keys(request).some(k => !fields.includes(k)))
    throw new Error('Invalid character choice')
  if (mode === 'modify' && authorization.useNewbieTutorial !== undefined)
    throw new Error('Tutorial selection requires Create')
  if (mode === 'create' && request.roster !== authorization.roster)
    throw new Error('Roster scope mismatch')
  if (mode === 'create') return createOrdinary(request, client, authorization)
  return loginRegistered(request, client, authorization)
}

// The authenticated host commits claim before spawning the single consumer.
// Keep the handoff in the private host channel. Never serialize it as a report.

function fingerprint(value) {
  const encoded=JSON.stringify(value,(_,v)=>v && typeof v==='object' && !Array.isArray(v)
    ? Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])) : v)
  return createHash('sha256').update(encoded.replace(/[^ -~]/g,c=>
    '\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'))).digest('hex')
}

const spent=new Set()
export async function createReserved(request,client,authorization,reservation) {
  const {attempt,role,expires,account,status}=reservation
  const {current}=authorization
  if(status!=='consumed'||!/^[0-9a-f]{32}$/.test(attempt)||spent.has(attempt)||
     request.roster!==undefined||authorization.roster!==undefined||authorization.mode!=='create'||
     role!==request.role||expires!==request.expires||typeof current!=='function'||
     !/^qa[0-9a-z]{13}$/.test(request.username)||account!=='account_'+fingerprint(['user',request.username]))
    throw new Error('Invalid empty account selection')
  const digest=fingerprint(reservation)
  const check=grant=>digest===fingerprint(reservation)&&current(grant,reservation)===true
  spent.add(attempt)
  const receipt=await beginCharacter('create',request,client,{...authorization,current:check})
  if(receipt.status!=='created')return receipt
  const binding=takeEnrollment(receipt,check)
  return Object.freeze({status:'created',binding:Object.freeze({...binding,attempt,reservation:digest})})
}
