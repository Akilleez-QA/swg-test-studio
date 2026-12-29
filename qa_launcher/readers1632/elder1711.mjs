// SWG-888. Private, passive projection from Studio-authenticated observations.
// As in patrol1701, a cut is [header, ...current mobiles]. Only the complete
// bank elder census plus all children of the bound patrol source belong here.
const raw='-888000001'
const profile='spider_nightsister_elder'
const token=v=>typeof v==='string' && /^[\w.-]{1,128}$/.test(v)
const id=v=>typeof v==='string' && /^-?[1-9]\d{0,18}$/.test(v) &&
  BigInt(v)>=-(1n<<63n) && BigInt(v)<(1n<<63n) && v!=='-1'
const xyz=v=>Array.isArray(v)&&v.length===3&&[0,1,2].every(i=>Number.isFinite(v[i]))
const keys=['attempt','build','generation','observer','registrySha256']

export function project888(scope,receipt,authenticate) {
  const snapshots=[], motion=[], issues=[]
  const result={snapshots,motion,issues}
  const note=(phase,field,expected,actual)=>issues.push({phase,field,expected,actual:actual??null})
  let proof
  try {proof=authenticate(receipt)} catch { /* unavailable evidence */ }
  const b=proof?.binding, marker=b?.markers?.[raw]
  if(!keys.every(k=>token(scope?.[k])&&scope[k]===b?.[k]) ||
     !id(scope.observer)|| !/^[a-f0-9]{64}$/.test(scope.registrySha256) ||
     b.scene!=='dathomir'||b.tile!=='dathomir_4_7'||b.effective!==true||
     !id(marker)||!marker.startsWith('-')||marker===raw||marker==='-888000002'||
     marker===scope.observer){
    note('binding','source','authenticated matching effective Dathomir registry and converted patrol parent',marker)
    return result
  }
  result.binding=b
  const cuts=proof.cuts
  if(!Array.isArray(cuts)||cuts.length<3){
    note('series','cuts','initial, movement and re-entry evidence',cuts?.length)
    if(!Array.isArray(cuts))return result
  }
  const seen=new Set()
  let last=-1, prior=null, initialVisit
  for(const [index,rows] of cuts.entries()){
    const [h,...members]=Array.isArray(rows)?rows:[]
    const phase=index===0?'initial':index===cuts.length-1&&h?.phase==='reentry'?'reentry':'movement'
    const snap={phase,header:h??null,members,observed:members.length,count:null,range3D:null}
    snapshots.push(snap)
    const start=issues.length
    function check(field,expected,actual){
      if(actual!==expected)note(index,field,expected,actual)
    }
    for(const k of keys)check(k,scope[k],h?.[k])
    for(const [k,value] of Object.entries({phase,scene:b.scene,tile:b.tile,marker,
      authoritative:true,current:true,complete:true,ordinary:true,combatInitiated:false}))
      check(k,value,h?.[k])
    if(!token(h?.sample)||seen.has(h.sample))note(index,'sample','unique sample',h?.sample)
    seen.add(h?.sample)
    if(!Number.isSafeInteger(h?.ms)||h.ms<=last)note(index,'ms','increasing observation time',h?.ms)
    else last=h.ms
    if(!token(h?.visit))note(index,'visit','observed visit',h?.visit)
    if(index===0)initialVisit=h?.visit
    if(phase==='movement')check('visit',initialVisit,h?.visit)
    if(phase==='reentry'){
      check('leftVisit',initialVisit,h?.leftVisit)
      if(!token(initialVisit)||h?.visit===initialVisit)note(index,'reentry','new visit after observed exit',h?.visit)
      check('ordinaryReentry',true,h?.ordinaryReentry)
    }
    if(issues.length!==start){prior=null;continue}
    check('bank census',1,members.length)
    const identityStart=issues.length
    const ids=new Set()
    for(const m of members){
      if(!id(m?.id)||ids.has(m.id)||m.id===scope.observer||m.id===marker)
        note(index,'mobile','distinct current mobile ID',m?.id)
      ids.add(m?.id)
      check('sample',h.sample,m?.sample)
      check('spawnedBy',marker,m?.spawnedBy)
      check('profile',profile,m?.profile)
    }
    if(issues.length===identityStart)snap.count=ids.size
    if(snap.count!==1){prior=null;continue}
    const m=members[0]
    for(const [k,value] of Object.entries({level:90,difficulty:'ELITE',dead:false,incapacitated:false,
      exterior:true,visible:true,reachable:true,grounded:true,inWater:false,obstructed:false,
      displayedName:'a Spiderclan elder',displayedLevel:90,displayedElite:true}))
      check(k,value,m[k])
    if(!xyz(h.observerXYZ))note(index,'observerXYZ','finite XYZ',h.observerXYZ)
    if(!xyz(m.xyz))note(index,'xyz','finite XYZ',m.xyz)
    if(xyz(h.observerXYZ)&&xyz(m.xyz))snap.range3D=Math.hypot(...m.xyz.map((x,i)=>x-h.observerXYZ[i]))
    if(!token(m.lifetime))note(index,'lifetime','current peer lifetime',m.lifetime)
    if(phase==='reentry')continue
    if(phase==='movement'){
      if(!prior||prior.id!==m.id||prior.lifetime!==m.lifetime||!token(m.lifetime)||
         !xyz(m.xyz)||!xyz(prior.xyz)||prior.visible!==true||m.visible!==true){
        note(index,'motion','same visible mobile lifetime with measured positions',m.lifetime)
      }else{
        motion.push({from:prior.sample,to:m.sample,id:m.id,lifetime:m.lifetime,
          distanceXZ:Math.hypot(m.xyz[0]-prior.xyz[0],m.xyz[2]-prior.xyz[2])})
      }
    }
    prior=m
  }
  if(snapshots.at(-1)?.phase!=='reentry')note('series','reentry','ordinary return observation',null)
  if(!motion.some(x=>x.distanceXZ>0))note('series','movement','visible horizontal displacement',motion.length?0:null)
  return result
}
