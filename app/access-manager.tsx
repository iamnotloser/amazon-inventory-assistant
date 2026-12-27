'use client';
import {useEffect, useMemo, useState} from 'react';
import {Alert, Button, Input, Select, Switch, message} from 'antd';

type Key = {shop:string; site:string; sku:string};
type Row = Key & {name:string};
type Reminder = {enabled:boolean;time:string;timezone:string;last_run:{day:string;state:string;detail:string}|null};
type User = {open_id:string; name:string; role:'admin'|'user'; items:Key[];reminder:Reminder};
const encode = (x:Key) => JSON.stringify([x.shop, x.site, x.sku]);
const decode = (value:string):Key => {const [shop,site,sku] = JSON.parse(value); return {shop,site,sku};};

export default function AccessManager() {
  const [users,setUsers] = useState<User[]>([]);
  const [items,setItems] = useState<Row[]>([]);
  const [id,setId] = useState<string>();
  const [shop,setShop] = useState<string>();
  const [site,setSite] = useState<string>();
  const [chosen,setChosen] = useState<string[]>([]);
  const [error,setError] = useState('');
  const [busy,setBusy] = useState(false);
  const [roleBusy,setRoleBusy] = useState(false);
  const [reminderBusy,setReminderBusy] = useState(false);
  const [reminderEnabled,setReminderEnabled] = useState(false);
  const [reminderTime,setReminderTime] = useState('09:00');
  const [schedulerActive,setSchedulerActive] = useState(false);
  const [inviteCode,setInviteCode] = useState('');

  async function load() {
    const r = await fetch('/api/access/users',{cache:'no-store'});
    if (!r.ok) throw Error();
    const x = await r.json();
    setUsers(x.users); setItems(x.items); setSchedulerActive(x.scheduler_active);
  }
  useEffect(() => {load().catch(() => setError('无法读取成员和权限设置'));}, []);

  const shops = useMemo(() => [...new Set(items.map(x => x.shop))].sort(), [items]);
  const sites = useMemo(() => [...new Set(items.filter(x => x.shop === shop).map(x => x.site))].sort(), [items,shop]);
  const scopeItems = useMemo(() => items.filter(x => x.shop === shop && x.site === site), [items,shop,site]);
  const itemByKey = useMemo(() => new Map(items.map(x => [encode(x),x])), [items]);
  const scopeKeys = useMemo(() => new Set(scopeItems.map(encode)), [scopeItems]);
  const selectedInScope = chosen.filter(key => scopeKeys.has(key));
  const missing = chosen.filter(key => !itemByKey.has(key));

  async function save() {
    if (!id || missing.length) return;
    setBusy(true);
    try {
      const r = await fetch('/api/access/assignments',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({open_id:id,items:chosen.map(decode)})});
      if (!r.ok) throw Error();
      await load(); message.success('权限已保存');
    } catch {message.error('保存失败，请稍后重试');} finally {setBusy(false);}
  }

  async function saveRole(role:'admin'|'user') {
    if (!id) return;
    setRoleBusy(true);
    try {
      const r = await fetch('/api/access/role',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({open_id:id,role})});
      if (!r.ok) {const data = await r.json().catch(()=>({})); throw new Error(typeof data.detail==='string'?data.detail:'保存失败');}
      await load(); message.success('角色已更新');
    } catch (e) {message.error(e instanceof Error?e.message:'保存失败，请稍后重试');} finally {setRoleBusy(false);}
  }

  async function saveReminder() {
    if (!id || !/^([01]\d|2[0-3]):[0-5]\d$/.test(reminderTime)) {message.error('请选择有效的提醒时间');return;}
    setReminderBusy(true);
    try {
      const r = await fetch('/api/access/reminder',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({open_id:id,enabled:reminderEnabled,time:reminderTime})});
      if (!r.ok) throw Error();
      await load(); message.success('提醒设置已保存');
    } catch {message.error('提醒设置保存失败');} finally {setReminderBusy(false);}
  }

  async function createInvite() {
    try {const r=await fetch('/api/workspaces/invite',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});if(!r.ok) throw Error();const data=await r.json();setInviteCode(data.token)} catch {message.error('创建邀请码失败');}
  }

  return <section className="panel access-panel">
    <div className="panelhead"><div><h2>员工商品权限</h2><p>成员首次飞书登录后出现在列表中，默认普通员工并需分配商品；管理员可在这里把成员设为管理员或普通员工。</p></div></div>
    <Alert type="info" showIcon message="当前使用管理员手动分配的模拟商品，赛狐负责人自动同步尚未接入。"/>
    <div className="space-invite"><h3>邀请员工加入空间</h3><p>生成一次性邀请码，24 小时内有效。请通过你信任的方式发送给员工；员工登录后在“加入已有空间”中使用。</p><Button onClick={createInvite}>生成邀请码</Button>{inviteCode&&<Input aria-label="一次性邀请码" readOnly value={inviteCode} onFocus={e=>e.target.select()}/>}</div>
    {error && <Alert type="error" showIcon message={error} style={{marginTop:12}}/>}
    <div className="access-fields">
      <label htmlFor="access-user">员工<Select id="access-user" placeholder="选择已登录员工" value={id} showSearch optionFilterProp="label" onChange={value => {const user=users.find(u => u.open_id === value);setId(value);setShop(undefined);setSite(undefined);setChosen((user?.items || []).map(encode));setReminderEnabled(user?.reminder.enabled || false);setReminderTime(user?.reminder.time || '09:00');}} options={users.map(u => ({value:u.open_id,label:u.name}))}/></label>
      <label htmlFor="access-shop">店铺<Select id="access-shop" placeholder="先选择店铺" disabled={!id} value={shop} showSearch optionFilterProp="label" onChange={value => {setShop(value);setSite(undefined);}} options={shops.map(value => ({value,label:value}))}/></label>
      <label htmlFor="access-site">国家 / 站点<Select id="access-site" placeholder="再选择国家 / 站点" disabled={!shop} value={site} onChange={setSite} options={sites.map(value => ({value,label:value}))}/></label>
    </div>
    {id && <div style={{display:'flex',alignItems:'center',gap:12,flexWrap:'wrap',marginTop:18,color:'#365b4d',fontSize:13}}><label htmlFor="access-role">成员角色</label><Select id="access-role" value={users.find(u=>u.open_id===id)?.role} loading={roleBusy} style={{minWidth:160}} onChange={value=>saveRole(value)} options={[{value:'admin',label:'管理员'},{value:'user',label:'普通员工'}]}/><span style={{color:'#71867d',fontSize:12}}>管理员可查看全部商品并修改设置；普通员工只能查看下方分配的商品。</span></div>}
    <div className="access-products"><label htmlFor="access-sku">SKU / 中文品名</label><Select id="access-sku" mode="multiple" showSearch optionFilterProp="label" placeholder={site ? '选择要分配的 SKU，可搜索 SKU 或品名' : '请先选择店铺和国家 / 站点'} disabled={!site} value={selectedInScope} onChange={values => setChosen(previous => [...previous.filter(key => !scopeKeys.has(key)), ...values])} options={scopeItems.map(x => ({value:encode(x),label:`${x.sku} · ${x.name}`}))}/><p>可在不同店铺和站点继续选择；切换范围不会清除已选商品。</p></div>
    {id && <Alert type="warning" showIcon style={{marginTop:20}} message="企业空间的每日飞书提醒暂未接入，当前不会发送消息。"/>}
    {id && <div className="access-selected"><div className="access-selected-head"><div><h3>已选商品 <span>{chosen.length}</span></h3><p>保存后，员工只能查看分配给他的商品。</p></div><Button type="primary" disabled={!!missing.length} loading={busy} onClick={save}>保存权限</Button></div>
      {missing.length > 0 && <Alert type="warning" showIcon message="部分已分配商品已不在当前商品列表中，请核实并移除后再保存。" style={{marginBottom:12}}/>}
      {chosen.length ? <ul className="access-list">{chosen.map(key => {const row = itemByKey.get(key); const item = row || decode(key); return <li key={key}><div><strong>{item.sku}</strong><span>{row?.name || '商品已不在列表中'}</span><small>{item.shop} / {item.site}</small></div><Button type="link" danger aria-label={`移除 ${item.shop} ${item.site} ${item.sku}`} onClick={() => setChosen(previous => previous.filter(x => x !== key))}>移除</Button></li>;})}</ul> : <div className="access-empty">尚未选择商品，请先选择店铺和国家 / 站点。</div>}
    </div>}
  </section>;
}
