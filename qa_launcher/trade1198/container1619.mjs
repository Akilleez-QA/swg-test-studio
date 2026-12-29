// In-process SWG-1198 ownership only. Never starts a World, requests entry,
// creates a port, allocates another bus or grants authority.
import {adopt1650} from './roots1650.mjs'
import {createHash} from 'node:crypto'
import {install1596} from './sync1596.mjs'
import {world766} from './fresh_input.mjs'
import {install1613} from './worker1613.mjs'
import {ordinary1617} from './ordinary1617.mjs'

const need=(ok,key)=>{if(!ok)throw Error('gift-container-'+key)}
const roles=['actor','partner']
const used=new WeakSet()

// Apply once to the original pinned assetless World in Studio's verified
// module loader. Each instance owns its own callback closure for its lifetime.
export function world1619(source){
  need(createHash('sha256').update(source).digest('hex')===
    '73c602e5938b3f4f311fd884fab82f86235202d5c5dc9298a0d810f0e9f7afbd','world-pin')
  let src=install1613(world766(install1596(source)))
  const once=(a,b)=>{need(src.split(a).length===2,'source');src=src.replace(a,()=>b)}
  need(src.split('globalThis.studioGame').length===4,'worker-version')
  src=src.replaceAll('globalThis.studioGame','this.#lane1619.game')
  once('globalThis.studioInput766?.connect','this.#lane1619.input.connect')
  once('  #actor;',`  #actor;
  #lane1619;
  attach1619(actor, link) {
    if(this.#lane1619 || this.#closed || this.#peer || this.#phase || this.#assets ||
       this.#actor.id !== actor) throw Error('gift-world-identity');
    this.#lane1619 = link;
    return () => !this.#closed && this.#phase === 'ready' && this.#actor.id === actor;
  }`)
  const parse='const event = wire.parseWorld(packet, this.#actor);'
  once(parse,parse+`
    const lane1619=this.#lane1619;
    if(this.#phase!=='leaving'){
    lane1619.game.raw(packet);
    if(event)lane1619.game.receive(event);
    lane1619.observe(Buffer.from(packet),structuredClone(event));}`)
  const ready="this.#phaseChange('ready', this.#scene);"
  once(ready,ready+`
      const owner1619=this.#lane1619;
      owner1619.game.bind({typed:encode=>{
        if(!owner1619.active() || this.#closed || this.#phase!=='ready')throw Error('gift-not-current');
        const seq=++this.#sequence;
        const packet=encode(seq);
        if(!Buffer.isBuffer(packet)||this.#sequence!==seq||!owner1619.active()||
          this.#closed||this.#phase!=='ready')throw Error('gift-uncertain');
        this.#peer.send(packet);
        return seq;
      }});`)
  once("this.#phaseChange('leaving');","this.#lane1619.game.stop(); this.#phaseChange('leaving');")
  once('this.#closed = true;', 'this.#closed = true; this.#lane1619?.game.disconnect();')
  for(const key of ['sit','logout']){
    const call='this.#peer.send(wire.'+key+'(this.#actor.id, ++this.#sequence));'
    once(call,call+' this.#lane1619.trace?.("'+key+'");')
  }
  once("case 'logout':","case 'logout': this.#lane1619.trace?.('reply',this.#phase);")
  need(!src.includes('globalThis.studio'),'global-callback')
  return src
}

export function container1619(grant,port,wire,hosts,evidence){
  const g=structuredClone(grant)
  const owners=roles.map(k=>hosts?.[k])
  need(owners[0]&&owners[1]&&owners[0]!==owners[1]&&owners[0].world!==owners[1].world&&
    owners[0].input!==owners[1].input,'owner-alias')
  for(const [i,h] of owners.entries()){
    const p=i?g.b:g.a
    need(h.actor===p.actor&&h.session===p.session&&h.generation===g.generation&&
      h.attempt===g.attempt&&typeof h.world?.attach1619==='function'&&
      typeof h.observe==='function'&&typeof h.input?.connect==='function'&&
      !used.has(h.world)&&!used.has(h.input)&&!used.has(h),'owner')
  }
  let running=false,spent=false,fault=null,first=null
  // A rejection belongs to the observation layer. Never throw it into the
  // native packet loop, which would close the peer before ordinary leave.
  const current=id=>!fault&&port.current(id)===true
  const joint=ordinary1617(g,Object.defineProperty(Object.create(port),'current',{value:current}),wire,hosts)
  function reject(key,field){
    if(fault)return
    fault=key+'-'+field
    first={name:key,field}
  }
  const active=()=>running&&!fault&&port.current(g.attempt)===true
  const checks=owners.map((h,i)=>{
    const key=roles[i],game=joint.workers[key],world=h.world
    const observe=h.observe.bind(h),connect=h.input.connect.bind(h.input)
    used.add(h);used.add(world);used.add(h.input)
    let connected=false
    const hooks={...game}
    for(const op of ['raw','receive','applied1613','ready1613','bind']){
      hooks[op]=(...args)=>{
        if(fault)return
        try{return game[op](...args)}
        catch{reject(key,game.diagnostic().first?.field??'worker-'+op.toLowerCase())}
      }
    }
    const link=Object.freeze({game:Object.freeze(hooks),active,
      input:Object.freeze({connect(w,...args){
        need(!connected&&world===w&&args[0]==='terrain/tatooine.trn','entry')
        connected=true
        try{return connect(w,...args)}catch(err){fault??=key+'-entry';throw err}
      }}),
      observe(packet,event){
        if(fault)return
        try{if(observe(packet,event)!==true)reject(key,'observer')}
        catch{reject(key,'observer')}
      }})
    const adopted=adopt1650(h,i?g.b:g.a,link)
    if(adopted)connected=true
    const isReady=adopted??world.attach1619(h.actor,link)
    need(typeof isReady==='function','world-hook')
    return ()=>{
      if(!connected||!isReady())return false
      const ok=game.ready(),d=game.diagnostic()
      if(!ok&&(d.first||d.stopped||d.ended||d.requested))reject(key,d.first?.field??'phase')
      return ok
    }
  })
  function ready(){
    if(spent||!current(g.attempt))return false
    const status=checks.map(f=>!fault&&f())
    return !fault&&status.every(Boolean)
  }
  function cause(){
    const issues=roles.map(k=>evidence?.[k]?.issue())
    const issue=first?issues.find(x=>x?.name===first.name):issues.find(Boolean)
    return structuredClone(issue??first)
  }
  const samples=()=>Object.fromEntries(roles.map(k=>[k,evidence?.[k]?.sample()??null]))
  return Object.freeze({ready,cause,samples,diagnostic:()=>({fault,spent,running,
    actor:joint.workers.actor.diagnostic(),partner:joint.workers.partner.diagnostic()}),
    async run(){
      need(ready(),'not-ready')
      spent=true;running=true
      try{return await joint.run()}finally{running=false}
    }})
}
