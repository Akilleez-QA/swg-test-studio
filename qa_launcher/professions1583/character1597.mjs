// Offline or in Studio's signed single-owner request path. Never selects a role.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
export function pinned1607(file,digest){
  const data=readFileSync(new URL(file,import.meta.url))
  need(createHash('sha256').update(data).digest('hex')===digest,'character-source')
  return JSON.parse(data)
}
export function starts1607(){
  return pinned1607('./ordinary1591.json','b6e6e39c8337df93d4b08281cb5059d9adf87e12808a1c636485c119e00446fe')
}
export function players1607(){
  return pinned1607('./characters.json','ad40a77db31f2ccc497a4add89eb5a920f994b0fad36a19e915d7d2b9c24e47e').players
}
const labels={bothan:'Bothan',human:'Human',ithorian:'Ithorian',moncal:'Mon Calamari',
  rodian:'Rodian',sullustan:'Sullustan',trandoshan:'Trandoshan',twilek:"Twi'lek",wookiee:'Wookiee',zabrak:'Zabrak'}
const base='object/creature/player/'
function need(ok,why){if(!ok)throw new Error(why)}
function valid(row,t) {
  need(row && typeof t==='string' && row.template===t && Object.hasOwn(labels,row.species)
    && ['female','male'].includes(row.sex),'character-template')
  const file=row.species+'_'+row.sex+'.iff'
  need(t===base+file && row.sharedTemplate===base+'shared_'+file,'character-pair')
  need(row.requiredGameFeatures===(['ithorian','sullustan'].includes(row.species)?16:0),'character-restriction')
}
export function character1597(players,template,features,starter) {
  need(typeof template==='string' && players && Object.hasOwn(players,template),'character-unlisted')
  const row=players[template]
  valid(row,template)
  need(features===null || (Number.isInteger(features)&&features>=0&&features<=0xffffffff),'character-feature-input')
  const mask=row.requiredGameFeatures
  if(mask) {
    need(features!==null,'character-feature-unknown')
    need((features&mask)===mask,'character-feature-missing')
  }
  const starts=starts1607()
  need(Array.isArray(starter)&&starter.length===3&&typeof starter[0]==='string'&&
    Object.hasOwn(starts.rows,starter[0]) && starts.keys.includes(starter[1])&&
    starter[2]===starts.rows[starter[0]][1],'character-start')
  return Object.freeze({...row})
}
export function confirm1597(row,actor,opcode){
  valid(row,row?.template)
  return actor?.type==='Normal' && actor.species===labels[row.species] &&
    [opcode(row.template),opcode(row.sharedTemplate)].includes(actor.template)
}
const le=(n,size=4)=>{const b=Buffer.alloc(size);b.writeUIntLE(n,0,size);return b}
const text=s=>Buffer.concat([le(s.length,2),Buffer.from(s,'ascii')])
const wide=s=>Buffer.concat([le(s.length),Buffer.from(s,'utf16le')])
export function packet1597(players,template,features,starter,name,opcode){
  const row=character1597(players,template,features,starter)
  need(typeof name==='string'&&/^[A-Z][a-z]{9}$/.test(name),'character-name')
  const scale=Buffer.alloc(4);scale.writeFloatLE(1)
  return Buffer.concat([le(14,2),le(opcode('ClientCreateCharacter')),text(''),wide(name),
    text(row.template),text('mos_eisley'),text(''),text(''),text(starter[1]),Buffer.of(0),
    scale,wide(''),Buffer.of(0),text(starter[0]),text(starter[2])])
}
