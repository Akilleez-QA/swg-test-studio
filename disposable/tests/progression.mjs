import test from 'node:test'
import assert from 'node:assert/strict'
import {target,readPrepared} from '../progression.mjs'

test('only the exact selected actor with settled progression can be handed back',()=>{
  const characterId='9007199254740995',body='object/creature/player/human_male.iff'
  const roadmap='trader_0b',profession='trader_structures',skill='class_structures_phase1_novice'
  const binding={characterId,body,roadmap}
  const catalog={levels:[1,2,3,4,5,6,7,8,9,10],species:{human:['male']},professions:{[profession]:{roadmap,skill}}}
  const settings={profession,level:10,expertise:'root-only'}
  const result={characterId,body,roadmap,profession,level:10,root:true,points:5,
    login:123,skills:[skill,'expertise'],ranks:[]}
  const sample={...result,learned:{},modifiers:{},revision:2,modifierRevision:1}
  let now={...sample,level:1}
  const scope={binding,mode:'modify',login:123,createdId:'0',catalog,target:target(settings,binding,catalog),
    result,actions:{readCharacter:()=>now},current:b=>b===binding}
  assert.equal(readPrepared(scope),null)
  now={...sample,skills:[skill]}
  assert.equal(readPrepared(scope),null)
  now={...sample,points:null}
  assert.equal(readPrepared(scope),null)
  now=sample
  assert.equal(readPrepared(scope).observed,now)
  assert.equal(readPrepared({...scope,mode:'create',createdId:characterId}).characterId,characterId)
  for(const change of [{mode:'create'},{createdId:characterId},{login:124},{current:()=>false},
    {result:{...result,characterId:'9007199254740996'}},{result:{...result,ranks:['extra']}}])
    assert.throws(()=>readPrepared({...scope,...change}))
  for(const change of [{species:'other'},{profession:'trader'},{level:0},{expertise:'invalid'}])
    assert.throws(()=>target({...settings,...change},binding,catalog))
})
