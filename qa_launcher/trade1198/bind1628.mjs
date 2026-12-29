import {install1627} from './host1627.mjs'
import {combatEvent} from './swg_test_studio/combat_event.mjs'
// The supervisor alone supplies the authenticated immutable creation projection,
// current owner handles and measured client inputs. No raw request entry.
import {resolver1627} from './resolver1627.mjs'
import {lifetime1622} from './lifetime1622.mjs'
import {container1619} from './container1619.mjs'
export function bind1628(snapshot,port,wire,hosts,inputs) {
  const bound=structuredClone(snapshot)
  const resolver=resolver1627(inputs)
  if(!hosts.actor||!hosts.partner||hosts.actor===hosts.partner)throw Error('gift-host-binding')
  for(const owner of [hosts.actor,hosts.partner]){
    if('resolve' in owner)throw Error('gift-resolver-already-bound')
    Object.defineProperty(owner,'resolve',{value:value=>resolver.resolve(value)})
  }
  const lifetime=lifetime1622(bound,hosts,port)
  const trusted=Object.create(null)
  for(const k of ['current','now','verifyReceipt','originals','reserve','commit','arm','retire','inspectPair','retainExit']){
    if(typeof port[k]!=='function')throw Error('gift-port-'+k)
    trusted[k]=port[k].bind(port)
  }
  const evidence=install1627(bound.grant,hosts,{combatEvent,tradeEvent:wire.tradeEvent},lifetime)
  trusted.boundPair=evidence.boundPair
  trusted.verifyFreshPair=lifetime.verifyFreshPair
  return container1619(bound.grant,Object.freeze(trusted),wire,hosts,evidence)
}
