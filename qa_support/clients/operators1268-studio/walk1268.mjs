// One authenticated prior pose per step. No alternate targets, commands or retries.
const valid=p=>Array.isArray(p)&&p.length===3&&p.every(Number.isFinite)
const need=x=>{if(!x)throw Error('market-approach')}
export const near=(p,q)=>valid(p)&&valid(q)&&Math.hypot(...p.map((v,i)=>v-q[i]))<=.12
export const site=(p,i)=>valid(p)&&Math.hypot(p[0]+6131+1.375*i,p[2]-1860-.25*i)<=.12
export function approach(send,healthy){
  let n=0,running=false,failed=false,last,stopped=false,stamp
  return Object.freeze({
    get index(){return n},
    get stopped(){return stopped},
    valid:()=>!failed,
    accepts:p=>!failed&&near(last,p),
    correction(p){if(last&&!near(p,last))failed=true},
    async frame(row){
      need(!running&&!failed&&healthy()&&n<9)
      running=true
      try{
        const {position:p,target:q,index,op}=row
        need(Object.keys(row).sort().join(',')==='index,op,position,target'&&index===n+1&&
          site(p,n)&&(!last||near(p,last))&&valid(q))
        const dx=q[0]-p[0],dz=q[2]-p[2],length=Math.hypot(dx,dz)
        const stop=n===8
        need(stop?op==='stop'&&q.every((v,i)=>p[i]===v):
          op==='walk'&&q[0]===-6131-1.375*index&&q[2]===1860+.25*index&&length>0&&length<=1.5)
        const start=performance.now(),delay=stop?100:Math.ceil(1000*length/1.35)
        await new Promise(resolve=>setTimeout(resolve,delay+2))
        need(!failed&&healthy()&&performance.now()-start>=delay)
        const clock=send.clock()
        need(Number.isSafeInteger(clock)&&clock>=0&&clock<=0xffffffff&&
          (stamp===undefined||clock>stamp&&clock-stamp>=delay))
        stamp=clock
        last=[...q]
        n++
        send.move(clock,last,stop?Math.atan2(-1.375,.25):Math.atan2(dx,dz),stop?0:1.35)
        stopped=stop
        return {sent:true,index:n}
      }catch(e){failed=true;throw e}finally{running=false}
    }
  })
}
