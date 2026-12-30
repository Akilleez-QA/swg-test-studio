// The trusted host supplies a mode-specific reservation and current callback.
// Preserve callback identity for takeEnrollment and never retry another mode.
import {createOrdinary, loginRegistered} from './fresh_create.mjs'

export async function beginCharacter(mode, request, client, authorization) {
  if (!request || mode !== authorization?.mode || typeof authorization?.current !== 'function')
    throw new Error('Missing matching character authorization')
  const fields = mode === 'create' ? ['username','name','settings','role','expires','roster']
    : mode === 'modify' ? ['profile','role','expires','previous','transition'] : []
  if (!fields.length || Object.keys(request).some(k => !fields.includes(k)))
    throw new Error('Invalid character choice')
  if (mode === 'create' && request.roster !== authorization.roster)
    throw new Error('Roster scope mismatch')
  if (mode === 'create') return createOrdinary(request, client, authorization)
  return loginRegistered(request, client, authorization)
}
