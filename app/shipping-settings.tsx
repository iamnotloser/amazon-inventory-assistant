'use client';
import {useEffect, useState} from 'react';
import {Alert, Button, InputNumber, Select, Table, message} from 'antd';

export type Channel = {id:string; name:string; sites:string[]; min_days:number; max_days:number};
export type ShippingOption = Channel & {earliest_available:string; latest_available:string; safety_early:string; safety_late:string; shortage_early:string; shortage_late:string};
export function shippingName(name:string) {
  if (name.includes('海运')) return '海运';
  if (name.includes('铁运')) return '铁运';
  if (name.includes('空运') || name.includes('空派')) return '空运';
  if (name.includes('卡航')) return '卡航';
  return name;
}

export default function ShippingSettings({onSaved}:{onSaved:()=>Promise<void>}) {
  const [channels,setChannels]=useState<Channel[]>([]),[loading,setLoading]=useState(false),[error,setError]=useState(''),[site,setSite]=useState<string>();
  useEffect(()=>{fetch('/api/channels').then(r=>{if(!r.ok)throw Error();return r.json()}).then(x=>setChannels(x.channels)).catch(()=>setError('渠道信息读取失败，请刷新重试。'))},[]);
  const countries=Array.from(new Set(channels.flatMap(c=>c.sites))).sort();
  const visibleChannels=site ? channels.filter(c=>c.sites.includes(site)) : [];
  function change(id:string,key:'min_days'|'max_days',value:number|null){if(value!==null)setChannels(prev=>prev.map(c=>c.id===id?{...c,[key]:value}:c))}
  async function save(){if(channels.some(c=>c.min_days>c.max_days)){message.error('最短天数不能大于最长天数');return}setLoading(true);try{const r=await fetch('/api/channels',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({channels})});if(!r.ok)throw Error();await onSaved();message.success('物流时效已保存')}catch{message.error('保存失败，请检查时效或连接')}finally{setLoading(false)}}
  return <div className="rule-overrides"><div className="panelhead"><div><h3>物流渠道时效</h3><p>选择国家后设置物流时效；天数不含上架，每个国家单独保存。</p></div><Button type="primary" onClick={save} loading={loading} disabled={!!error||!channels.length}>保存物流时效</Button></div>{error&&<Alert type="error" message={error}/>}<div style={{display:'flex',alignItems:'center',gap:12,marginBottom:16}}><span>国家 / 站点</span><Select aria-label="筛选物流渠道国家" value={site} onChange={setSite} style={{width:160}} placeholder="请选择国家" options={countries.map(country=>({value:country,label:country}))}/>{site&&<span style={{fontSize:12,color:'#81948c'}}>显示 {visibleChannels.length} 个物流方式</span>}</div><Table<Channel> size="small" rowKey="id" pagination={false} scroll={{x:500}} dataSource={visibleChannels} locale={{emptyText:site?'该国家暂无物流方式':'请先选择国家'}} columns={[{title:'物流方式',dataIndex:'name',render:(name:string)=>shippingName(name)},{title:'最短（天）',render:(_,c)=><InputNumber min={0} max={365} precision={0} value={c.min_days} onChange={v=>change(c.id,'min_days',v)} aria-label={`${c.name}最短时效`}/>},{title:'最长（天）',render:(_,c)=><InputNumber min={0} max={365} precision={0} value={c.max_days} onChange={v=>change(c.id,'max_days',v)} aria-label={`${c.name}最长时效`}/>}]} /></div>;
}
