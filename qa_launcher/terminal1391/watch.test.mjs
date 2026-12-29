import assert from 'node:assert/strict'
import {watchRemoval} from './retirement.mjs'
const peer={},index=new Map(['1','2'].map(id=>[id,{present:true,ready:true,life:3}]))
const remove={type:'object',id:'2',present:false}
const start=()=>watchRemoval(peer,index,'1','2',1)
for(const args of [[remove,{},1],[remove,peer,2],[{type:'scene'},peer,1],
  [{...remove,id:'1'},peer,1],[{...remove,present:true},peer,1]]){
  const w=start()
  w.receive(...args);w.receive(remove,peer,1);assert.equal(w.status(),'unknown')
}
const w=start()
w.receive({...remove,id:'3'},peer,1);assert.equal(w.status(),'pending')
w.receive(remove,peer,1);assert.equal(w.status(),'removed')
w.receive(remove,peer,1);assert.equal(w.status(),'unknown')
const other=start()
index.get('2').life++
other.receive(remove,peer,1);assert.equal(other.status(),'unknown')
