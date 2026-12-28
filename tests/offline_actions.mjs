// Inert until installed into the synthetic World by test_actions.py.
// A temporary local ledger connects two fake peers. No sockets or game library.
import { appendFileSync, existsSync, readFileSync } from 'node:fs'

const wire = {parseWorld: packet => packet.decoded}
const hex = s => Buffer.from(s,'hex')
const bouquet = 'object/tangible/holiday/love_day/rewards_11/shared_love_day_prop_2011_flowers.iff'
const entity = event => Object.assign(Buffer.alloc(6),{decoded:event})

class Scenario {
  constructor(me, receive) {
    this.me = me
    this.other = String((Number(me)-1 ^ 1)+1)
    this.receive = receive
    this.file = '../../' + process.cwd().split('/').at(-2).split('-')[0] + '.jsonl'
    this.seen = this.accepts = this.verifies = 0
    this.items = {}
    const object = (id,template,parent='0',arrangement=-1) => receive(entity({type:'object',present:true,
      id,template,parent,arrangement,position:[1,2,3]}))
    for (const player of [this.me,this.other]) object(player, 'object/creature/player/shared_human_male.iff')
    object('1'+me, 'object/tangible/inventory/shared_character_inventory.iff', me, 0)
    object('2'+me, bouquet, '1'+me)
    if (this.file.includes('occupied')) object('23',bouquet,me,4)
    // Nearby static tangible buildout IDs are signed, unlike player IDs.
    this.receive(hex('040026c1a1080400000000000000a0ffffffffffffff'))
    if (this.file.includes('badsubject')) this.receive(hex('040026c1a1081000000000000000a0ffffffffffffff'))
    this.pvp(false)
    this.timer = setInterval(()=>this.drain(),5)
  }

  pvp(active) {
    const p = hex('040026c1a10810000000000000000000000000000000')
    if (active) p[6] = 19
    p.writeBigInt64LE(BigInt(this.other),14)
    this.receive(p)
  }

  send(p) {
    appendFileSync(this.file,JSON.stringify([this.me,p.toString('hex')])+'\n')
  }

  drain() {
    if (!this.notify && this.file.includes('nearby') && existsSync('../../witness')) {
      this.notify = true
      const parent = this.file.includes('interference') ? this.me : this.other
      this.receive(entity({type:'object', id:'888',present:true,template:bouquet,parent,arrangement:4}))
      appendFileSync('../../witness_seen',this.me)
    }
    if (!this.injected && this.me === '1' && existsSync('../../money')) {
      this.injected = true
      this.receive(hex('0200e87e52d100000000'))
    }
    if (!existsSync(this.file)) return
    const rows = readFileSync(this.file,'utf8').split('\n').slice(0,-1)
    for (const row of rows.slice(this.seen)) {
      const [sender,text] = JSON.parse(row)
      this.seen++
      this.handle(sender,hex(text))
    }
  }

  handle(sender,p) {
    const local = sender === this.me
    const send = this.receive
    const code = p.subarray(2,6).toString('hex')
    if (code === '465ece80' && p.readUInt32LE(10) === 278) {
      if (local) {
        const ack = Buffer.alloc(42)
        p.copy(ack,0,0,30)
        ack[6] = 11
        ack[10] = 23
        send(ack)
      }
      const cmd = p.readUInt32LE(30)
      if (cmd === 0x468b3802 && Number(sender)%2 === 0) {
        this.pvp(true)
        if (this.file.includes('flicker')) { this.pvp(false); this.pvp(true) }
      }
      if (cmd === 0x34c0add2) this.pvp(false)
      if (cmd === 0xcb8b47ef) {
        const hit = Buffer.alloc(70)
        p.copy(hit,0,0,22)
        hit[6] = 27
        hit.writeUInt32LE(204,10)
        hit.writeBigInt64LE(BigInt(sender),30)
        hit.writeBigInt64LE(33n,38)
        hit.writeUInt32LE(cmd,49)
        hit[54] = 1
        hit.writeBigInt64LE(p.readBigInt64LE(34),56)
        hit[65] = 1
        hit[68] = 7
        send(hit)
        if (this.file.includes('repeat')) send(hit)
      }
      if (local && [0x335676c7,0x82f75977].includes(cmd)) {
        const [parent,n] = p.subarray(46).toString('utf16le').trim().split(' ')
        send(entity({type:'parent',id:String(p.readBigInt64LE(34)),parent,arrangement:Number(n)}))
      }
      return
    }
    if (code === '465ece80') {
      if (p[26] === 0 && !local) {
        p[6] = 11
        p[26] = 1
        p.writeBigInt64LE(BigInt(this.me),14)
        p.writeBigInt64LE(BigInt(sender),30)
        send(p)
      } else if (p[26] === 2) {
        const begin = hex('0200d83259320000000000000000')
        begin.writeBigInt64LE(BigInt(this.other),6)
        send(begin)
      }
    } else if (code === '980fa89c') send(p)
    else {
      if (code === '56138d1e' && this.file.includes('duplicate') && sender === '2') {
        if (local) {
          p.writeBigInt64LE(21n,6)
          send(p)
        }
        return
      }
      if (!local) send(p)
      if (code === '56138d1e') this.items[sender] = String(p.readBigInt64LE(6))
      if (code === '17ca31b1' && ++this.accepts % 2 === 0) send(hex('0100f51d49e7'))
      if (code === 'ee47e29a' && ++this.verifies % 2 === 0) {
        if (this.items[this.me]) send(entity({type:'object',id:this.items[this.me],present:false}))
        if (this.items[this.other]) send(entity({type:'object',id:this.items[this.other],
          present:true,template:bouquet,parent:'1'+this.me,arrangement:-1}))
        this.items = {}
        send(hex('01008b0342c5'))
      }
    }
  }
}
