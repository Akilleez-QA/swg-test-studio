import test from 'node:test'
import assert from 'node:assert/strict'
import {profileArguments} from '../swg_test_studio/character_builder.mjs'

test('Node forwards each requested fixture field without opening a World client',()=>{
  const config={workspace:'/tmp/workspace',environment:'/tmp/fixture.json'}
  const role='player',settings={level:17,species:'Human',profession:'Secondary',
    base_profession:'medic',gcw_rank:'Officer',items:['object/tangible/kit.iff']}
  assert.deepEqual(profileArguments({role,settings},config),[
    '-m','swg_test_studio','--workspace',config.workspace,'create-characters',
    '--environment',config.environment,'--role',role,'--level','17','--species','human',
    '--profession','secondary','--base-profession','medic','--gcw-rank','officer',
    '--item','object/tangible/kit.iff'])
  for(const bad of [{level:0},{items:['../x']},{role:'a'}])
    assert.throws(()=>profileArguments({role,settings:{...settings,...bad}},config))
})
