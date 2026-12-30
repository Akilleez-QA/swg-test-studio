// In-memory option for Studio's verified ordinary World, before other hooks.
// Leave the stock client, readiness sequence and transport timers untouched.
import {createHash} from 'node:crypto'

// Personal ChatSystemMessage with one stock sendSystemMessage(string_id)
// prose package. Never classify displayed text or a participant's strings.
function logoutNotice(packet,Reader,opcode){
  if(packet.length<15||packet.readUInt32LE(2)!==opcode('ChatSystemMessage'))return
  try{
    const r=new Reader(packet)
    if(r.u16()!==4)return
    r.u32()
    if(r.byte()!==0||r.u32()!==0||r.u32()*2!==packet.length-r.pos)return
    const padding=r.u16()
    if(padding>1||r.byte()!==1||r.int()!==-1||r.text()!=='logout')return
    r.u32()
    const key=r.text()
    if(key!=='must_be_sitting'&&key!=='aborted')return
    for(let i=0;i<3;i++){
      r.id();r.text();r.u32();r.text();r.wide()
    }
    r.int();r.float();r.byte();r.take(padding)
    if(r.pos===packet.length)return key
  }catch{ /* Incomplete optional prose gives no evidence. */ }
}

// Called only on manifest-verified sources. Preserve the stock error code.
export function ordinaryTransportSource(path,source){
  const entry=path==='lib/udp.js'?['case OP.terminate:', 'terminate']:
    path==='lib/game-peer.js'?['if (op === OP.unreachable)', 'unreachable']:null
  if(!entry)return source
  const [prefix,reason]=entry
  const from=prefix+" throw new LoginError('closed');"
  if(source.split(from).length!==2)throw Error('Unsupported transport revision')
  return source.replace(from,prefix+" throw Object.assign(new LoginError('closed'),{transportReason:'"+reason+"'});")
}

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
  edit("import { LoginError } from './login.js';",`import { LoginError, Reader, opcode } from './login.js';
${logoutNotice.toString()}
const postures = 'upright crouched prone sneaking blocking climbing flying lyingDown sitting skillAnimating drivingVehicle ridingCreature knockedDown incapacitated dead'.split(' ');
const locomotions = 'standing sneaking walking running kneeling crouchSneaking crouchWalking prone crawling climbingStationary climbing hovering flying lyingDown sitting skillAnimating drivingVehicle ridingCreature knockedDown incapacitated dead blocking'.split(' ');`)
  edit('fail: error => this.close(error.code),',`fail: error => {
        if (!this.#closed && ['terminate','unreachable'].includes(error.transportReason))
          this.#transportReason = error.transportReason;
        this.close(error.code);
      },`)
  edit("      case 'scene':","      case 'scene':\n        this.#posture = null;")
  edit('    if (!event) return;',`    if (event?.type === 'details' && event.id === this.#actor.id &&
        event.fields.posture !== undefined) {
      const code = event.fields.posture;
      this.#posture = Object.freeze({code,name:postures[code] ?? null});
      this.#emit({type:'lifecycle',snapshot:this.lifecycle()});
    }
    if (!event && this.#phase === 'leaving' && this.#logoutSequence !== undefined) {
      const notice = logoutNotice(packet,Reader,opcode);
      if (notice === 'must_be_sitting') this.#mustBeSitting = true;
      if (notice === 'aborted') {
        this.#logoutAborted = true;
        if (this.#logout === 'pending') this.#logout = 'refused';
      }
      if (notice) this.#emit({type:'lifecycle',snapshot:this.lifecycle()});
    }
    if (!event) return;`)
  edit('  #deadline;',`  #reason = null;
  #logout = 'notRequested';
  #sitSequence;
  #logoutSequence;
  #sitResult = null;
  #logoutResult = null;
  #posture = null;
  #transportReason = null;
  #mustBeSitting = false;
  #logoutAborted = false;

  lifecycle() {
    const sit = this.#sitResult;
    const sitRefusal = sit && sit.result !== 0 ? Object.freeze({
      result:sit.result,detail:sit.detail,
      locomotion:sit.result === 1 ? locomotions[sit.detail] ?? null : null
    }) : null;
    return Object.freeze({posture:this.#posture,sitRefusal,transportReason:this.#transportReason,
      mustBeSitting:this.#mustBeSitting,logoutAborted:this.#logoutAborted,phase:this.#phase ?? null, closed:this.#closed,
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
            detail:event.detail ?? (packet.length >= 42 ? packet.readInt32LE(38) : null)});
          if (event.sequence === this.#sitSequence) this.#sitResult ??= reply;
          else {
            this.#logoutResult ??= reply;
            if (this.#logout === 'pending' && this.#logoutResult.result !== 0)
              this.#logout = 'refused';
          }
          this.#emit({type:'lifecycle',snapshot:this.lifecycle()});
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
