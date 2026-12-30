// In-memory option for Studio's verified ordinary World, before other hooks.
// Leave the stock client, readiness sequence and transport timers untouched.
import {createHash} from 'node:crypto'

export function ordinaryWorldSource(source){
  if(createHash('sha256').update(source).digest('hex')!==
    '73c602e5938b3f4f311fd884fab82f86235202d5c5dc9298a0d810f0e9f7afbd')
    throw Error('Unsupported ordinary World revision')
  function edit(from,to){
    if(source.split(from).length!==2)throw Error('Unexpected ordinary World source')
    source=source.replace(from,()=>to)
  }
  edit("    this.#deadline = phase === 'ready' ? Infinity : performance.now() + (phase === 'leaving' ? 65000 : 45000);\n",'')
  edit("    if (now >= this.#deadline) return this.close(this.#phase === 'leaving' ? 'logoutTimeout' : 'sceneTimeout');\n",'')
  edit('  #deadline;',`  #reason = null;
  #logout = 'notRequested';
  #sitSequence;
  #logoutSequence;
  #sitResult = null;
  #logoutResult = null;

  lifecycle() {
    return Object.freeze({phase:this.#phase ?? null, closed:this.#closed,
      reason:this.#reason, logout:this.#logout,
      sitResult:this.#sitResult, logoutResult:this.#logoutResult});
  }`)
  edit(`      this.#peer.send(wire.sit(this.#actor.id, ++this.#sequence));
      this.#peer.send(wire.logout(this.#actor.id, ++this.#sequence));`,
    `      try {
        if (this.#closed) return {};
        this.#sitSequence = ++this.#sequence;
        this.#peer.send(wire.sit(this.#actor.id, this.#sitSequence));
        if (this.#closed) return {};
        this.#logoutSequence = ++this.#sequence;
        this.#logout = 'pending';
        this.#peer.send(wire.logout(this.#actor.id, this.#logoutSequence));
      } catch (error) {
        this.close(error?.code || 'clientSendFailed');
        throw error;
      }`)
  // The pinned parser labels controller result 279 as 'say' regardless of
  // the queued command. Only the two actual sequence numbers correlate.
  edit("      case 'result': {",`      case 'result': {
        if (this.#phase === 'leaving' && event.kind === 'say' &&
            (event.sequence === this.#sitSequence || event.sequence === this.#logoutSequence)) {
          const reply = Object.freeze({sequence:event.sequence, result:event.result,
            detail:event.detail ?? null});
          if (event.sequence === this.#sitSequence) this.#sitResult ??= reply;
          else {
            this.#logoutResult ??= reply;
            if (this.#logout === 'pending' && this.#logoutResult.result !== 0)
              this.#logout = 'refused';
          }
          break;
        }`)
  edit("      case 'logout':",`      case 'logout':
        this.#logout = this.#logoutSequence === undefined ? 'unsolicited' : 'confirmed';`)
  edit("this.#phase === 'leaving' ? 'loggedOut' : 'closed'",
       "this.#logout === 'confirmed' ? 'loggedOut' : 'closed'")
  edit('    this.#closed = true;',`    this.#closed = true;
    this.#reason = reason === 'loggedOut' && this.#logout !== 'confirmed' ? 'closed' : reason;`)
  edit('    this.#end(reason);','    this.#end(this.#reason, this.lifecycle());')
  return source
}
