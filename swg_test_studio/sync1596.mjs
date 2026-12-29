// Classify only decoded controller messages from the current ordinary World.
// PlayerCreatureController::resyncMovementUpdates skips the internal -1 lock.
// Never insert the default transform into a movement, arrival or evidence stream.
export function classify1596(packet,event,actor,phase) {
  if(event?.type!=='transform')return 'ordinary'
  const n=event.sequence
  if(!Number.isInteger(n)||n < -2147483648||n > 2147483647)return 'hold'
  if(n>=0)return 'ordinary'
  if(n===-1||!['loading','ready'].includes(phase)||typeof actor!=='string'||
     !/^[1-9][0-9]{0,18}$/.test(actor)||event.id!==actor||event.parent!=='0'||
     !Buffer.isBuffer(packet)||packet.length!==71||packet.readUInt16LE()!==5||packet.readUInt32LE(6)!==11||
     packet.readFloatLE(22)!==0||packet.readFloatLE(62)!==0||packet.readFloatLE(66)!==0||packet[70]!==0||packet.readUInt32LE(2)!==2161008198||
     packet.readUInt32LE(10)!==113||String(packet.readBigInt64LE(14))!==actor||
     packet.readUInt32LE(26)!==0||packet.readInt32LE(30)!==n)return 'hold'
  const vector=[0,0,0,1,0,0,0]
  if(!Array.isArray(event.rotation)||event.rotation.length!==4||
     !Array.isArray(event.position)||event.position.length!==3)return 'hold'
  const values=[...event.rotation,...event.position]
  return vector.every((v,i)=>values[i]===v&&packet.readFloatLE(34+i*4)===v)?'sync':'hold'
}

// Called only after the existing pinned-source check, before observer hooks.
// Normal packets continue to the unmodified parser and its single stock ACK.
export function install1596(source){
  const point='const event = wire.parseWorld(packet, this.#actor);'
  const ack='this.#peer.send(wire.teleportAck(this.#actor.id, event.sequence));'
  if(source.includes('const sync1596')||source.split(point).length!==2||
     source.split(ack).length!==2)throw Error('unsupported-world-receiver')
  const prelude=`if(packet.length>=34 && packet.readUInt32LE(2)===2161008198 &&
      [113,241].includes(packet.readUInt32LE(10)) && packet.readInt32LE(30)<0){
      const frame1596=wire.parseWorld(packet,this.#actor);
      const sync1596=(${classify1596.toString()})(packet,frame1596,this.#actor.id,this.#phase);
      if(sync1596!=='sync')throw new LoginError('gameProtocol');
      this.#peer.send(wire.teleportAck(this.#actor.id,frame1596.sequence));
      return;
    }\n    `
  return source.replace(point,()=>prelude+point)
}
