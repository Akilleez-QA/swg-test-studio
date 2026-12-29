// Dormant mapping for fresh_create's five-field, single-actor starter.
// skill_template.tab:3 names the template and first skill. The separate
// human male outfit is the ordinary combat_marksman preset (A767).
// This mapping neither creates a character nor demonstrates a learned skill.
const starter = Object.freeze([
  'smuggler_1a', 'combat_marksman', 'class_smuggler_phase1_novice'
])
const fields = ['id','recipe','tester','profession','expires']

export function starter1041(ticket) {
  const fail = () => {throw Error('Invalid SWG-687 starter')}
  if (!ticket || Object.getPrototypeOf(ticket)!==Object.prototype ||
      Reflect.ownKeys(ticket).length!==fields.length ||
      !fields.every(k=>Object.hasOwn(ticket,k) &&
        Object.hasOwn(Object.getOwnPropertyDescriptor(ticket,k),'value'))) fail()
  if (ticket.id!=='Controller-P05-687' || ticket.tester!=='W3' ||
      ticket.recipe!=='smuggler687' || ticket.profession!==starter[0] ||
      !Number.isSafeInteger(ticket.expires) || ticket.expires<=Math.floor(Date.now()/1000)) fail()
  return starter
}
