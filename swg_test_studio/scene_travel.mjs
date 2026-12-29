// Install on the pinned ordinary World source before import. Keep the stock
// receiver, scene reset, baseline processing, clientReady and acknowledgements.
export function installSceneTravel(source) {
  function insert(marker, replacement) {
    if(source.split(marker).length !== 2) throw Error('Incompatible World')
    source = source.replace(marker, () => replacement)
  }
  if(source.includes('#travel')) throw Error('Already installed')
  insert('export class World {', `export class World {
  #travel;
  bindSceneTravel(options) {
    if(this.#travel || this.#phase || this.#closed) throw new LoginError('gameProtocol');
    this.#travel = (${controller.toString()})(this,this.#actor.id,options);
    return this.#travel.api;
  }`)
  insert('receive: packet => this.#receive(packet),', `receive: packet => {
        try { this.#receive(packet); }
        catch(error) { this.#travel?.stop(); throw error; }
      },`)
  insert('if (!event) return;', `if (!event) return;
    this.#travel?.receive(this.#peer,this.#actor.id,this.#phase,event);`)
  insert("this.#phaseChange('ready', this.#scene);", `this.#phaseChange('ready', this.#scene);
      this.#travel?.ready(this.#peer,this.#actor.id,this.#scene.scene);`)
  insert('if (now >= this.#deadline)', "if (!(this.#travel?.loading() && this.#phase === 'loading') && now >= this.#deadline)")
  insert('this.#closed = true;', 'this.#closed = true; this.#travel?.stop();')
  insert("this.#phaseChange('leaving');", "this.#travel?.stop(); this.#phaseChange('leaving');")
  return source
}

function controller(world,actor,{session,galaxy,initial,signal,current,authorize,verified}) {
  const scene = name => typeof name==='string' && /^terrain\/[a-z][a-z0-9_]{0,63}\.trn$/.test(name)
  const error = () => Error('Invalid or interrupted scene transition')
  if(!scene(initial)||!session||!galaxy||signal.aborted||!actor) throw error()
  let peer,loaded,pending,loading,stopped=false
  const uses=new Set()
  function stop(){
    stopped=true
    signal.removeEventListener('abort',stop)
    const saved=pending
    pending=loading=null
    saved?.reject?.(error())
  }
  signal.addEventListener('abort',stop,{once:true})
  function need(ok){if(!ok){stop();throw error()}}
  function guard(){
    need(!stopped && !signal.aborted)
    let active=false
    try{active=current(world,peer,actor,session,galaxy,pending?.leg)===true}
    finally{need(active && !stopped)}
  }
  function finish(){
    if(!pending?.resolve || !pending?.arrival)return
    guard()
    const saved=pending
    pending=null
    saved.resolve(saved.arrival)
  }
  function receive(connection,id,phase,event){
    if(stopped){if(event.type==='scene')throw error();return}
    if(event.type==='logout'){stop();return}
    if(event.type==='scene'){
      need(connection && id===actor && !loading && (!peer||peer===connection))
      peer=connection
      guard()
      need(loaded ? phase==='ready' && pending && !pending.arrival &&
                    pending.leg.from===loaded && pending.leg.to===event.scene :
                    phase==='selecting' && event.scene===initial)
      need(Array.isArray(event.position)&&event.position.length===3&&
           event.position.every(Number.isFinite)&&Number.isFinite(event.yaw))
      loading={scene:event.scene,position:Object.freeze([...event.position]),yaw:event.yaw,
               baselines:false,serverReady:false}
    }else if(loading && phase==='loading'){
      need(connection===peer && id===actor)
      if(event.type==='baselines'&&event.id===actor)loading.baselines=true
      if(event.type==='serverReady')loading.serverReady=true
    }
  }
  function ready(connection,id,name){
    guard()
    need(peer===connection && id===actor && loading?.scene===name &&
         loading.baselines && loading.serverReady)
    loaded=name
    if(pending) pending.arrival=Object.freeze({...loading,actor,session,galaxy,leg:pending.leg,clientReady:true})
    loading=null
    finish()
  }
  function expect({from,to,purpose,use}){
    guard()
    need(peer && !pending&&!loading&&loaded===from&&scene(to)&&from!==to&&
         (purpose==='return' ? to===initial : from===initial)&&
         ['outbound','return'].includes(purpose)&&typeof use==='string'&&
         /^[0-9a-f]{64}$/.test(use)&&!uses.has(use))
    const leg=Object.freeze({from,to,purpose,use,actor,session,galaxy})
    need(authorize(leg)===true)
    uses.add(use)
    const slot=pending={leg}
    // Call only with the independently verified operator receipt. The wire
    // contains no request ID. The host holds the exclusive handoff window.
    return function after(receipt){
      guard()
      need(pending===slot && !slot.resolve)
      let valid=false
      try{valid=verified(leg,receipt)===true}finally{need(valid && !stopped)}
      return new Promise((resolve,reject)=>{
        slot.resolve=resolve
        slot.reject=reject
        finish()
      })
    }
  }
  return {api:Object.freeze({expect,stop}),receive,ready,stop,loading:()=>!!loading&&!stopped}
}
