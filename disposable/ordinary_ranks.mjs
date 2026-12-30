// Stock unsorted Script.tablePage, with response values in subscription order.
const need=ok=>{if(!ok)throw Error('Unavailable guild rank control')}
const callbacks=new Map([['onGuildRankSummaryResponse','summary'],['onGuildRankListResponse','matrix'],
  ['onRankMembersResponse','members'],['onRemoveOwnRank','held']])
const data='comp.tablepage.datatable',table='comp.tablepage.table'
function decode(p){
  const {commands,view}=p
  const props=new Map(),cols=[],subs=[]
  for(const {code,narrow,wide} of commands){
    const [w,key,handler,...args]=narrow,k=w.toLowerCase()
    if(code===5){
      need(!w&&key.length===1&&wide.length===0&&callbacks.has(handler)&&args.length%2===0)
      const fields=[]
      for(let i=0;i<args.length;i+=2)fields.push((args[i]+'.'+args[i+1]).toLowerCase())
      subs.push({index:subs.length,type:key.charCodeAt(0),handler,fields})
    }
  }
  const ok=subs.find(s=>s.type===9)
  need(ok&&subs.filter(s=>s.type===9).length===1&&subs.every(s=>s.handler===ok.handler))
  const kind=callbacks.get(ok.handler)
  if(kind==='held'){
    need(view?.list&&!view.disabled&&view.title==='@guild:member_rank_title'&&
      view.prompt==='Select a rank to remove from yourself.'&&view.rows.every(Boolean)&&
      view.buttons.some(b=>!b.disabled&&b.event===ok.index&&b.role==='ok'&&b.label==='@ok')&&
      ok.fields.includes('list.lstlist.selectedrow'))
    return {kind,title:view.title,columns:['Rank'],rows:view.rows.map(x=>[x]),ok}
  }
  need(p.template==='Script.tablePage')
  for(const {code,narrow,wide} of commands){
    if(code===5)continue
    if(code===1){
      need(!cols.length&&narrow[0].toLowerCase()===data)
      continue
    }
    need(narrow.length===2&&wide.length===1&&wide[0].isWellFormed())
    const [w,key]=narrow.map(s=>s.toLowerCase()),v=wide[0]
    if(code===8){
      need(w===data&&key==='name'&&v===String(cols.length)&&cols.length<256)
      cols.push([])
    }else if(code===4){
      const i=Number(w.split('.').at(-1)),col=cols[i]
      need(col&&w===data+'.'+i&&key==='name'&&v==='data'+col.length)
      col.push(w+'.'+v+'.value')
    }else{
      const path=w+'.'+key
      need(code===3&&!props.has(path))
      props.set(path,v)
    }
  }
  const title=props.get('bg.caption.lbltitle.text'),prompt=props.get('comp.prompt.lblprompt.text')
  const enabled=w=>['enabled','visible'].every(k=>!props.has(w+'.'+k)||/^(true|1)$/i.test(props.get(w+'.'+k)))
  need(title&&enabled(table)&&enabled('btnok')&&props.get('btnok.text')==='@ok'&&cols[0]?.length)
  const columns=cols.map((c,i)=>{
    const label=props.get(data+'.'+i+'.label')
    need(label&&c.length===cols[0].length)
    return label
  })
  const rows=cols[0].map((_,i)=>cols.map(col=>props.get(col[i])??null))
  need(rows.every(r=>r[0])&&columns[0]===(kind==='summary'?'Rank':'Name'))
  const other=kind==='summary'&&enabled('btnother')&&props.get('btnother.visible')?.toLowerCase()==='true'&&
    props.get('btnother.text')==='Add/Remove Members'&&prompt==='@guild:guild_rank_summary_prompt_with_add_remove'
  if(kind==='members')need(columns.join('|')==='Name|Action'&&prompt==='Select a member to add or remove.')
  if(kind==='summary')need(columns.join('|')==='Rank|Count|Show')
  const required=[table+'.logicalrowindex',table+'.selectedrow']
  if(other)required.push('this.otherpressed')
  need(required.length===ok.fields.length&&required.every(k=>ok.fields.includes(k)))
  return {kind,title,prompt,columns,rows,other,ok}
}
export function rankControls({actor,guard,readGuild,pages,submit,client}){
  let flow
  function opened(kind,guildId){
    flow={guildId,session:guard().session,after:pages.order(),kind:kind==='rankSummary'?'summary':'matrix'}
  }
  function readRanks(){
    const s=guard(),p=pages.api.readPrompts().filter(x=>x.commands?.some(c=>c.code===5&&callbacks.has(c.narrow[2])))
    if(!flow||!s.session||flow.session!==s.session||flow.guildId!==readGuild()||p.length!==1)return null
    const [page]=p
    if(page.update||page.order<=flow.after||!['0',actor].includes(page.object))return null
    try{
      const data=decode(page)
      if(data.kind!==flow.kind||flow.kind==='members'&&data.title!==flow.rank)return null
      return {actor,guildId:flow.guildId,page:page.page,order:page.order,...data}
    }catch{return null}
  }
  function choose(kind,page,order,row,label){
    const original=flow,d=readRanks(),s=guard()
    need(d&&d.page===page&&d.order===order&&Number.isInteger(row)&&label&&d.rows[row]?.[0]===label&&
      d.rows.filter(r=>r[0]===label).length===1&&label!=='Unknown Player')
    const edit=kind==='rankMembers'||kind==='addRankMember'
    need(s.canEditRanks===edit)
    if(kind==='rankMembers')need(d.kind==='summary'&&d.other)
    if(kind==='addRankMember')need(d.kind==='members'&&d.rows[row][1]==='Add')
    if(kind==='ownRanks')need(d.kind==='matrix'&&label===s.guildMemberName)
    if(kind==='removeOwnRank')need(d.kind==='held'&&original.member===s.guildMemberName)
    function verify(){
      const now=guard()
      need(flow===original&&now.canEditRanks===edit&&now.guildMemberName===s.guildMemberName&&
        readRanks()?.order===order)
    }
    const request={kind,actor,guildId:d.guildId,title:d.title,page,order,row,label,rank:original.rank}
    const next=kind==='rankMembers'?{kind:'members',rank:label}:kind==='ownRanks'?{kind:'held',member:label}:null
    const answer=d.kind==='held'?pages.listAnswer(page,d.ok.index,row):
      client.pageResponse(page,d.ok.index,d.ok.fields.map(k=>k==='this.otherpressed'?'true':String(row)))
    return submit(request,answer,()=>{
      verify()
      pages.consume(page,order)
      flow=next?{...next,session:original.session,guildId:d.guildId,after:pages.order()}:null
    })
  }
  return {opened,api:{readRanks,rankMembers:(...a)=>choose('rankMembers',...a),
    addRankMember:(...a)=>choose('addRankMember',...a),ownRanks:(...a)=>choose('ownRanks',...a),
    removeOwnRank:(...a)=>choose('removeOwnRank',...a)}}
}
