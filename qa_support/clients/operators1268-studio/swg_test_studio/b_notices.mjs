// Receive only. No page handler, response, dismissal, selection or web action.
// Script subscriptions are inherited by updates, including both close events.
const title='bg.caption.lblTitle', prompt='Prompt.lblPrompt', list='List.dataList'
const notice='@veteran_new:', ticket='@travel:ticket_purchase_complete'
const maxFloat=Math.fround(3.4028234663852886e38)
const classes=new Map([['noHandler','display'],['noHandlerNeeded','quest'],['payCondemnedFees','payment'],['handleSUI','generic'],
  ['handleRewardAnnouncement','veteran'],['handleFreeCtsAnnouncement','transfer'],
  ['msgUseTravelCouponSui','voucher']])
const templates=new Map([['Script.messageBox','message'],['Script.listBox','list'],['Script.inputBox','input']])
const same=(a,b)=>a.length===b.length&&b.every((x,i)=>x===a[i])
const valid=s=>typeof s==='string'&&!/[\0\ufffd]/.test(s)
const require=x=>{if(!x)throw Error('unrecognized')}
const transferTitle='Star Wars Galaxies Free Character Transfer Service'
const transferPrompt='This character is eligible for a Free Character Transfer to one of the following designated galaxy servers:'
const transferRows=['at my next login','tomorrow','in a week','in a month'].map(time=>
  'I am not ready to transfer yet.  Remind me '+time+'.').concat('','I am ready to transfer now.')

// Match the complete producer shapes in player/veteran_rewards.java and
// library/sui.java. In particular the list separator is a legitimate empty row.
function classify(e){
  const c=e.commands
  let i=0
  function take(code,narrow){
    const row=c[i++]
    require(row?.code===code&&same(row.narrow,narrow))
    require(row.wide.length===(code===3||code===4?1:0)&&row.wide.every(valid))
    return row.wide[0]
  }
  function prop(widget,property,expected){
    const v=take(3,[widget,property])
    require(expected===undefined||v===expected)
    return v
  }
  const text=(widget,value)=>prop(widget,'Text',value)
  function hide(name){prop(name,'Enabled','False');prop(name,'Visible','False')}
  const handler=c[0]?.narrow[2],kind=classes.get(handler)
  require(kind)
  const args=[]
  if(kind==='veteran'||kind==='transfer'){
    args.push('List.lstList','SelectedRow',title,'Text')
    if(kind==='veteran')args.push('this','otherPressed')
  }
  for(const code of [9,10])take(5,['',String.fromCharCode(code),handler,...args])
  if(kind==='veteran'||kind==='transfer'){
    require(e.template==='Script.listBox')
    const veteran=kind==='veteran'
    text(title,veteran?notice+'announcement_box_title':transferTitle)
    const message=text(prompt)
    prop('btnCancel','Enabled','False');prop('btnCancel','Visible','False')
    text('btnOk','@ok')
    take(1,[list])
    const rows=[]
    while(c[i]?.code===4){
      const n=String(rows.length)
      require(take(4,[list,'Name'])===n)
      rows.push(text(list+'.'+n))
    }
    if(veteran){
      require(same(rows.slice(0,4),['ask_next_login','ask_one_day','ask_one_week'].map(x=>notice+x).concat('')))
      const events=rows.slice(4)
      require(events.length&&events.every(s=>/^@veteran_new:(empty_string|color_lime_green) .+$/s.test(s)))
      const multiple=events.some(s=>s.startsWith(notice+'color_lime_green '))
      require(message===notice+'announcement'+(multiple?'\n \n'+notice+'multiple_events_help_text':''))
      prop('btnOther','visible','true');text('btnOther',notice+'launch_browser')
    }else{
      require(same(rows,transferRows)&&message.startsWith(transferPrompt+'\n\n\t')&&
        message.endsWith('\n\nPlease select one of the following options.'))
    }
  }else{
    require(e.template==='Script.messageBox')
    if(kind==='generic'){
      text(prompt,ticket);text(title,'@base_player:swg')
      hide('btnCancel');hide('btnRevert')
    }else if(kind==='quest'){
      prop('this','Size','400,200')
      text(title,'@quest/groundquests:quest_updated_title')
      require(text(prompt).startsWith('@quest/groundquests:quest_updated_msg \n'))
      hide('btnRevert');hide('btnCancel');text('btnOk','@ok');text('btnOk','@new_player:okay_button')
    }else{
      require(kind==='display')
      if(c[i]?.narrow[0]==='this'){
        prop('this','Size','475,575');prop('this','Location','100,100')
        text(title,'@click_respec:respec_title');text(prompt,'@click_respec:respec_message')
      }else{
        const message=text(prompt),caption=text(title)
        require(message&&caption&&![message,caption].some(s=>s.includes('@travel:')))
      }
      hide('btnRevert');hide('btnCancel');text('btnOk','@ok')
    }
  }
  require(i===c.length)
  return kind
}

export function noticeStream(){
  const seen=new Set(),active=new Map()
  let fault
  function receive(e,canReceipt){
    if(e.type==='pageClose'){
      active.delete(e.page)
      seen.add(e.page)
      return
    }
    const stored=active.get(e.page)
    const callbacks=new Set((e.commands??[]).filter(c=>c.code===5).map(c=>classes.get(c.narrow[2])??'other'))
    const callback=callbacks.size===1?[...callbacks][0]:callbacks.size?'mixed':e.update&&stored?stored.kind:'none'
    const reject=reason=>{
      fault??={template:templates.get(e.template)??'other',callback,
        event:e.update?'update':'create',reason}
      throw Error('unexpected-dialog')
    }
    if(e.unsupported||!Number.isInteger(e.page)||e.page<0||!Array.isArray(e.commands)||
       e.object!=='0'||e.range!==0||e.location?.length!==3||!e.location.every(x=>x===maxFloat)||
       typeof e.update!=='boolean')reject('unsupported-or-associated')
    if(e.update){
      if(!stored||e.template!==stored.template)reject('unbound-update')
      // Only redundant, display-only writes on a recognized page are inert.
      // Never replace subscriptions, introduce controls or update a receipt.
      if(stored.kind==='generic'||!e.commands.length||!e.commands.every(c=>c.code===3&&
         c.narrow.length===2&&[prompt,title].includes(c.narrow[0])&&
         stored.labels.some(old=>same(c.narrow,old.narrow)&&same(c.wide,old.wide))))reject('changed-page')
      return
    }
    if(seen.has(e.page)||seen.size>=1024)reject('stale-or-duplicate')
    seen.add(e.page)
    let kind
    try{kind=classify(e)}catch{reject('unknown-or-interactive')}
    if(kind==='generic'&&!canReceipt)reject('out-of-context-receipt')
    active.set(e.page,{kind,template:e.template,labels:e.commands.filter(c=>c.code===3&&[prompt,title].includes(c.narrow[0]))})
    return kind==='generic'?'receipt':undefined
  }
  return {receive,scene(){active.clear()},fault:()=>fault}
}
