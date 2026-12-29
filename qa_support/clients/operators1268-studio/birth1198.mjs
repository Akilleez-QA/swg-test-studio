// P13 starter and normal roster checks for the C766 host. No login, network,
// name query, slot selection or launch path. The host owns one signed attempt.
import release,{allowed1198} from './release1198.mjs'
const plans = new Map([
  ['Controller-P13-367', Object.freeze({tester:release.entertainer, recipe:'entertainer367',
    profession:'entertainer_1a', skill:'class_entertainer_phase1_novice', species:'Human',
    file:'human_male.iff'})],
  ['Controller-P13-219', Object.freeze({tester:'W8', recipe:'chronicles219',
    profession:null, skill:'class_commando_phase1_novice', species:'Sullustan',
    file:'sullustan_male.iff'})],
])
const need = ok => { if(!ok) throw new Error('invalid P13 starter') }
const base = 'object/creature/player/'
function le(n,size=4) {
  const b=Buffer.alloc(size)
  b.writeUIntLE(n,0,size)
  return b
}
const text=s=>Buffer.concat([le(s.length,2),Buffer.from(s,'ascii')])
const wide=s=>Buffer.concat([le(s.length),Buffer.from(s,'utf16le')])
export function starter1198(ticket) {
  const plan = plans.get(ticket?.id)
  need(plan && allowed1198(ticket.id,ticket.tester,ticket.recipe) && Object.getPrototypeOf(ticket)===Object.prototype &&
    Reflect.ownKeys(ticket).sort().join(',')==='expires,id,profession,recipe,tester' &&
    Object.keys(ticket).every(k=>Object.hasOwn(Object.getOwnPropertyDescriptor(ticket,k),'value')) &&
    ['tester','recipe','profession'].every(k=>ticket[k]===plan[k]) &&
    Number.isSafeInteger(ticket.expires) && Number.isSafeInteger(ticket.expires*1000) && ticket.expires*1000>Date.now())
  return plan
}
function packet(plan,name,opcode) {
  const scale = Buffer.alloc(4)
  scale.writeFloatLE(1)
  return Buffer.concat([le(14,2),le(opcode('ClientCreateCharacter')),text(''),wide(name),
    text(base+plan.file),text('mos_eisley'),text(''),text(''),text('combat_marksman'),
    Buffer.of(0),scale,wide(''),Buffer.of(0),text(plan.profession??'commando_1a'),text(plan.skill)])
}
const validId = id => typeof id==='string' && /^[1-9][0-9]{0,18}$/.test(id) &&
                       BigInt(id)>1n && BigInt(id)<(1n<<63n)

// This object is created once by the exclusive, admitted supervisor. A failed
// handoff or unknown response leaves the operation spent. No species fallback.
export function birth1198(ticket,name,opcode) {
  const plan=starter1198(ticket), until=ticket.expires
  need(typeof name==='string' && /^[A-Z][a-z]{9}$/.test(name))
  let phase='initial', station, galaxy, accepted, created_ms
  function take(expected) {
    const was=phase
    phase='spent'
    need(was===expected && starter1198(ticket)===plan && ticket.expires===until)
  }
  return Object.freeze({
    request(empty,permissions) {
      take('initial')
      need(empty.characters?.length===0 && Number.isInteger(empty.station) && empty.station>0 &&
        empty.station<0xffffffff && Number.isInteger(empty.galaxy) && empty.galaxy>0 &&
        Buffer.isBuffer(permissions) && permissions.length===11 && permissions.readUInt16LE()===6 &&
        permissions.readUInt32LE(2)===opcode('ClientPermissionsMessage') && permissions[6]===1 &&
        permissions[7]===1 && permissions[8]<=1 && permissions[9]===1 && permissions[10]===0)
      station=empty.station
      galaxy=empty.galaxy
      const request=packet(plan,name,opcode)
      phase='awaiting-reply'
      return request
    },
    response(frame) {
      take('awaiting-reply')
      need(Buffer.isBuffer(frame) && frame.length>=6)
      if(frame.readUInt16LE(0)===2 && frame.readUInt32LE(2)===opcode('ClientCreateCharacterSuccess')) {
        need(frame.length===14)
        accepted=frame.readBigInt64LE(6).toString()
        need(validId(accepted))
        created_ms=Date.now()
        phase='awaiting-roster'
        return {status:'awaiting-roster'}
      }
      const refusal=Buffer.concat([le(3,2),le(opcode('ClientCreateCharacterFailed')),wide(name)])
      need(frame.subarray(0,refusal.length).equals(refusal))
      const value=frame.subarray(refusal.length)
      const species=Buffer.concat([text('ui'),le(0),text('name_declined_not_authorized_for_species')])
      // Reject incomplete/ambiguous StringIds. Never expose arbitrary text.
      need(value.length>=8)
      const index=2+value.readUInt16LE(0)
      need(index+6<=value.length && index+6+value.readUInt16LE(index+4)===value.length)
      return {status:'rejected',reason:'creation-refused',refusal:
        value.equals(species)?'species-permission':'creation-refused-other'}
    },
    confirm(roster) {
      take('awaiting-roster')
      const row=roster?.characters?.[0]
      need(roster?.station===station && roster.galaxy===galaxy && roster.characters.length===1 &&
        row?.id===accepted && row.galaxyId===galaxy && row.name===name && row.type==='Normal' &&
        row.species===plan.species && Number.isInteger(row.template) && [opcode(base+plan.file),opcode(base+'shared_'+plan.file)].includes(row.template))
      return {status:'created',verified:true,characterId:accepted,created_ms}
    }
  })
}
