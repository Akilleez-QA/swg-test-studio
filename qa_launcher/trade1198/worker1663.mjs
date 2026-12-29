// Private in-process worker library. No standalone invocation or command input.
import {createHash} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {registerHooks} from 'node:module'
import {pathToFileURL} from 'node:url'
import {setTimeout as pause} from 'node:timers/promises'
import {world1619} from './container1619.mjs'
import {resolver1627} from './resolver1627.mjs'
import {startup1656} from './startup1656.mjs'
import {link1663} from './link1663.mjs'
import {tradeEvent,tradePacket} from './swg_test_studio/trade_wire.mjs'
import {tradeFlow} from './swg_test_studio/trade_flow.mjs'

export async function edition1663({root,hashes,server,client}){
 const base=pathToFileURL(root+'/'),files=new Map()
 for(const [file,digest] of Object.entries(hashes)){
   const url=new URL(file,base),bytes=readFileSync(url)
   if(createHash('sha256').update(bytes).digest('hex')!==digest)throw Error('gift-library')
   files.set(url.href,file==='lib/world.js'?world1619(bytes.toString()):bytes.toString())
 }
 registerHooks({load(url,context,next){
   if(url.startsWith('node:'))return next(url,context)
   if(!files.has(url))throw Error('gift-module')
   return {format:'module',source:files.get(url),shortCircuit:true}
 }})
 const load=file=>import(new URL('lib/'+file+'.js',base))
 const [{World},{exchange},{EntityIndex},reader,messages]=await Promise.all(
   ['world','exchange','entities','login','world-messages'].map(load))
 const inputs={server:readFileSync(server),client:readFileSync(client),opcode:reader.opcode}
 resolver1627(inputs)
 return {edition:{World,exchange,EntityIndex,reader,messages},inputs}
}

export async function worker1663(source,data,pipe){
 const {edition,inputs}=await edition1663(source)
 const channel=link1663(data,m=>pipe.send(m))
 pipe.listen(m=>channel.receive(m).catch(channel.fail),channel.fail)
 const timeout=setTimeout(channel.fail,Math.max(1,data.identities.actor.expiresAt-Date.now()))
 try{
   const answer=await startup1656(data,edition,channel,inputs,{tradeEvent,tradePacket,tradeFlow})
   if(answer!==null)pipe.send({op:'result',answer})
 }finally{
   clearTimeout(timeout)
   channel.fail()
   // Leave is requested by startup1656. Only real close callbacks are evidence.
   const until=performance.now()+35000
   while(!channel.ended()&&performance.now()<until)await pause(20)
   if(!channel.ended())throw Error('gift-drain')
 }
}
