// Private projection over W11 send1714 and the single terminal A915 receipt.
import {isDeepStrictEqual as same} from 'node:util'
const seq=x=>Number.isSafeInteger(x)&&x>=0
const tuple=t=>Array.isArray(t)&&t.length===5&&Number.isSafeInteger(t[0])&&t[0]>0&&
  Number.isSafeInteger(t[1])&&[2,3,4].every(i=>Number.isFinite(t[i]))&&t[2]>=0&&t[3]>=t[2]
export function settle1714(record,authenticate){
 const out={issues:[],matched:null,send:null,receipt:null,source:null}
 const check=(field,expected,actual)=>{
   if(!same(expected,actual))out.issues.push({field,expected,actual:actual??null})
 }
 let r
 try{r=authenticate(record)}catch{}
 const {binding:s,pairs915,arm_sha,send,terminal:t}=r??{}
 out.send=structuredClone(send??null)
 out.receipt=structuredClone(t??null)
 if(!s||!send?.join||send.count!==1||send.issues?.length!==0||!same(send.binding,s)||send.complete!==true||send.settled!==true||![1,2].includes(s.index)||pairs915?.length!==2){
   check('send','authenticated one-send join',null);return out
 }
 const j=send.join,i=s.index-1,a=pairs915[i],b=pairs915[1-i]
 out.source=structuredClone(pairs915)
 for(const k of ['attempt','build','generation','owner','session','gesture','index'])check(k,s[k],j[k])
 check('launcher',a[0],j.launcher);check('pack',a[1],j.pack)
 check('order',true,seq(j.releaseOrdinal)&&seq(j.sendOrdinal)&&j.sendOrdinal>j.releaseOrdinal&&seq(j.outboundOrdinal))
 check('link',j,t?.join)
 check('arm',true,typeof arm_sha==='string'&&/^[a-f0-9]{64}$/.test(arm_sha)&&arm_sha===t?.result?.arm_sha)
 check('coverage',true,t?.complete===true&&t?.current===true)
 if(out.issues.length)return out
 const q=t.result
 check('chosen',i+1,q.chosen)
 check('status','settled',q.status)
 check('reason',null,q.reason)
 check('rows',2,q.rows?.length)
 const x=q.rows?.[i],y=q.rows?.[1-i]
 check('selected callbacks',[1,1,1],x?.seen)
 check('other callbacks',[0,0,0],y?.seen)
 check('destroyed and absent',true,x?.absent)
 check('other launcher',b[2],q.otherEmpty)
 check('other pack',b[3],q.otherPack)
 for(const [n,p] of pairs915.entries()){
   check('pack '+n,true,tuple(p[3])&&p[3][1]===[0,4][n])
   check('empty '+n,true,['absent','zero'].includes(p[2]))
 }
 for(const k of ['copy','settled']){
   check(k+' tuple',true,tuple(x?.[k]))
   for(const [n,f] of ['count','type','damageMin','damageMax','refire'].entries())
     check(k+'.'+f,a[3][n],x?.[k]?.[n])
 }
 if(!out.issues.length)out.matched=true
 else if(q.status==='settled'&&out.issues.every(e=>e.actual!=null))out.matched=false
 return out
}
