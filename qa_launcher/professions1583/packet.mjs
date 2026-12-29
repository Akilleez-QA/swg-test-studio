// Input comes from the verified launcher plan. Never accept client overrides.
export function starter1583(entry) {
  if (entry?.creation==='jedi' || !entry?.selectable || !entry.strClassName || !entry.creationKeys?.includes(entry.creation) ||
      entry.skills?.[0]!==entry.firstSkill || ![entry.templateName,entry.creation,entry.firstSkill]
       .every(x=>typeof x==='string'&&/^[a-z][a-z0-9_]+$/.test(x))) throw Error('invalid-profession-start')
  return [entry.templateName,entry.creation,entry.firstSkill]
}
