// The verified fixture provider creates and saves a character before handoff.
// No World controls, gameplay actions, terminal interactions or retries.
import {execFile} from 'node:child_process'
import {promisify} from 'node:util'
import {fileURLToPath} from 'node:url'
import {isAbsolute} from 'node:path'

const run=promisify(execFile)
const root=fileURLToPath(new URL('../',import.meta.url))
const keys=['level','species','sex','profession','base_profession','skill_tree',
  'through_skill','gcw_rank','faction','items']

export function profileArguments({role,settings},{environment,workspace}){
  if(!isAbsolute(environment)||!isAbsolute(workspace)||typeof role!=='string'||
      !/^[a-z][a-z0-9_]{0,47}$/.test(role)||!settings||
      Object.keys(settings).some(k=>!keys.includes(k))||
      !Number.isSafeInteger(settings.level)||settings.level<1||settings.level>90||
      !settings.profession||!settings.species)throw Error('Invalid character profile')
  const args=['-m','swg_test_studio','--workspace',workspace,'create-characters',
    '--environment',environment,'--role',role,'--level',String(settings.level)]
  for(const key of keys){
    if(key==='level'||key==='items'||!Object.hasOwn(settings,key))continue
    if(typeof settings[key]!=='string'||!/^[a-zA-Z][a-zA-Z0-9_]{0,63}$/.test(settings[key]))
      throw Error('Invalid profile choice')
    args.push('--'+key.replaceAll('_','-'),settings[key].toLowerCase())
  }
  const items=settings.items??[]
  if(!Array.isArray(items)||items.length>32)throw Error('Invalid inventory')
  for(const item of items){
    if(typeof item!=='string'||!/^object\/(tangible|weapon|armor|clothing)\/[a-z0-9_/]+\.iff$/.test(item))
      throw Error('Invalid inventory template')
    args.push('--item',item)
  }
  return args
}

export async function createCharacter(input,fixture){
  const args=profileArguments(input,fixture)
  const role=input.role
  let stdout
  try{
    ;({stdout}=await run('python3',args,{cwd:root,maxBuffer:65536}))
  }catch(error){
    // A failure may follow a persistent write. Never retry an uncertain allocation.
    const line=error.stdout?.trim().split('\n').at(-1)
    let detail
    try{detail=JSON.parse(line)?.error}catch{}
    throw Error(detail||'Provisioning failed. Preserve the fixture registry for inspection.')
  }
  const events=stdout.trim().split('\n').map(line=>JSON.parse(line))
  if(events.length!==3||!['character_create','character_verify','character_saved'].every(
    (name,i)=>events[i].event===name&&events[i].role===role)||!events[2].registry)
    throw Error('No confirmed saved character. Preserve the registry.')
  return events[2]
}
