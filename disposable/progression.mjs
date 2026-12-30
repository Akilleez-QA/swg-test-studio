// Local owner integration for a trusted in-process StudioProgression result.
// Settings cannot select a character. No login, transport or gameplay commands.
const need=(ok,why)=>{if(!ok)throw Error(why)}
const id=value=>typeof value==='string'&&/^[1-9][0-9]{0,18}$/.test(value)&&
  BigInt(value)>1n&&BigInt(value)<2n**63n
function sameNames(a,b){
  return Array.isArray(a)&&Array.isArray(b)&&a.length===b.length&&
    new Set(a).size===a.length&&new Set(b).size===b.length&&a.every(v=>typeof v==='string'&&b.includes(v))
}

export function target(settings,binding,catalog){
  need(id(binding.characterId)&&Object.keys(settings).every(k=>
    ['species','sex','profession','level','expertise'].includes(k)),'Invalid selection')
  const {level,expertise='preserve'}=settings
  need(Number.isInteger(level)&&catalog.levels.includes(level)&&
    (expertise==='preserve'||expertise==='root-only'&&level>9),'Invalid baseline')
  const body=binding.body
  const matches=Object.entries(catalog.species).flatMap(([species,sexes])=>sexes.map(sex=>({species,sex})))
    .filter(v=>body==='object/creature/player/'+v.species+'_'+v.sex+'.iff')
  need(matches.length===1&&['species','sex'].every(k=>settings[k]===undefined||
    settings[k]===matches[0][k]),'Existing body differs from selection')
  const profession=settings.profession==='jedi'?'force_sensitive':settings.profession
  need(typeof profession==='string'&&Object.hasOwn(catalog.professions,profession),'Select a primary profession or Trader specialty')
  return Object.freeze({body,roadmap:catalog.professions[profession].roadmap,level,expertise})
}

export function readPrepared({mode,binding,createdId,login,target,result,observation,actions,catalog,current}){
  const actor=binding.characterId
  need(id(actor)&&current(binding)===true&&Number.isSafeInteger(login)&&login>0&&
    ((mode==='modify'&&createdId==='0')||(mode==='create'&&createdId===actor&&binding.roadmap===target.roadmap)),
    'Inactive or mismatched selection')
  need(result?.characterId===actor&&result.login===login&&result.body===binding.body&&
    target.body===binding.body&&result.level===target.level&&result.roadmap===target.roadmap&&
    Object.hasOwn(catalog.professions,result.profession)&&catalog.professions[result.profession].roadmap===target.roadmap&&
    result.root===(target.level>9)&&Number.isInteger(result.points)&&result.points>=0&&
    Array.isArray(result.ranks)&&(target.expertise==='preserve'||
      target.expertise==='root-only'&&result.root&&result.ranks.length===0),'Incompatible game result')
  const observed=actions.readCharacter(observation,catalog)
  need(observed.characterId===actor&&current(binding)===true,'Owner changed')
  // An older login baseline can arrive before the game finishes provisioning.
  if(observed.level!==result.level||observed.roadmap!==result.roadmap||
     observed.profession!==result.profession||!sameNames(observed.skills,result.skills)||
     !sameNames(observed.ranks,result.ranks)||observed.skills.includes('expertise')!==result.root||
     !observed.skills.includes(catalog.professions[result.profession].skill)||
     !Number.isInteger(observed.revision)||!Number.isInteger(observed.modifierRevision)||
     !observed.modifiers||(result.root?observed.points!==result.points||
       !observed.learned||!sameNames(Object.keys(observed.learned),result.ranks):
       result.ranks.length!==0||result.points!==0))return null
  return Object.freeze({characterId:actor,mode,body:result.body,observed})
}
