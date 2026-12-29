// One E1028 pre-STAP stand. The host checks ordinary mode, the same live
// peer and W4's signed world/cell/clearance receipt before begin('court',xyz).
// No send path. References: P14/audit tatooine_1_5 rows 5–6, 48–49,
// 154–162, 195–196 and tatooine_2_5 rows 22, 31, 80–82; creatures.tab
// 2437–46, 2473, 5215, 5301, 6243–45 and the corresponding shared TPFs.
const mobile='object/mobile/',tents='object/static/structure/tatooine/jawa/'
const stall='object/tangible/furniture/tatooine/',parts='object/static/structure/general/'
const pins=[
  ['jawa',mobile+'shared_jawa_male.iff'],
  ['greeter',mobile+'shared_jawa_m_greeter.iff'],
  ['avatar',mobile+'ep3/shared_ep3_avatar_jawa.iff'],
  ['droid_awnings',mobile+'shared_3po_protocol_droid_silver.iff',[[-6158,1836]]],
  ['droid_awnings',tents+'shared_tent_jawa_01_large.iff',[[-6156.72,1841.69],[-6147.33,1875.96]]],
  ['droid_awnings',tents+'shared_tent_jawa_01_med.iff',[[-6158.53,1874.95],[-6146.48,1849.55]]],
  ['droid_awnings',tents+'shared_tent_jawa_01_small.iff',[[-6146.46,1840.4],[-6156.38,1851.14]]],
  ['produce_stalls',stall+'shared_frn_tato_fruit_stand_large_style_01.iff',
    [[-6177.10,1840.29],[-6177.56,1852.16],[-6185.53,1843.78]]],
  ['produce_stalls',stall+'shared_frn_tato_fruit_stand_small_style_01.iff',
    [[-6177.46,1846.1],[-6184.93,1837.71],[-6185.57,1851.7]]],
  ['east','object/tangible/quest/shared_jawa_droid_r4_powerdown.iff',[[-6142.55713,1887.87]]],
  ['east',stall+'shared_frn_tato_meat_rack.iff',[[-6143.57,1887.28]]],
  ['east',parts+'shared_droid_r3_powerdown.iff',[[-6143.847168,1878.74]]],
  ['east',parts+'shared_droid_probedroid_powerdown.iff',[[-6143.709473,1874.23]]],
]
const generic=new Set(['jawa','jawa_avenger','jawa_engineer','jawa_healer','jawa_henchman',
  'jawa_leader','jawa_protector','jawa_smuggler','jawa_thief','jawa_warlord'])
const quests=new Set(['tatooine_icon_jawa','tatooine_watto_jawa','legacy_jawa_grunt',
  'legacy_jawa_leader','mtp_hideout_quest_smuggler'])
const fixed=[[-6144.20,1872.19],[-6205.45,1845.75],[-6204.75,1847.03],[-6152.01,1812.08]]
const stap=[[-6163.81,1829.93],[-6161.84,1827.90],[-6159.10,1827.56],[-6156.18,1828.24],[-6153.86,1829.93]]
const vector=v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)
const near=([x,,z],points)=>points.some(([a,b])=>Math.hypot(x-a,z-b)<=0.4) // exterior quarter-metre encoding
const side=([x])=>x < -6144?'west':x > -6144?'east':'seam'
const live=o=>o?.present===true&&o.ready===true&&o.visible!==false&&o.parent==='0'&&vector(o.position)
const types=new Set(['object','details','baselines','parent','motion','transform'])
const sites=['droid_awnings','produce_stalls','east']
const buckets=['west','seam','east','droid_awnings','produce_stalls','all']
const labels=()=>Object.fromEntries(buckets.map(k=>[k,new Set()]))
const key=o=>o?.nameRef?.table==='mob/creature_names'?o.nameRef.key:null
function identity(o){
  const k=key(o),kind=o.template?.[0]
  if(o.customName==='Nolar Fe`li (a Jawa Trader)')return 'nolar'
  if(k==='lifeday_jawa'&&kind==='avatar')return 'temporary'
  if(kind==='avatar'&&near(o.position,stap))return 'possible_temporary'
  if(k==='junk_jawa'&&kind==='jawa')return 'trader'
  if(quests.has(k)&&kind==='jawa')return 'quest'
  if(o.customName?.trim())return 'named'
  if(kind!=='jawa'||o.customName!==''||!generic.has(k)||near(o.position,fixed))return 'unknown'
  return 'candidate'
}
function area([x,,z]){
  // Descriptive subregions only. Exact XYZ is retained at every sample.
  if(x>=-6186&&x<=-6177&&z>=1837&&z<=1854)return 'produce_stalls'
  if(x>=-6159&&x< -6144&&z>=1836&&z<=1880)return 'droid_awnings'
  return 'other'
}
const within=([x,,z])=>x>=-6206&&x<=-6097&&z>=1810&&z<=1889
// One deployment-pinned X/Z, never supplied by the caller. Before the
// interval the host also checks Y against the rechecked court_xyz receipt.
import {readFileSync} from 'node:fs'
const point=Object.freeze(JSON.parse(readFileSync(new URL('./court1028.json',import.meta.url),'utf8')))
export const court946=p=>vector(p)&&Array.isArray(point)&&point.length===2&&point.every(Number.isFinite)&&
  Math.hypot(p[0]-point[0],p[2]-point[1])<=.25?point:undefined
const validId=id=>typeof id==='string'&&/^-?[1-9][0-9]{0,18}$/.test(id)&&
  BigInt(id)>=-(2n**63n)&&BigInt(id)<2n**63n

// Only consecutive accepted motion packets in this visible span establish
// displacement. A creation, correction or visibility edge never joins a walk.
function walking(points){
  let prev,origin,run=0,walking=false,crossed=false
  for(const p of points){
    if(p.source!=='motion'||p.seed||!Number.isInteger(p.sequence)||p.sequence<0||p.sequence>0xffffffff){prev=origin=undefined;run=0;continue}
    if(prev&&p.at_ms>prev.at_ms&&(p.xyz[0]!==prev.xyz[0]||p.xyz[2]!==prev.xyz[2])){
      run++
      if(run>=2){
        walking=true
        if(origin&&p.side!=='seam'&&p.side!==origin)crossed=true
      }
    }else{run=0;origin=undefined}
    if(!origin&&p.side!=='seam')origin=p.side
    prev=p
  }
  return {walking_observed:walking,crossing_observed:crossed}
}

export function market769({actor,reader,EntityIndex,now=()=>Math.floor(performance.now())}){
  if(!validId(actor)||actor.startsWith('-'))throw Error('market-binding')
  const pinsByKey=new Map()
  for(const pin of pins)for(const k of [pin[1],reader.opcode(pin[1])]){
    if(pinsByKey.has(k))throw Error('template-collision')
    pinsByKey.set(k,pin)
  }
  const index=new EntityIndex(v=>pinsByKey.get(v)),samples=new WeakMap()
  const relevant=new Set(),waiting=new Set(),aliases=new Map(),active=new Map(),tracks=[]
  const seen=labels(),peaks=Object.fromEntries(buckets.map(k=>[k,{at_ms:null,aliases:[]}]))
  const witnesses=[],coverage=Object.fromEntries(sites.map(k=>[k,false]))
  let scene,owner,stand,wirePose,start,ended=false,issue=null,ms=0,overlap=null,pointCount=0
  let together=0,open=0,unresolved=false
  function elapsed(){
    const t=now()-start
    if(!Number.isSafeInteger(t)||t<ms){issue??='market-clock';return ms}
    return ms=t
  }
  function stationary(){
    const me=index.get(actor)
    return live(me)&&me.life===owner&&me.posture===0&&vector(wirePose)&&
      me.position.every((v,i)=>v===wirePose[i])
  }
  function stop(code){
    issue??=code
    if(overlap!==null)together+=ms-overlap
    overlap=null
    for(const t of active.values())t.until_ms=ms
    active.clear();ended=true
  }
  function classify(o){
    const k=key(o),known=o.template
    return known||generic.has(k)||quests.has(k)||k==='lifeday_jawa'||k==='junk_jawa'
  }
  function update(changed){
    const present=labels(),sitesNow=new Set(),visible=new Set(),pending=new Set()
    open=0
    for(const id of relevant){
      const o=index.get(id)
      if(!o?.present)continue
      if(o.visible===false||o.parent!=='0'){waiting.delete(o.life);continue}
      const [region,,anchors]=o.template??[]
      if(anchors){
        if(!live(o)||!samples.has(o)||!near(o.position,anchors)||region==='east'&&side(o.position)!=='east')continue
        sitesNow.add(region)
        if(!coverage[region])witnesses.push({region,at_ms:ms,xyz:[...o.position]})
        coverage[region]=true
        continue
      }
      if(vector(o.position)&&!within(o.position)){waiting.delete(o.life);continue}
      if(!live(o)||!samples.has(o)){open++;pending.add(o.life);continue}
      if(!o.template){unresolved=true;continue}
      waiting.delete(o.life)
      let item=aliases.get(id)
      if(!item){
        if(aliases.size>=64)return stop('market-capacity')
        item={name:'j'+(aliases.size+1),lives:0};aliases.set(id,item)
      }
      const role=identity(o)
      if(item.life!==o.life){item.life=o.life;item.lives++;item.role=role}
      else if(item.role!==role)unresolved=true
      let track=active.get(id)
      const seed=!track||track.life!==item.lives||role!==track.role
      if(seed){
        if(track)track.until_ms=ms
        if(tracks.length>=96)return stop('market-capacity')
        track={alias:item.name,life:item.lives,role,parent:'0',from_ms:ms,until_ms:ms,points:[]}
        active.set(id,track);tracks.push(track)
      }
      visible.add(id)
      const at=side(o.position),where=area(o.position)
      if(seed||changed===id){
        const meta=samples.get(o)
        if(!meta)return stop('market-sample')
        if(++pointCount>300)return stop('market-capacity')
        track.points.push({...meta,at_ms:ms,sample_ms:o.sampleAt-start,xyz:[...o.position],
          side:at,area:where,seed})
      }
      if(at==='east'&&role==='candidate'){
        sitesNow.add('east')
        if(!coverage.east)witnesses.push({region:'east',at_ms:ms,xyz:[...o.position]})
        coverage.east=true
      }
      if(role==='candidate')for(const k of ['all',at,where])if(present[k]){
        present[k].add(item.name);seen[k].add(item.name)
      }
    }
    for(const life of waiting)if(!pending.has(life))unresolved=true
    waiting.clear();for(const life of pending)waiting.add(life)
    for(const [id,t] of active)if(!visible.has(id)){t.until_ms=ms;active.delete(id)}
    for(const k of buckets)if(present[k].size>peaks[k].aliases.length)
      peaks[k]={at_ms:ms,aliases:[...present[k]]}
    if(sitesNow.size===sites.length)overlap??=ms
    else if(overlap!==null){together+=ms-overlap;overlap=null}
  }
  function receive(_packet,e){
    if(ended||!e)return
    if(start!==undefined)elapsed()
    if(issue)return stop(issue)
    if(e.type==='logout')return stop('market-exit')
    if(e.type==='scene'){
      if(start!==undefined)return stop('market-scene')
      scene=e.scene;index.clear();relevant.clear();return
    }
    if(scene!=='terrain/tatooine.trn'||!types.has(e.type)||!validId(e.id))return
    const id=e.id,was=relevant.has(id)
    if(!index.apply(e,start===undefined?now():start+ms)){
      // The native index also rejects a new ID at its capacity. Sequence
      // rejection on an existing ID is normal and contributes no point.
      if(e.type!=='transform'&&!index.get(id))stop('market-capacity')
      return
    }
    const o=index.get(id)
    if(o&&e.type==='parent'&&o.parent!=='0')samples.delete(o)
    if(o&&e.position){
      if(o.parent!=='0'||!vector(e.position))samples.delete(o)
      else samples.set(o,{source:e.type,sequence:Number.isInteger(e.sequence)?e.sequence:null,
        speed:Number.isInteger(e.speed)?e.speed:null})
    }
    if(id!==actor&&o&&classify(o))relevant.add(id)
    else relevant.delete(id)
    if(start===undefined)return
    if(!stationary())return stop('market-observer')
    if(was||relevant.has(id))update(e.position?id:null)
  }
  function begin(view,xyz,landing){
    if(ended||start!==undefined)return false
    start=now()
    if(view!=='court'||!court946(xyz)||scene!=='terrain/tatooine.trn'){
      stop('market-stand');return false
    }
    // The server measured the stop. The client may retain its last uncorrected
    // self transform. Keep that actual value separate, and require it to stay fixed.
    const pose=index.get(actor)?.position
    const matches=q=>vector(q)&&vector(pose)&&Math.hypot(...pose.map((v,i)=>v-q[i]))<=.12
    if(!matches(xyz)&&!(vector(landing)&&Math.hypot(landing[0]+6131,landing[2]-1860)<=.12&&matches(landing))){
      stop('market-observer');return false
    }
    wirePose=[...pose]
    stand=[...xyz];owner=index.get(actor)?.life
    if(!stationary()){stop('market-observer');return false}
    update(null);return !ended
  }
  function report(){
    const current=new Set(active.values())
    const unknown=unresolved||tracks.some(t=>['unknown','possible_temporary'].includes(t.role))
    const temporary=tracks.some(t=>t.role==='temporary')
    const missing=sites.find(k=>!coverage[k])
    const reason=issue??(!ended?'market-open':ms<=0?'market-interval':temporary?'market-temporary':
      missing?'market-missing-'+missing:!together?'market-overlap':open?'market-loading':
      unknown?'market-identity':null)
    const out={measured:!reason,issue:reason,interval_ms:start===undefined?null:ms,stand:stand??null,
      coverage:{...coverage,west:coverage.droid_awnings||coverage.produce_stalls,
        simultaneous_ms:together+(overlap===null?0:ms-overlap),witnesses},pending:open,
      seen:Object.fromEntries(buckets.map(k=>[k,[...seen[k]]])),peaks,
      counts:Object.fromEntries(buckets.map(k=>[k,{distinct:seen[k].size,simultaneous:peaks[k].aliases.length}])),
      tracks:tracks.map(t=>({...t,until_ms:current.has(t)?ms:t.until_ms,
        ...walking(t.points)})),
      ambient_groups_observed:!reason&&!seen.all.size?0:null,spawn_membership_known:false}
    while(JSON.stringify(out).length>=65000){
      out.tracks.pop()
      out.issue='market-capacity';out.measured=false;out.ambient_groups_observed=null
    }
    return structuredClone(out)
  }
  function end(){
    if(!ended){
      if(start===undefined)stop('market-no-stand')
      else{elapsed();stop(null)}
    }
    return report()
  }
  return Object.freeze({receive,begin,end,report})
}
