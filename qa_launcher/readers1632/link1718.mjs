// Offline join only. Authentication supplies one bounded original observation,
// including its independent cross-stream association. Never manufacture a link.
import {createHash} from 'node:crypto'
import {isDeepStrictEqual as same} from 'node:util'
import {send1714} from './send1714.mjs'
import {settle1714} from './settle1714.mjs'
const digest=s=>createHash('sha256').update(s,'utf8').digest('hex')
export function link1718(record,authenticate){
 const out={issue:null,send:null,result:null,settlement:null}
 let field='authentication'
 const require=(k,v)=>{field=k;if(!v)throw Error(k)}
 try{
   const {original,setupText,opened,terminal,association}=authenticate(record)
   const send=out.send=send1714(original,x=>x)
   out.result=terminal?.observer??null
   require('send',send.complete===true&&send.count===1&&send.join)
   const b=send.binding
   require('setup',typeof setupText==='string'&&digest(setupText)===b.setup)
   const setup=JSON.parse(setupText)
   require('selection',setup.chosen1718===b.index&&same(setup.pairs915,original.pairs915))
   require('request',/^[0-9a-f]{64}$/.test(setup.request_sha)&&typeof setup.nonce==='string'&&setup.nonce.length>0)
   for(const x of [setup,opened,terminal]){
     require('receipt',x?.status==='ready'&&x.recipe==='launcher846'&&x.actor===b.owner&&
       x.attempt===b.attempt&&x.generation===b.generation&&x.request_sha===setup.request_sha&&
       x.nonce===setup.nonce&&Number.isSafeInteger(x.observed_ms)&&x.observed_ms>0)
   }
   require('time',setup.observed_ms<=opened.observed_ms&&opened.observed_ms<=terminal.observed_ms)
   const arm_sha=opened.arm_sha
   require('arm',typeof arm_sha==='string'&&/^[0-9a-f]{64}$/.test(arm_sha)&&terminal.arm_sha===arm_sha)
   require('association',association?.complete===true&&association.current===true&&
      same(association.binding,b)&&same(association.join,send.join)&&association.arm_sha===arm_sha)
   const slice={binding:b,pairs915:setup.pairs915,arm_sha,send,
     terminal:{join:association.join,current:association.current,complete:association.complete,result:out.result}}
   out.settlement=settle1714(slice,x=>x)
   if(out.settlement.matched!==true)out.issue=out.settlement.issues[0]?.field??'settlement'
 }catch{out.issue=field}
 return out
}
