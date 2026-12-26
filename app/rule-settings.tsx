'use client';

import { useEffect, useMemo, useState } from 'react';
import { Alert, Button, InputNumber, Select, message } from 'antd';

type Key = 'purchase' | 'transport' | 'receiving' | 'safety' | 'target_days' | 'horizon';
type Override = Partial<Record<Key, number>>;
type Rules = {sites: Record<string, Override>; skus: Record<string, Override>; site_skus?: Record<string, Record<string, Override>>};
type Item = {sku: string; name: string; site: string};
const fields: [Key, string][] = [['purchase','采购周期'],['transport','运输周期'],['receiving','上架周期'],['safety','安全库存'],['target_days','到货后目标覆盖'],['horizon','最短推演范围']];
const emptyRules: Rules = {sites: {}, skus: {}};

export default function RuleSettings({items, onSaved}: {items: Item[]; onSaved: () => Promise<void>}) {
  const [rules, setRules] = useState<Rules>(emptyRules);
  const [drafts, setDrafts] = useState<Record<string, Override>>({});
  const [site, setSite] = useState<string>();
  const [sku, setSku] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const sites = useMemo(() => [...new Set(items.map(x => x.site))].sort().map(x => ({value:x,label:x})), [items]);
  const skus = useMemo(() => [...new Map(items.filter(x => x.site === site).map(x => [x.sku, x.name])).entries()].map(([code,name]) => ({value:code,label:`${code} · ${name}`})), [items,site]);
  useEffect(() => { fetch('/api/rules').then(r => {if(!r.ok) throw Error(); return r.json()}).then(setRules).catch(() => setError('未能读取分级规则，请刷新后重试。')); }, []);
  const draftKey = JSON.stringify([site, sku]);
  const saved = site ? (sku ? rules.site_skus?.[site]?.[sku] : rules.sites[site]) : undefined;
  const current = site ? drafts[draftKey] ?? saved ?? {} : {};
  function edit(key: Key, value: number | null) {
    const next = {...current};
    if(value === null) delete next[key]; else next[key] = value;
    setDrafts(prev => ({...prev, [draftKey]: next}));
  }
  async function save() {
    if(!site) return;
    setBusy(true);
    try {
      const path = sku ? `/api/site-rules/${encodeURIComponent(site)}/${encodeURIComponent(sku)}` : `/api/rules/sites/${encodeURIComponent(site)}`;
      const response = await fetch(path, {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(current)});
      if(!response.ok) throw Error();
      setRules(await response.json());
      setDrafts(prev => {const next = {...prev}; delete next[draftKey]; return next;});
      await onSaved();
      message.success('规则已保存，库存建议已重新计算');
    } catch { message.error('保存失败，请检查天数或连接后重试'); }
    finally { setBusy(false); }
  }
  return <div className="rule-overrides">
    <div className="rule-title"><div><h3>站点与商品单独设置</h3><p>先选择站点，再按需选择该站点的商品。</p></div></div>
    <Alert type="info" showIcon message="SKU 留空时设置整个站点；选择 SKU 后只设置该站点的此商品。空白字段继承上一级。" />
    {Object.keys(rules.skus || {}).length > 0 && <Alert type="warning" showIcon style={{marginTop:12}} message="存在旧版跨站点 SKU 规则，仍会参与计算；商品详情可查看实际规则来源。" />}
    {error && <Alert type="error" message={error} style={{marginTop:12}}/>}
    <div className="rule-selectors">
      <label>选择站点<Select showSearch value={site} onChange={(value:string) => {setSite(value);setSku(undefined)}} optionFilterProp="label" placeholder="选择站点" options={sites} /></label>
      <label>选择 SKU（可留空）<Select showSearch allowClear disabled={!site} value={sku} onChange={setSku} optionFilterProp="label" placeholder="留空表示整个站点" options={skus} /></label>
    </div>
    {site && <><div className="hint">当前设置对象：{site}{sku ? ` / ${sku}` : ' / 整个站点'}</div><div className="paramgrid rule-grid">{fields.map(([key,label]) => <label key={key}>{label}<InputNumber aria-label={`${sku ? '站点商品' : '站点'}${label}`} min={key === 'target_days'||key === 'horizon' ? 1 : 0} max={key === 'horizon' ? 730 : 365} precision={0} value={current[key] ?? null} placeholder="继承上级" onChange={v => edit(key,v)} addonAfter="天" style={{width:'100%',marginTop:8}}/></label>)}</div>
      <div className="rule-actions"><span>清空已设置的值并保存可恢复继承。</span><Button type="primary" loading={busy} onClick={save}>保存当前规则</Button></div></>}
  </div>;
}
