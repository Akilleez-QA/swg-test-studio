// Private reduction only. The loader authenticates the original buyer, grant,
// learn action, paired cuts, kept success and delivery in their original order.
import {isDeepStrictEqual as same} from 'node:util'
const server=2628058241,shared=0xc5b65b29
const id=x=>typeof x==='string'&&/^[1-9]\d{0,18}$/.test(x)&&BigInt(x)>1n&&BigInt(x)<2n**63n
const int=x=>Number.isInteger(x)&&x>=-2147483648&&x<=2147483647
const path='object/tangible/wearables/jacket/shared_jacket_lifeday_figrin_dan.iff'
export function jacket1654(record,authenticate){
  const out={cuts:[],decrement:null,output:null,issue:null,differences:[]}
  let field='authentication'
  function require(ok,key){field=key;if(!ok)throw Error()}
  function compare(key,expected,actual){
    if(expected!==actual)out.differences.push({key,expected,actual})
  }
  try{
    const {job,frames}=structuredClone(authenticate(record))
    require(['attempt','generation','build','session'].every(k=>typeof job[k]==='string'&&job[k])&&
      job.year===2011&&job.vendor==='imperial'&&job.actor===job.buyer&&job.shared===shared,'job')
    const ids=[job.actor,job.bag,job.purchase,job.tool,job.ms]
    require(ids.every(id)&&new Set(ids).size===ids.length,'identity')
    require(Array.isArray(frames)&&frames.length<=3,'frames')
    let seq=0,revision=-1,preview
    for(const [i,phase] of ['purchased','selected','delivered'].entries()){
      const f=frames[i]
      require(f&&same(f.binding,job)&&Number.isSafeInteger(f.sequence)&&f.sequence>seq,phase+'.binding')
      seq=f.sequence
      const a=f.privateCut,v=f.play
      require(a?.actor===job.actor&&a.bag===job.bag&&a.phase===phase&&a.server===server&&
        typeof a.learned==='boolean'&&typeof a.present==='boolean'&&
        (a.present?int(a.uses):a.uses===null),phase+'.uses')
      const row={phase,present:a.present,uses:a.uses,learned:a.learned,references:null}
      out.cuts.push(row)
      require(v?.complete===true&&v.actor===job.actor&&Array.isArray(v.draftMap)&&
        Number.isSafeInteger(v.revision)&&v.revision>=0&&v.revision>=revision,phase+'.play')
      const hits=v.draftMap.filter(([s,c])=>s===server||c===shared)
      require(hits.length<=1&&hits.every(([s,c,n])=>s===server&&c===shared&&int(n)&&n>0),phase+'.pair')
      row.references=hits[0]?.[2]??null
      require(a.learned===(hits.length===1)&&(!i||a.learned)&&(!i||a.present),phase+'.learned')
      if(!i){
        require(!a.learned&&!a.present&&a.purchase===job.purchase&&int(a.packaged),'purchase')
        row.packaged=a.packaged
        compare('packaged',5,a.packaged)
      }else if(i===1){
        require(v.revision>revision&&v.craftingStage===2&&a.tool===job.tool&&a.ms===job.ms&&
          id(a.preview)&&!ids.includes(a.preview)&&f.learnedFrom===job.purchase,'selection')
        preview=a.preview
        compare('learnedUses',5,a.uses)
      }else{
        require(f.success===true&&f.kept===true&&f.settled===true&&a.product===preview&&
          int(a.count)&&Number.isInteger(a.source)&&a.source>=0&&a.source<=0xffffffff,'delivery')
        out.output={id:a.product,source:a.source,count:a.count}
        require(a.source===server,'source')
        const item=f.item
        require(item?.id===preview&&item.template===path&&item.parent===job.bag&&item.arrangement===-1&&
          item.present===true&&item.ready===true&&Number.isSafeInteger(item.life)&&item.life>0,'receipt')
        out.output.life=item.life
        out.decrement=out.cuts[1].uses-a.uses
        compare('decrement',1,out.decrement)
      }
      revision=v.revision
    }
  }catch{out.issue=field}
  return out
}
