'use client';
import {useEffect, useMemo, useState} from 'react';
import {Alert, Button, Select, message} from 'antd';

type Key = {shop:string; site:string; sku:string};
type Row = Key & {name:string};
type User = {open_id:string; name:string; items:Key[]};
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

  async function load() {
    const r = await fetch('/api/access/users',{cache:'no-store'});
    if (!r.ok) throw Error();
    const x = await r.json();
    setUsers(x.users); setItems(x.items);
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

  return <section className="panel access-panel">
    <div className="panelhead"><div><h2>员工商品权限</h2><p>员工首次使用飞书登录后出现在列表中；默认无商品权限。</p></div></div>
    <Alert type="info" showIcon message="当前使用管理员手动分配的模拟商品，赛狐负责人自动同步尚未接入。"/>
    {error && <Alert type="error" showIcon message={error} style={{marginTop:12}}/>}
    <div className="access-fields">
      <label htmlFor="access-user">员工<Select id="access-user" placeholder="选择已登录员工" value={id} showSearch optionFilterProp="label" onChange={value => {setId(value);setShop(undefined);setSite(undefined);setChosen((users.find(u => u.open_id === value)?.items || []).map(encode));}} options={users.map(u => ({value:u.open_id,label:u.name}))}/></label>
      <label htmlFor="access-shop">店铺<Select id="access-shop" placeholder="先选择店铺" disabled={!id} value={shop} showSearch optionFilterProp="label" onChange={value => {setShop(value);setSite(undefined);}} options={shops.map(value => ({value,label:value}))}/></label>
      <label htmlFor="access-site">国家 / 站点<Select id="access-site" placeholder="再选择国家 / 站点" disabled={!shop} value={site} onChange={setSite} options={sites.map(value => ({value,label:value}))}/></label>
    </div>
    <div className="access-products"><label htmlFor="access-sku">SKU / 中文品名</label><Select id="access-sku" mode="multiple" showSearch optionFilterProp="label" placeholder={site ? '选择要分配的 SKU，可搜索 SKU 或品名' : '请先选择店铺和国家 / 站点'} disabled={!site} value={selectedInScope} onChange={values => setChosen(previous => [...previous.filter(key => !scopeKeys.has(key)), ...values])} options={scopeItems.map(x => ({value:encode(x),label:`${x.sku} · ${x.name}`}))}/><p>可在不同店铺和站点继续选择；切换范围不会清除已选商品。</p></div>
    {id && <div className="access-selected"><div className="access-selected-head"><div><h3>已选商品 <span>{chosen.length}</span></h3><p>保存后，员工只能查看分配给他的商品。</p></div><Button type="primary" disabled={!!missing.length} loading={busy} onClick={save}>保存权限</Button></div>
      {missing.length > 0 && <Alert type="warning" showIcon message="部分已分配商品已不在当前商品列表中，请核实并移除后再保存。" style={{marginBottom:12}}/>}
      {chosen.length ? <ul className="access-list">{chosen.map(key => {const row = itemByKey.get(key); const item = row || decode(key); return <li key={key}><div><strong>{item.sku}</strong><span>{row?.name || '商品已不在列表中'}</span><small>{item.shop} / {item.site}</small></div><Button type="link" danger aria-label={`移除 ${item.shop} ${item.site} ${item.sku}`} onClick={() => setChosen(previous => previous.filter(x => x !== key))}>移除</Button></li>;})}</ul> : <div className="access-empty">尚未选择商品，请先选择店铺和国家 / 站点。</div>}
    </div>}
  </section>;
}
