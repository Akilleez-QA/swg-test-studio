// C1199 and C1200. Selection comes exclusively from this release, never from task data.
// The signed supervisor also verifies the measured successor and case record.
import {readFileSync} from 'node:fs'
const release=JSON.parse(readFileSync(new URL('./pins1268.json',import.meta.url)))
import {createHash} from 'node:crypto'
const raw=readFileSync(new URL('./qa_launcher/plans.json',import.meta.url))
if(createHash('sha256').update(raw).digest('hex')!=='ac1fe37699b813cc078ac16b296c684f6819e99e9d4bc43d4a1d93f3fa1d1216')throw Error('changed plan registry')
const plans=JSON.parse(raw)
export const planFor=id=>Object.hasOwn(plans,id)?structuredClone(plans[id]):null
const byAdapter=adapter=>Object.keys(plans).find(k=>plans[k].adapter===adapter)
export const ENT=byAdapter('terminal'), SHOP=byAdapter('vendor')
const previous=new Set([
  '79cd45900baee3deb7bf2294cafe5835146239e453e0aa4b3effb10df217f74f',
  'ff138ef21e23048af73f6aa9847595ef623a874bbe05e5515d32e2da2db0167a',
  'd1ffdd869edc3f68a37d00d78164bd2b1ba0ed7f9f513fad05919a3973885008',
  '7d98a02d88ec37c90110aceae5cfe4a11c4658ead333c4e977cc8872dba1235f',
  '955f65483f0112a6c9eb9b951a8df369825e06067beae9de10039df0b327fade',
  '75b7a502f474d70e52e2a09947f2d706489c18d351be7da113c9d0280cf386a7',
  '160e63e76761e891026fdcde52cfb1015cbddc07eb6af1ed62983e5e92808810',
  'daaac4a544427d632cface406dfe0fd641f03214659a99e253a08a0e2ed82dbe'
])
const generations=new Set(['4ff222d1d73e764d12056e0b6fb5462a36fe70e3545760a9267f2d9dd86bce7e',
  'a1edd460621987e02e7ed8d45e225e71732e56ee3f0378f6363fc24a8c14faaf',
  'd48358069e8c2aa5e5621f3f14f017d532a7db6c7ec9af9eeea2cc73e8516365',
  '4c00a0937d1f679938a8ebef1dfbaad4201ea0a8d9ad29dd065b92124157062a',
  'ccdafb274d9998ab0951fb7ad620534654f00fddb9398582cde083f5f1da4289'
])
const pin=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x)&&!/^0+$/.test(x)
const hashes=[release.player_utility,release.auto766,release.manifest,release.bindings]
const sealed=release.player_utility==='deca5b79d055e0ef1212c68b23b3a2afbd35d1d46eeb3301e586551b626ede66'&&release.auto766==='e6e9804ceec451620d6834539878d169950f86ead196c60ceb652506246b60ab'&&release.bindings==='df9f3c6eb33db1f0c907f96e555608a9f4e0efc2fb0551816a879a7240699c33'&&release.manifest==='74d0f57780be1269feb07e0605b59ea909884145920a6b3292dc7f87bc38b097'&&Object.keys(release).sort().join(' ')==='auto766 bindings enabled entertainer maintenance manifest player_utility'&&
  release.maintenance==='Controller-iter28-maintenance'&&hashes.every(x=>pin(x)&&!previous.has(x))&&
  new Set(hashes).size===hashes.length&&Array.isArray(release.enabled)&&
  release.enabled.every(id=>id===ENT||id===SHOP)&&new Set(release.enabled).size===release.enabled.length
Object.freeze(release.enabled)
export default Object.freeze(release)

export function allowed1198(id,tester,mode){
  const plan=planFor(id)
  return sealed&&!!plan&&release.enabled.includes(id)&&plan.tester===tester&&plan.recipe===mode&&
    (id!==ENT||release.entertainer===tester)
}
export function current1198(task){
  return allowed1198(task?.id,task?.tester,task?.mode)&&pin(task.generation)&&
    !generations.has(task.generation)&&task.player_utility===release.player_utility
}
