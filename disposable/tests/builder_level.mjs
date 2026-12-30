import test from 'node:test'
import assert from 'node:assert/strict'
import {pathToFileURL} from 'node:url'
import {load} from '../fresh_create.mjs'
import {builderLevel} from '../builder_level.mjs'
const root=process.env.STUDIO_TEST_LIBRARY
await load(root)
const lib=name=>import(pathToFileURL(root+'/lib/'+name+'.js'))
const {Interactions}=await lib('interactions')
const {Dialogues}=await lib('dialogues')

test('ordinary live use and subscribed SUI responses wait for measured level',async()=>{
  const sent=[],windows=[],send=p=>sent.push(p)
  const target={id:'22',life:2,range:2,category:'Terminal',
    template:'object/tangible/terminal/shared_terminal_character_builder.iff'}
  const scene={target:()=>target,contact:()=>target,strings:{text:t=>t,radial:()=>''}}
  const menus=new Interactions('11',scene,send,()=>1)
  const dialogues=new Dialogues({id:'11'},scene,menus,e=>windows.push(e),send,()=>1)
  const pending=menus.request({kind:'menu',id:'22',life:2})
  menus.receive({type:'menu',sequence:1,id:'22',entries:[{type:21,item:4,flags:3,parent:0,label:''}]})
  let level=1
  const args={observation:{current:()=>({characterId:'11',roadmap:'example',level})},
    current:()=>({connected:true,current:true,ordinary:true,actor:'11',terminal:target}),
    dialogues,terminal:target,menu:await pending,level:2,catalog:{levels:[1,2]},signal:new AbortController().signal}
  assert.throws(()=>builderLevel({...args,menu:{status:'timeout'}}))
  const flow=builderLevel(args)
  function next(page,prompt,rows){
    const prop=(key,value)=>({code:3,narrow:[key,'Text'],wide:[value]})
    const commands=[prop('bg.caption.lbltitle','Test Center Terminal'),prop('prompt.lblprompt',prompt),
      {code:5,narrow:['','\t','return',...(rows?['list.lstlist','selectedrow']:['txtinput','text'])],wide:[]}]
    rows?.forEach((v,i)=>commands.push({code:4,narrow:['list.datalist','name'],wide:[String(i)]},
      prop('list.datalist.'+i,v)))
    dialogues.receive({type:'page',object:'22',page,template:rows?'Script.listbox':'Script.inputbox',commands})
    flow.advance(windows.at(-1))
  }
  next(1,'Current Testing Options:',['Other','Skills'])
  next(2,'Select the desired Roadmap option',['Select Roadmap','Other','Set Level'])
  next(3,'Enter your desired level.')
  assert.equal(sent.length,5)
  assert.equal(flow.read().observed,false)
  level=2
  assert.equal(flow.read().observed,true)
})
