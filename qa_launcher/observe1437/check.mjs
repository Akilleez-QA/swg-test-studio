import assert from 'node:assert/strict'
import {ordinary} from './ordinary.mjs'
function opcode(name){
 let crc=-1
 for(const byte of Buffer.from(name,'ascii')){
   crc^=byte<<24
   for(let i=0;i<8;i++)crc=(crc<<1)^(crc<0?0x04c11db7:0)
 }
 return ~crc>>>0
}
function command(actor,n,name,params,target){
 const b=Buffer.alloc(46+params.length*2)
 b.writeUInt16LE(5)
 b.writeUInt32LE(opcode('ObjControllerMessage'),2)
 b.writeUInt32LE(0x23,6)
 b.writeUInt32LE(278,10)
 b.writeBigInt64LE(BigInt(actor),14)
 b.writeUInt32LE(n,26)
 b.writeUInt32LE(opcode(name.toLowerCase()),30)
 b.writeBigInt64LE(BigInt(target),34)
 b.writeUInt32LE(params.length,42)
 b.write(params,46,'utf16le')
 return b
}
function init(fish=true){
 const g={actor:'10',fresh:true,ordinary:true,request:'a'.repeat(64),...(fish?
   {recipe:'fishing617',tester:'W7',scene:'corellia'}:{recipe:'beast718',tester:'W8',scene:'tatooine'})}
 const p=fish?{position:[-5434,22,-2632.25],yaw:0,pole:'11',bait:'12',count:3}:['10','11','12','13','14']
 const s={actor:'10',scene:g.scene,stationary:true,alive:true,ready:true,exterior:true,combat:false,page:null,
   ...(fish?{right:'11',poleParent:'10',onlyChild:'12',baitParent:'11',synthetic:true,fishingPole:true,
    count:3,swimming:false,idleFishing:true,position:p.position,yaw:0,firstCast:true}:
    {right:'14',left:null,weaponParent:'10',certifiedPistol:true,device:'11',called:'12',target:'13',
     visible:true,attackable:true,isPlayer:false,inRange:true,rangedShot:true})}
 const calls=[]
 const peer={current:()=>true,observe:()=>s,command,opcode,send:make=>{calls.push(make(7));return 7},
    spend:()=>true,choose:(page,row)=>{calls.push(row);return true},select:m=>{calls.push(m.marker);return true}}
 const bound={subject:'10',cast:'1',sha:g.request,pole:'11',bait:'12'}
 return {s,calls,peer,bound,...ordinary(g,p,peer)}
}
const page=(id,status)=>({id,type:'Script.listBox',title:'@fishing:sui_title',current:true,
 rows:['tug_up','tug_right','tug_left','small_reel','stop'].map(k=>'@fishing:fa_'+k),
 prompt:'STATUS      : '+status+'\nBAIT STATUS : Good\nLINE RANGE  : 2.50 \nFISH DENSITY: *\nVEGETATION  : *\nNEXT ACTION : None\n'})
for(const fish of [true,false]){
 const a=init(fish)
 a.start()
 assert.deepEqual(a.calls,[command('10',0x40000007,fish?'fish':'rangedShot',fish?'':'c',fish?0:'13')])
 assert.throws(a.start)
 for(const change of [{actor:'11'},{stationary:false},{combat:true},{page:{}},fish?{count:2}:{isPlayer:true}]){
   const b=init(fish)
   Object.assign(b.s,change)
   assert.throws(b.start)
   assert.equal(b.calls.length,0)
 }
 const drift=init(fish)
 drift.peer.spend=()=>{drift.s.actor='15';return true}
 assert.throws(drift.start)
 assert.equal(drift.calls.length,0)
}
const a=init()
a.start()
for(const [i,status] of ['Nibble...','Nibble...','BITE!','Line Snagged?','CAUGHT SOMETHING!'].entries()){
 a.s.page=page(i+1,status)
 a.next(a.bound)
}
a.s.page=null
a.s.marker='18'
a.s.retrieve={marker:'18',owner:'10',type:'SERVER_MENU1',label:'@fishing:bobber_menu_retrieve_fish',current:true,enabled:true}
assert.equal(a.next(a.bound),'await-delivery')
assert.deepEqual(a.calls.slice(1),[0,1,3,'18'])
assert.throws(()=>a.next(a.bound))
for(const bad of [{title:'other'},{rows:[]},{prompt:''},{current:false}]){
 const b=init()
 b.start()
 b.s.page={...page(1,'BITE!'),...bad}
 assert.throws(()=>b.next(b.bound))
 assert.equal(b.calls.length,1)
}
console.log('Synthetic ordinary commands, prompts and retrieval passed')
