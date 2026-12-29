// Passive, one authenticated original. No capture, dispatch or settlement call.
import {isDeepStrictEqual as same} from 'node:util'
import {send1714} from './send1714.mjs'
import {logical1718} from './logical1718.mjs'
import {cursor1714} from './cursor1714.mjs'
import {native1718} from './native1718.mjs'
import {settle1714} from './settle1714.mjs'

export function drag1721(raw, authenticate) {
  const out={cursor:null,logical:null,logicalCounts:null,send:null,receipt:null,native:null,link:null,issues:[]}
  function gap(stage,field,expected,actual=null){
    out.issues.push({stage,field,expected,actual})
  }
  let r
  try { r=authenticate(raw) } catch {}
  if(!r?.binding||!r.pairs915){
    gap('scope','original','authenticated one-gesture record')
    return out
  }
  const {binding,pairs915}=r
  function read(stage,project,input) {
    try {
      const value=project(input,x=>x)
      for(const issue of value.issues)out.issues.push({...issue,stage:issue.stage?stage+'.'+issue.stage:stage})
      return out[stage]=value
    } catch {
      gap(stage,'shape','readable evidence')
      return null
    }
  }
  function source(k){
    const x=r[k]
    if(!x||!same(x.binding,binding)||!same(x.pairs915,pairs915)){
      gap(k,'scope','original binding and ordered pairs')
      return null
    }
    return x
  }
  // Keep original Buffers intact. Never consume a caller-provided send projection.
  const transport=source('send')
  const send=read('send',send1714,transport??{binding,pairs915})
  if(!send?.selection)return out
  const l=source('logical'), c=source('cursor'), t=source('receipt')
  if(l){
    const o=l.observation
    if(same(o?.binding,binding)){
      const count=x=>Number.isSafeInteger(x)&&x>=0?x:null
      out.logicalCounts={releases:count(o.releases),calls:count(o.calls)}
    }
    read('logical',logical1718,{...l,send})
  }
  if(c)read('cursor',cursor1714,{...c,send})
  if(t)read('receipt',settle1714,{binding,pairs915,arm_sha:r.arm_sha,terminal:t.terminal,send})
  const logical=out.logical?.logical
  if(r.native!=null&&c){
    read('native',native1718,{binding,frames:c.frames,logical,cut:r.native.cut,
      drag:r.native.drag,current:r.native.current,complete:r.native.complete})
  }
  // Correlation only. Visible cursor, native cursor and settlement outcomes
  // remain separate even on a perfectly correlated rejection or wrong tuple.
  const assoc=out.cursor?.association, j=send.join, t0=out.receipt?.receipt
  if(logical&&out.logical.send===send&&assoc&&j&&same(assoc,{...j,cursor:out.cursor.cursor})&&
     same(t0?.join,j)&&t0.complete===true&&t0.current===true&&
     /^[a-f0-9]{64}$/.test(r.arm_sha)&&typeof r.arm_sha==='string'&&
     t0.result?.arm_sha===r.arm_sha&&t0.result.chosen===binding.index){
    out.link={...j,logicalOrdinal:logical.logicalOrdinal,exitOrdinal:logical.exitOrdinal}
  }
  return out
}
