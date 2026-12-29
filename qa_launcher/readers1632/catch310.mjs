// Read-only. Studio verifies the original owner, source pins, cast and entity lifetimes.
import {isDeepStrictEqual as same} from 'node:util'
const limits={blackfish:1.08,blowfish:.36,bluefish:.72,faa:.72,laa:.98,ray:.85,striped:.95}
const species=Object.keys(limits)
const planets='corellia dantooine dathomir endor lok naboo rori talus tatooine yavin4'.split(' ')
const pos=n=>Number.isSafeInteger(n)&&n>0
const id=v=>typeof v==='string'&&/^[1-9][0-9]{0,18}$/.test(v)&&BigInt(v)<2n**63n
function check(ok,phase){if(!ok)throw Error('310-collection-'+phase)}

// Indices are relative to the second collection field. Use only decoded owner state.
export function slots310(type,planet){
  const t=species.indexOf(type),p=planets.indexOf(planet)
  check(t>=0&&p>=0,'pair')
  const pair=type+'_'+planet
  const slots={fish_record_total:[5337,5368]}
  for(const [j,name] of planets.entries())slots['fish_record_type_'+type+'_'+name]=[5369+10*t+j]
  for(const [i,name] of species.entries())slots['fish_record_planet_'+name+'_'+planet]=[5439+7*p+i]
  slots['bdg_fishing_record_fish_'+pair]=[5176+10*t+p]
  slots.bdg_fishing_record_accumulation_5=[5247]
  slots['bdg_fish_record_type_'+type]=[5785+t]
  slots['bdg_fish_record_planet_'+planet]=[5792+p]
  return slots
}

export function owner310(type,planet,field17){
  const data={}
  for(const [key,bits] of Object.entries(slots310(type,planet))){
    const value=bits.length===2?field17?.getValue?.(...bits):field17?.testBit?.(...bits)
    data[key]=bits.length===1&&typeof value==='boolean'?Number(value):value??null
  }
  return data
}

export function catch310(scope,{verified,retainPrivate}){
  const s=structuredClone(scope),{species:type,planet}=s
  const keys=slots310(type,planet),pair=type+'_'+planet
  check(id(s.actor)&&id(s.fish)&&s.actor!==s.fish&&pos(s.actorLife)&&pos(s.fishLife)&&
    ['attempt','generation','request','connection','cluster','cast'].every(k=>
      typeof s[k]==='string'&&s[k].length>0&&!s[k].includes('\0')),'scope')
  const w=verified()
  check(w?.complete===true&&w.sameLifetime===true&&w.ordinary===true&&w.singleRetrieval===true&&
    w.matchingInputs===true&&same(w.scope,s)&&Array.isArray(w.rows)&&w.rows.length===3,'coverage')
  const [before,caught,after]=w.rows
  let order=0,ms=0
  for(const [i,r] of w.rows.entries()){
    check(r?.kind===['before','catch','after'][i]&&pos(r.order)&&r.order>order&&pos(r.ms)&&r.ms>=ms,'order')
    check(r.actor===s.actor&&r.actorLife===s.actorLife&&r.cast===s.cast,'owner')
    order=r.order;ms=r.ms
  }
  check(same(caught.scope,s)&&caught.direct===true&&caught.retrieved===true&&
        after.fish===s.fish&&after.fishLife===s.fishLife,'delivery')
  if(after.examine!=null)check(after.examine.fish===s.fish&&after.examine.fishLife===s.fishLife&&
      after.examine.fresh===true,'examine-binding')
  const missing=[],differences=[],actual={before:{},after:{}}
  const issues=[]
  function compare(field,value,want){
    if(value!==want)issues.push({field,expected:want,actual:value??null})
    if(value==null)missing.push(field)
    else if(value!==want)differences.push({field,expected:want,actual:value})
  }
  for(const row of [before,after]){
    const prior=row===before, side=row.kind, values=actual[side]
    if(!prior)compare('after.settled',after.settled===true?true:null,true)
    for(const [key,bits] of Object.entries(keys)){
      const v=Object.hasOwn(row.slots??{},key)?row.slots[key]:null
      const valid=Number.isInteger(v)&&v>=0&&v<=(bits.length===2?4294967295:1)
      values[key]=valid?v:null
      const target=key==='fish_record_type_'+pair||key==='fish_record_planet_'+pair||key.startsWith('bdg_')
      compare(side+'.'+key,values[key],bits.length===2?(prior?4:5):Number(!prior||!target))
    }
    for(const [set,n] of [['type',10],['planet',7]]){
      const slots=Object.keys(keys).filter(k=>k.startsWith('fish_record_'+set+'_'))
      const count=slots.every(k=>values[k]!==null)?slots.reduce((v,k)=>v+values[k],0):null
      values[set+'Count']=count
      values[set+'Complete']=count===null?null:count===n
    }
  }
  const stored=caught.stored
  if(stored!=null)check(stored.fish===s.fish&&stored.fishLife===s.fishLife&&
      stored.pair===pair&&stored.planet===planet,'stored-binding')
  const bits=stored?.lengthBits
  const buf=new DataView(new ArrayBuffer(4))
  const length=Number.isInteger(bits)&&bits>=0&&bits<=4294967295?
    (buf.setUint32(0,bits),buf.getFloat32(0)):NaN
  const qualifies=Number.isFinite(length)&&length>0?length>=Math.fround(limits[type]):null
  const eligible=typeof stored?.eligible==='boolean'?stored.eligible:null
  compare('catch.eligible',eligible,true)
  compare('catch.qualifies',qualifies,true)
  const e=after.examine
  const value=k=>typeof e?.[k]==='string'?e[k]:null
  const label=value('length')
  const displayed=label&&/^[0-9]+(?:[.][0-9]+)?m$/.test(label)?Math.fround(Number(label.slice(0,-1))):null
  const genetics=value('length_genetics')
  compare('examine.type',value('type')===null?null:value('type')==='@fish_n:'+pair,true)
  compare('examine.planet',value('planet')===null?null:value('planet')==='@planet_n:'+planet,true)
  compare('examine.length',qualifies===null||label===null?null:displayed===length,true)
  compare('examine.gigantic',genetics!==null?genetics==='Gigantic':e?.geneticsAbsentAnchored===true?false:null,true)
  check(!(genetics!==null&&e?.geneticsAbsentAnchored===true),'contradictory-attribute')
  const invalidStart=differences.some(x=>x.field.startsWith('before.')||x.field.startsWith('catch.'))
  const status=invalidStart?'nonqualifying':missing.length?'incomplete':differences.length?'discrepancy':'matched'
  const first=['before','catch','after','examine'].map(side=>issues.find(i=>i.field.startsWith(side+'.'))).find(Boolean)??null
  const publicRow={status,first,actual,minimumMetres:limits[type],storedMetres:qualifies===null?null:length,
    examinedMetres:Number.isFinite(displayed)?displayed:null,eligible,qualifies,missing,differences}
  check(retainPrivate(structuredClone({scope:s,rows:w.rows,result:publicRow}))===true,'retention')
  return publicRow
}
