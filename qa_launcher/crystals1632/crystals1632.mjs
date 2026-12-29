// Offline reducer. Inputs are private, complete, authenticated observations, never instructions to send.
const table='e7a9e2181713ddb6944c879680b7c48e80067685f27ab2933eef0b69baf1b8f5'
const keys={maul:'item_color_crystal_02_12',windu:'item_color_crystal_02_20'}
const stages=['issued','tune','question','ok','tuned','reload1','locked','nonowner','remove','released','reload2','persisted','gift','received']
const id=x=>typeof x==='string'&&/^[1-9][0-9]{0,18}$/.test(x)&&BigInt(x)<1n<<63n
const hex=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x)&&!/^0+$/.test(x)
const failures=new WeakSet()
const need=(v,k)=>{if(!v){const e=Error(k);failures.add(e);throw e}}
export function reduce1469(p,events,{attributes,radial,tradeFlow}) {
  let index=0, peer='unknown', last=-1, epoch, pid
  const done=[]
  try {
    need(p.table===table&&p.master==='ecb2e049d139f19fc3f1ec714c1ab689e1ab885698897ec6b431b29aa2885bce'&&hex(p.sha)&&hex(p.generation)&&p.ordinaryPair===true&&p.ownerApproved===true&&p.peerApproved===true&&Number.isSafeInteger(p.expiresAt)&&p.forceSensitive===true&&
      Number.isInteger(p.level)&&p.level>=20&&p.level<=90&&typeof p.ownerName==='string'&&p.ownerName.trim()&&
      typeof p.untuned==='string'&&p.untuned.startsWith('\\#pcontrast2 ')&&p.untuned!==p.ownerName,'scope')
    const ids=[p.owner,p.peer,p.maul,p.windu,p.ownerBag,p.peerBag]
    need(ids.every(id)&&new Set(ids).size===6&&Array.isArray(events)&&events.length<=stages.length,'identity')
    const epochs=new Set(), lives=new Map()
    function menu(m,actor,item){
      need(m.actor===actor&&m.id===item&&m.epoch===epoch&&m.visible===true&&m.fresh===true&&
        typeof m.life==='string'&&m.life.length&&Number.isInteger(m.sequence)&&m.sequence>=0&&m.sequence<=255&&
        m.replySequence===m.sequence&&radial(m.entries,7)==='enabled','current-view')
      const k=[epoch,actor,item].join('/')
      need(!lives.has(k)||lives.get(k)===m.life,'replaced')
      lives.set(k,m.life)
    }
    function snapshot(e){
      need(e.bothComplete===true&&e.epoch===epoch,'snapshot')
      for(const n of ['maul','windu']){
        const v=e[n], maul=n==='maul', tuned=maul&&index>=4
        const locked=!maul||index<9, removable=maul&&locked, moved=maul&&index===13
        const holder=moved?p.peer:p.owner, bag=moved?p.peerBag:p.ownerBag
        const get=k=>e.server[n+'.'+k]
        need(get('id')===p[n]&&get('key')===keys[n]&&get('holder')===holder&&get('bag')===bag&&
          get('tuned')===String(tuned)&&(tuned?get('tuner')===p.owner&&get('tunerNameMatches')==='true':
          get('tuner')==='absent'&&get('tunerNameMatches')==='false'),'custody-tuner')
        need(get('component')==='true'&&get('noTrade')===String(locked)&&get('nomove')===String(locked)&&
          (locked||index===9?get('removableScript')===String(removable):['true','false'].includes(get('removableScript'))),'flags')
        menu(v,holder,p[n])
        need(v.parent===bag&&v.onlyDirect===true&&v.examineLife===v.life&&v.examineId===v.id&&v.freshAttributes===true,'direct')
        const expected=[{key:'crystal_owner',value:tuned?p.ownerName:p.untuned}]
        for(const [key,on] of [['no_trade',locked],['no_trade_removable',removable],['no_trade_shared',false]])
          expected.push(on?{key,value:''}:{key,absent:true})
        need(attributes(v.rows,expected)==='match','examine')
        need(radial(v.entries,157)===(removable?'enabled':'absent'),'157')
        if(removable)need(v.entries.some(r=>r.type===157&&r.label==='@ui_radial:no_trade_removable'),'label')
        if(maul)need(tuned?radial(v.entries,283)==='absent':radial(v.entries,283)==='enabled'&&v.entries.some(r=>r.type===283&&(r.label==='@jedi_spam:tune_crystal'||(r.flags&2)!==0)),'tune-menu')
      }
    }
    for(const e of events){
      need(e.kind===stages[index]&&e.sha===p.sha&&e.generation===p.generation&&
        Number.isSafeInteger(e.at)&&e.at>last&&e.at>=0&&e.at<p.expiresAt&&e.step===index+1,'order')
      const since=last;last=e.at
      if(index===0||index===5||index===10){
        need(typeof e.epoch==='string'&&e.epoch.length&&!epochs.has(e.epoch)&&
          (index===0||e.prior===epoch&&e.actor===p.owner&&e.logout===true&&e.newBaseline===true),'reload')
        epochs.add(epoch=e.epoch)
      }
      need(e.epoch===epoch,'epoch')
      switch(e.kind){
      case 'reload1':case 'reload2': break
      case 'tune':case 'remove': {
        const m=events[index===1?0:6].maul
        need(e.actor===p.owner&&e.id===p.maul&&e.life===m.life&&e.sequence===m.sequence&&e.current===true&&
          e.type===(index===1?283:157)&&e.sent===true,'selection')
        break
      }
      case 'question':
        need(e.actor===p.owner&&e.item===p.maul&&e.life===events[0].maul.life&&e.correlated===true&&
          e.template==='Script.messageBox'&&e.title==='@jedi_spam:confirm_tune_title'&&
          e.prompt==='@jedi_spam:confirm_tune_prompt'&&e.buttons==='OK_CANCEL'&&
          Number.isSafeInteger(e.pid)&&e.pid>0,'tune-page')
        pid=e.pid;break
      case 'ok':
        need(e.pid===pid&&e.actor===p.owner&&e.current===true&&e.sent===true&&e.button==='OK','tune-ok');break
      case 'nonowner':
        if(e.visible===false){need(!Object.hasOwn(e,'entries')&&e.reason==='not-visible'&&e.actor===p.peer&&e.id===p.maul&&e.requested===false,'peer');break}
        menu(e,p.peer,p.maul)
        need(radial(e.entries,157)==='absent','peer-157')
        peer='absent';break
      case 'gift': {
        const item=p.maul
        const plan={case:'gift',attempt:p.sha,openedAt:since,expiresAt:p.expiresAt,
          a:{actor:p.owner,item,approved:p.ownerApproved},b:{actor:p.peer,item:null,approved:p.peerApproved}}
        const a=e.ledger
        need(Array.isArray(a)&&a.length&&a[0].at>since&&a.at(-1).at<=e.at&&
          a.filter(x=>x.kind==='sent'&&x.action==='offer').length===1&&e.sentItem===item&&
          e.money===false&&e.onlyItem===true,'trade-target')
        const state=tradeFlow(plan,a,e.at).state
        need(state==='complete'&&a.every(x=>x.kind!=='offerFailed'),'trade')
        break
      }
      default:snapshot(e)
      }
      done.push(e.kind);index++
    }
    return {state:index<stages.length?'pending':peer==='unknown'?'partial':'observed',next:stages[index]??null,peer,done}
  }catch(err){return {state:'hold',at:stages[index]??'end',reason:failures.has(err)?err.message:'invalid',peer,done}}
}
