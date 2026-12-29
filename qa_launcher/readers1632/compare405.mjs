// Read only one authenticated Field Survival view. No UI, preview or spend.
import {isDeepStrictEqual as same} from 'node:util'
const frame=x=>typeof x?.frame==='string'&&!!x.frame.trim()
const p='expertise_me_'
const increased=p+'energy_armor_1',enhanced=p+'kinetic_armor_1'
const boxes=['enhance_strength','enhance_agility','enhance_precision','evasion','enhance_block','enhance_dodge']
  .map(s=>p+s+'_1').concat(enhanced)
function expectations(mapping){
  const rows=mapping.identities['405']
  const result=[]
  for(const skill of boxes){
    const row=rows[skill],armor=skill===enhanced
    const parent=armor?p+'energy_armor_4':''
    if(row.NAME!==skill||row.TREE!==16||row.RANK!==1||row.PARENT!==(parent||'expertise')||
      row.SKILLS_REQUIRED!==parent||!Number.isInteger(row.TIER))throw Error('mapping '+skill)
    if(armor)for(let i=1;i<=4;i++){
      for(const base of [enhanced,increased]){
        const r=rows[base.slice(0,-1)+i]
        if(r.NAME!==base.slice(0,-1)+i||r.RANK!==i||r.TREE!==16||
           r.TIER!==rows[base].TIER||r.GRID!==rows[base].GRID)throw Error('rank mapping')
      }
    }
    result.push({skill,tier:row.TIER,tierPoints:(row.TIER-1)*4,
      links:armor?[increased]:[],parents:armor?[parent]:[],span:armor?[1,4]:null})
  }
  return result
}
export function compare405(record,authenticate){
  const out={expected:null,observed:null,comparisons:[],issues:[],effective:null}
  let stage='authentication'
  const issue=(field,expected,actual)=>out.issues.push({stage,field,expected,actual:actual??null})
  try{
    const {mapping,medic,view}=authenticate(record)
    stage='W6'
    out.expected=expectations(mapping)
    out.effective=mapping.effective??null
    stage='W9'
    const f=medic.field405
    if(f.issue!==null){out.issues.push(...f.issues);return out}
    const v=f.inputs.field,j=medic.job
    stage='W7'
    if(!v||!j||typeof view!=='string'||!view||v.view!==view||
       !same(j,v.binding)||v.tree!==16){
      issue('original Field Survival view',view,v?.view);return out
    }
    out.observed=v
    out.issues.push(...v.issues)
    for(const e of out.expected){
      stage=e.skill
      function compare(field,expected,actual){
        const state=actual==null?'unknown':same(expected,actual)?'match':'different'
        out.comparisons.push({skill:e.skill,field,expected,actual:actual??null,state})
        if(state!=='match')issue(field,expected,actual)
      }
      const icons=v.icons.filter(x=>x.skill===e.skill)
      const icon=icons.length===1&&frame(icons[0])?icons[0]:null
      compare('tier',e.tier,icon?.tier)
      if(e.span)compare('displayed ranks',e.span,
        icon?.rankMin!=null&&icon?.rankMax!=null?[icon.rankMin,icon.rankMax]:null)
      const incoming=v.links.filter(x=>x.to===e.skill)
      const links=incoming.map(x=>x.from)
      compare('incoming base links',e.links,icon&&v.linksComplete===true&&incoming.every(frame)?links:null)
      const previews=v.previews.filter(x=>x.skill===e.skill&&x.selected===e.skill&&x.complete===true&&frame(x))
      const consistent=k=>previews.length&&previews.every(x=>same(x[k],previews[0][k]))?previews[0][k]:null
      compare('tier points',e.tierPoints,consistent('tierPoints'))
      compare('parent skills',e.parents,consistent('parents'))
    }
  }catch{issue('input','authenticated original '+stage,null)}
  return out
}
