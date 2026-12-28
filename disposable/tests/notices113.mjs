// Synthetic Script pages, matching I1 library/sui and player/veteran_rewards.
// No production text, page IDs or character data are sampled.
const max=Math.fround(3.4028234663852886e38)
const field=(key,property,value)=>({code:3,narrow:[key,property],wide:[value]})
const set=(name,value)=>field(name,'Text',value)
const hidden=key=>['Enabled','Visible'].map(prop=>field(key,prop,'False'))
const text='Prompt.lblPrompt',title='bg.caption.lblTitle'
const callbacks=(name,...args)=>[9,10].map(n=>({code:5,wide:[],narrow:['',String.fromCharCode(n),name,...args]}))
const page=(page,template,commands)=>({type:'page',page,template,commands,object:'0',location:[max,max,max],range:0,update:false})
export const info=(n=11)=>page(n,'Script.messageBox',[...callbacks('noHandler'),
  set(text,'Synthetic notice'),set(title,'@base_player:swg'),...hidden('btnRevert'),...hidden('btnCancel'),set('btnOk','@ok')])
export const receipt=(n=12)=>page(n,'Script.messageBox',[...callbacks('handleSUI'),
  set(text,'@travel:ticket_purchase_complete'),set(title,'@base_player:swg'),...hidden('btnCancel'),...hidden('btnRevert')])
export const choice=(n=13)=>page(n,'Script.messageBox',[...callbacks('msgUseTravelCouponSui'),
  set(text,'Synthetic voucher'),set(title,'@base_player:swg'),...hidden('btnRevert'),set('btnCancel','@cancel'),set('btnOk','@ok')])
export function announcement(n=14,transfer=false){
  const label='List.dataList'
  const rows=transfer?['at my next login','tomorrow','in a week','in a month'].map(t=>
    'I am not ready to transfer yet.  Remind me '+t+'.').concat('','I am ready to transfer now.'):
    ['@veteran_new:ask_next_login','@veteran_new:ask_one_day','@veteran_new:ask_one_week','',
     '@veteran_new:color_lime_green Synthetic event']
  return page(n,'Script.listBox',[
    ...callbacks(transfer?'handleFreeCtsAnnouncement':'handleRewardAnnouncement','List.lstList','SelectedRow',title,'Text',
      ...(transfer?[]:['this','otherPressed'])),
    set(title,transfer?'Star Wars Galaxies Free Character Transfer Service':'@veteran_new:announcement_box_title'),
    set(text,transfer?'This character is eligible for a Free Character Transfer to one of the following designated galaxy servers:\n\n\tSynthetic\n\nPlease select one of the following options.':
      '@veteran_new:announcement\n \n@veteran_new:multiple_events_help_text'),
    ...hidden('btnCancel'),set('btnOk','@ok'),{code:1,narrow:[label],wide:[]},
    ...rows.flatMap((s,i)=>[{code:4,wide:[String(i)],narrow:[label,'Name']},set(label+'.'+i,s)]),
    ...(transfer?[]:[field('btnOther','visible','true'),set('btnOther','@veteran_new:launch_browser')])
  ])
}
export const update=e=>({...e,update:true,commands:[e.commands.find(c=>c.narrow[0]===text)]})
export function wirePage(e,opcode){
  const u=(n,size=4)=>{const b=Buffer.alloc(size);b.writeUIntLE(n,0,size);return b}
  const f=n=>{const b=Buffer.alloc(4);b.writeFloatLE(n);return b}
  const str=s=>[u(Buffer.byteLength(s),2),Buffer.from(s)]
  const wide=s=>[u(s.length),Buffer.from(s,'utf16le')]
  return Buffer.concat([u(2,2),u(opcode(e.update?'SuiUpdatePageMessage':'SuiCreatePageMessage')),u(e.page),
    ...str(e.template),u(e.commands.length),...e.commands.flatMap(c=>[u(c.code,1),u(c.wide.length),
    ...c.wide.flatMap(wide),u(c.narrow.length),...c.narrow.flatMap(str)]),Buffer.alloc(8),...e.location.map(f),f(e.range)])
}

export const quest=(n=41)=>page(n,'Script.messageBox',[...callbacks('noHandlerNeeded'),
  field('this','Size','400,200'),set(title,'@quest/groundquests:quest_updated_title'),
  set(text,'@quest/groundquests:quest_updated_msg \n\n Synthetic quest'),...hidden('btnRevert'),
  ...hidden('btnCancel'),set('btnOk','@ok'),set('btnOk','@new_player:okay_button')])
export const instructions=(n=42)=>page(n,'Script.messageBox',[...callbacks('noHandler'),
  field('this','Size','475,575'),field('this','Location','100,100'),
  set(title,'@click_respec:respec_title'),set(text,'@click_respec:respec_message'),
  ...hidden('btnRevert'),...hidden('btnCancel'),set('btnOk','@ok')])

export const chronicles=(n=31)=>page(n,'Script.messageBox',[
  ...callbacks('ChroniclesTermsOfServiceCompleted'),
  field('this','autosave','false'),field('this','Size','484,312'),field('this','Location','320,256'),
  set(title,'@saga_system:pgc_terms_of_service_title'),set(text,'@saga_system:pgc_terms_of_service_text'),
  ...hidden('btnRevert'),...hidden('btnCancel'),set('btnOk','@ok')])
