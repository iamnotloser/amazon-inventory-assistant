'use client';

import {useMemo, useState} from 'react';
import {Button, Checkbox, Popover, Table, Tag, Tooltip} from 'antd';
import type {Row, Shipment} from './workspace';

type Plan = {key:string; product:Row; shipment:Shipment};
type PlanFilter = 'all'|'confirmed'|'planned'|'missing';
const format = (n:number|null|undefined) => n == null ? '待确认' : n.toLocaleString('zh-CN');
const sameShipment = (a:Shipment,b:Shipment) => a.quantity===b.quantity && a.status===b.status && a.available_date===b.available_date;
const productKey = (row:Row) => row.sku;

function FilterHeader({label,active,children}:{label:string;active:boolean;children:React.ReactNode}) {
  return <span className="shipment-filter-header"><span>{label}</span><Popover trigger="click" placement="bottomLeft" content={<div className="shipment-filter-menu">{children}</div>}><button type="button" className={`shipment-filter-trigger ${active?'active':''}`} aria-label={`筛选${label}`} title={`筛选${label}`}><svg aria-hidden="true" viewBox="0 0 16 16" fill="none"><path d="M2 3h12L9.3 8.2v3.5L6.7 13V8.2L2 3Z" stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round"/></svg></button></Popover></span>;
}

function FilterOptions({label,value,options,onChange}:{label:string;value:string[]|null;options:{value:string;label:string}[];onChange:(value:string[]|null)=>void}) {
  const selected=value ?? options.map(x=>x.value);
  return <><strong className="shipment-filter-title">筛选{label}</strong><Checkbox checked={value===null} indeterminate={value!==null && value.length>0} onChange={e=>onChange(e.target.checked?null:[])}>全选</Checkbox><Checkbox.Group aria-label={`筛选${label}`} className="shipment-filter-options" value={selected} onChange={values=>{const next=values.map(String);onChange(next.length===options.length?null:next)}} options={options}/></>;
}

function ProductOptions({value,options,onChange}:{value:string[]|null;options:{value:string;sku:string}[];onChange:(value:string[]|null)=>void}) {
  function toggle(key:string) {
    if (value===null) {onChange([key]);return;}
    const next=value.includes(key)?value.filter(x=>x!==key):[...value,key];
    onChange(next.length===0 || next.length===options.length ? null : next);
  }
  return <div className="product-filter-menu"><strong className="shipment-filter-title">选择 SKU</strong><p>点击 SKU 标签，可选择多个。</p><button type="button" className={`product-filter-all ${value===null?'active':''}`} aria-pressed={value===null} onClick={()=>onChange(null)}>全部商品</button><div className="product-filter-options" aria-label="SKU 筛选标签">{options.map(item=><button type="button" key={item.value} className={`product-filter-tag ${value?.includes(item.value)?'active':''}`} aria-pressed={!!value?.includes(item.value)} onClick={()=>toggle(item.value)}>{item.sku}</button>)}{options.length===0&&<span className="product-filter-empty">暂无可筛选的 SKU</span>}</div></div>;
}

export default function ShipmentBoard({rows,onOpen}:{rows:Row[];onOpen:(row:Row)=>void}) {
  const [shop,setShop] = useState<string[]|null>(null);
  const [site,setSite] = useState<string[]|null>(null);
  const [status,setStatus] = useState<string[]|null>(null);
  const [method,setMethod] = useState<string[]|null>(null);
  const [products,setProducts] = useState<string[]|null>(null);
  const plans = useMemo(() => rows.flatMap(product => product.shipments.map((shipment,index) => ({key:JSON.stringify([product.shop,product.site,product.sku,index]),product,shipment}))),[rows]);
  const productOptions = useMemo(() => [...new Map(plans.map(({product})=>[productKey(product),{value:productKey(product),sku:product.sku}])).values()].sort((a,b)=>a.sku.localeCompare(b.sku)),[plans]);
  const shops = useMemo(() => [...new Set(rows.map(x=>x.shop))].sort(),[rows]);
  const sites = useMemo(() => [...new Set(rows.filter(x=>shop===null||shop.includes(x.shop)).map(x=>x.site))].sort(),[rows,shop]);
  const methods = useMemo(() => [...new Set(plans.map(x=>x.shipment.shipping_method || '__missing__'))].sort(),[plans]);
  const scoped = useMemo(() => plans.filter(({product,shipment}) => (shop===null||shop.includes(product.shop)) && (site===null||site.includes(product.site)) && (method===null||method.includes(shipment.shipping_method||'__missing__')) && (products===null||products.includes(productKey(product)))),[plans,shop,site,method,products]);
  const filtered = useMemo(() => scoped.filter(({shipment}) => status===null || status.some(value => value==='missing' ? !shipment.ship_date || !shipment.arrival_date : value==='other' ? !['confirmed','planned'].includes(shipment.status) : shipment.status===value)),[scoped,status]);
  const metrics:{key:PlanFilter;title:string;value:number;caption:string}[] = [
    {key:'all',title:'全部计划',value:scoped.length,caption:'按发货批次统计'},
    {key:'confirmed',title:'已确认',value:scoped.filter(x=>x.shipment.status==='confirmed').length,caption:'已确认的计划'},
    {key:'planned',title:'待处理',value:scoped.filter(x=>x.shipment.status==='planned').length,caption:'尚未确认的计划'},
    {key:'missing',title:'日期待确认',value:scoped.filter(x=>!x.shipment.ship_date||!x.shipment.arrival_date).length,caption:'缺少计划发货或预计到达日期'},
  ];
  const columns = [
    {title:<FilterHeader label="商品 / SKU" active={products!==null}><ProductOptions value={products} options={productOptions} onChange={setProducts}/></FilterHeader>,key:'product',render:(_:unknown,r:Plan)=><div><strong>{r.product.name}</strong><div className="muted code">{r.product.sku}</div></div>},
    {title:<FilterHeader label="店铺" active={shop!==null}><FilterOptions label="店铺" value={shop} options={shops.map(x=>({value:x,label:x}))} onChange={value=>{setShop(value);setSite(null)}}/></FilterHeader>,key:'shop',render:(_:unknown,r:Plan)=>r.product.shop},
    {title:<FilterHeader label="站点" active={site!==null}><FilterOptions label="站点" value={site} options={sites.map(x=>({value:x,label:x}))} onChange={setSite}/></FilterHeader>,key:'site',render:(_:unknown,r:Plan)=>r.product.site},
    {title:'计划数量',key:'quantity',render:(_:unknown,r:Plan)=><strong>{format(r.shipment.quantity)} 件</strong>},
    {title:'计划发货日期',key:'ship_date',render:(_:unknown,r:Plan)=>r.shipment.ship_date || '待确认',sorter:(a:Plan,b:Plan)=>(a.shipment.ship_date||'9999').localeCompare(b.shipment.ship_date||'9999')},
    {title:'预计到达日期',key:'arrival_date',render:(_:unknown,r:Plan)=>r.shipment.arrival_date || '待确认',sorter:(a:Plan,b:Plan)=>(a.shipment.arrival_date||'9999').localeCompare(b.shipment.arrival_date||'9999')},
    {title:<FilterHeader label="物流方式 / 时效" active={method!==null}><FilterOptions label="物流方式" value={method} options={methods.map(x=>({value:x,label:x==='__missing__'?'待确认':x}))} onChange={setMethod}/></FilterHeader>,key:'method',render:(_:unknown,r:Plan)=><div>{r.shipment.shipping_method || '待确认'}<div className="muted code">{r.shipment.transit_days!=null?`${r.shipment.transit_days} 天（预计）`:'时效待确认'}</div></div>},
    {title:'预计可售日期',key:'date',render:(_:unknown,r:Plan)=>r.shipment.available_date || '待确认',sorter:(a:Plan,b:Plan)=>(a.shipment.available_date||'9999').localeCompare(b.shipment.available_date||'9999')},
    {title:<FilterHeader label="计划状态" active={status!==null}><FilterOptions label="计划状态" value={status} options={[{value:'confirmed',label:'已确认'},{value:'planned',label:'待处理'},{value:'other',label:'其他状态'},...(status?.includes('missing')?[{value:'missing',label:'日期待确认（卡片筛选）'}]:[])]} onChange={setStatus}/></FilterHeader>,key:'status',render:(_:unknown,r:Plan)=>r.shipment.status==='confirmed'?<Tag color="green">已确认</Tag>:r.shipment.status==='planned'?<Tag color="orange">待处理</Tag>:<Tag>{r.shipment.status || '待确认'}</Tag>},
    {title:'库存推演',key:'counted',render:(_:unknown,r:Plan)=>{const counted=r.product.result.counted_shipments; const excluded=r.product.result.excluded_shipments; if(!counted||!excluded) return <Tag>待确认</Tag>; if(counted.some(x=>sameShipment(x,r.shipment))) return <Tag color="green">已计入</Tag>; return <Tooltip title="计划未确认、日期无效或已过期，或数量无效；请核对计划详情。"><Tag color="default">未计入 ⓘ</Tag></Tooltip>;}},
    {title:'',key:'action',render:(_:unknown,r:Plan)=><Button type="link" onClick={()=>onOpen(r.product)}>查看商品详情 →</Button>},
  ];
  return <section className="shipment-board">
    <div className="shipment-intro"><div><span className="shipment-kicker">SHIPMENT PLANNING</span><h2>发货批次与到货计划</h2><p>集中查看计划发货、预计到达、物流方式及预计可售时间。</p></div><span className="shipment-demo">模拟数据</span></div>
    <div className="shipment-metrics">{metrics.map(m=>{const selected=m.key==='all'?status===null:status?.length===1&&status[0]===m.key;return <button type="button" key={m.key} className={`shipment-metric ${selected?'selected':''}`} aria-pressed={!!selected} onClick={()=>setStatus(m.key==='all'?null:[m.key])}><span>{m.title}</span><strong>{m.value}<small> 批</small></strong><em>{m.caption}</em></button>})}</div>
    <div className="panel shipment-panel"><div className="panelhead"><div><h2>发货计划明细</h2><p>每一行代表一个发货计划批次；点击查看商品库存推演和物流时效。</p></div></div>
      <div className="shipment-list-meta" aria-live="polite">共 <strong>{filtered.length}</strong> 批计划 <span> · 点击表头筛选；到达后还需上架</span>{(shop!==null||site!==null||status!==null||method!==null||products!==null)&&<Button type="link" size="small" onClick={()=>{setShop(null);setSite(null);setStatus(null);setMethod(null);setProducts(null)}}>清除筛选</Button>}</div>
      <Table<Plan> columns={columns} dataSource={filtered} rowKey="key" scroll={{x:1500}} pagination={{pageSize:10,hideOnSinglePage:true,showSizeChanger:false}} locale={{emptyText:'当前条件下没有发货计划'}}/>
      <p className="shipment-note">示例中的发货日期、到达日期、物流方式和时效为模拟值：在原预计可售日期基础上假设 7 天上架，并按模拟运输天数推算；不是实际发货或物流商数据。未提供的字段显示待确认。</p>
    </div>
  </section>;
}
