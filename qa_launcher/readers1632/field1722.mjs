// One private authenticated Field Survival view. No expectations from W6.
import {isDeepStrictEqual as same} from 'node:util'
const tag=x=>typeof x==='string'&&!!x.trim()
const pos=x=>Number.isSafeInteger(x)&&x>0
const skill=x=>typeof x==='string'&&/^expertise_[a-z0-9_]+_[1-9][0-9]*$/.test(x)
const ends={arrowShaftBottom:'D',arrowShaftLeft:'L',arrowShaftRight:'R',
 arrowHeadDown:'U',arrowHeadLeft:'L',arrowHeadRight:'R'}
const joints={arrowTeeTop:'ULR',arrowTeeBottom:'DLR',arrowElbowTL:'UL',arrowElbowTR:'UR',
 arrowElbowBL:'DL',arrowElbowBR:'DR',arrowShaftHorizontal:'LR',arrowShaftVertical:'UD'}
const step={U:[-1,0,'D'],D:[1,0,'U'],L:[0,-1,'R'],R:[0,1,'L']}
function edges(cells,frame){
 const graph=new Map(),links=[]
 const check=x=>{if(!x)throw Error('unresolved arrow')}
 for(const {tier,grid,skill,parts} of cells){
   const key=tier+','+grid
   check(!graph.has(key)&&Array.isArray(parts))
   const ports=new Map()
   for(const name of parts){
     const dirs=skill?ends[name]:joints[name]
     check(typeof dirs==='string'&&(skill||parts.length===1))
     for(const d of dirs){
       check(!ports.has(d))
       ports.set(d,skill?(name.startsWith('arrowHead')?'in':'out'):'path')
     }
   }
   graph.set(key,{tier,grid,skill,ports,seen:false})
 }
 for(const root of graph.values()){
   if(root.seen||!root.ports.size)continue
   for(const [port,type] of root.ports){
     if(type!=='out')continue
     const work=[[root,port]],targets=[]
     while(work.length){
       const [node,d]=work.pop(),[dy,dx,back]=step[d]
       const next=graph.get([node.tier+dy,node.grid+dx].join(','))
       check(next&&next!==root&&next.ports.has(back))
       if(next.skill){
         check(next.ports.get(back)==='in'&&!targets.includes(next.skill))
         targets.push(next.skill)
         next.ports.set(back,'matched')
       }else{
         check(!next.seen);next.seen=true
         for(const dir of next.ports.keys())if(dir!==back)work.push([next,dir])
       }
     }
     check(targets.length)
     for(const to of targets)links.push({from:root.skill,to,frame})
   }
 }
 for(const x of graph.values())for(const type of x.ports.values())
   check(type!=='in'&&(type!=='path'||x.seen))
 return links
}
export function field1722(record,authenticate){
 const out={binding:null,view:null,tree:null,icons:[],links:[],linksComplete:false,previews:[],issues:[]}
 const note=(field,expected,actual)=>out.issues.push({stage:'Field Survival',field,expected,actual:actual??null})
 try{
   const v=structuredClone(authenticate(record)),b=v.binding,f=v.grid
   if(!b||!tag(v.view)||v.tree!==16||v.current!==true||v.continuous!==true||
      v.windows!==true||v.viewCount!==1||b.ordinary!==true||b.profession!=='medic_1a'||
      ![b.attempt,b.build,b.generation,b.session,b.actor,b.life].every(tag)){
     note('scope','one original Windows Medic view',v.view);return out
   }
   Object.assign(out,{binding:b,view:v.view,tree:v.tree})
   const draw=x=>x&&x.view===v.view&&same(x.binding,b)&&x.tree===16&&tag(x.frame)&&
      x.foreground===true&&x.presented===true&&x.unobscured===true&&x.current===true
   if(!draw(f)||!Array.isArray(f.cells)){note('grid','presented grid',null);return out}
   let whole=f.complete===true&&f.boxCount===35&&f.cells.length===f.boxCount
   const seen=new Set()
   for(const c of f.cells){
     if(!pos(c.tier)||c.tier>5||!pos(c.grid)||c.grid>7||c.complete!==true||!Object.hasOwn(c,'skill')||
         (c.skill!==null&&(!skill(c.skill)||c.iconDrawn!==true||seen.has(c.skill)))){
       whole=false;note('cell','identified visible icon or verified empty cell',[c.tier,c.grid]);continue
     }
     if(c.skill!==null){
       seen.add(c.skill)
       out.icons.push({skill:c.skill,tier:c.tier,grid:c.grid,rankMin:null,rankMax:null,frame:f.frame})
     }
   }
   if(whole&&seen.size){
     try{out.links=edges(f.cells,f.frame);out.linksComplete=true}
     catch{note('links','continuous rendered arrows with both endpoints',null)}
   }else note('coverage','one complete grid',f.cells.length)
   const conflict=new Set()
   for(const p of v.previews??[]){
     const icon=out.icons.find(x=>x.skill===p.skill)
     if(!icon||!draw(p)||p.complete!==true||!skill(p.selected)||
        p.selected.replace(/_[0-9]+$/,'')!==p.skill.replace(/_[0-9]+$/,'')){
       note('preview','same displayed icon and selection',p.frame);continue
     }
     if(pos(p.maxRank)&&p.rankTextDrawn===true&&p.skill.endsWith('_1')){
       if(icon.rankMax!==null&&icon.rankMax!==p.maxRank)conflict.add(p.skill)
       if(conflict.has(p.skill)){icon.rankMin=icon.rankMax=null;note('rank span','consistent display',p.skill)}
       else Object.assign(icon,{rankMin:1,rankMax:p.maxRank,rankFrame:p.frame})
     }
     const valid=p.requirementsDrawn===true&&p.textMatched===true&&Number.isSafeInteger(p.tierPoints)&&
       p.tierPoints>=0&&Array.isArray(p.parents)&&p.parents.length<=1&&p.parents.every(skill)
     if(!valid)note('requirements','complete rendered requirements',p.frame)
     out.previews.push({skill:p.skill,selected:p.selected,frame:p.frame,complete:valid,
       parents:valid?p.parents:null,tierPoints:valid?p.tierPoints:null})
   }
 }catch{note('provider','authenticated UI observations',null)}
 return out
}
