'use client';
import {useEffect,useState} from 'react';
import {Alert,Button,Input,Select,Table,Tag,message} from 'antd';

type Person={id:string;name:string;role:string};
type Item={shop:string;site:string;sku:string;name:string;available:number;result:{status:string;ship_qty:number|null;purchase_qty:number|null}};
const key=(x:Item)=>JSON.stringify([x.shop,x.site,x.sku]);
async function request(path:string,options?:RequestInit){const r=await fetch('/api/multi-demo'+path,{...options,headers:{'Content-Type':'application/json',...options?.headers},cache:'no-store'});const d=await r.json();if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'操作失败');return d}
export default function MultiDemo(){
 const [user,setUser]=useState<Person|null>(null),[items,setItems]=useState<Item[]>([]),[preview,setPreview]=useState(''),[people,setPeople]=useState<Person[]>([]),[all,setAll]=useState<Item[]>([]),[target,setTarget]=useState<string>(),[maps,setMaps]=useState<Record<string,{shop:string;site:string;sku:string}[]>>({}),[selection,setSelection]=useState<string[]>([]),[question,setQuestion]=useState('我的商品有哪些需要补货？'),[answer,setAnswer]=useState(''),[busy,setBusy]=useState(false);
 async function refresh(){const [me,stock,reminder]=await Promise.all([request('/me'),request('/items'),request('/reminder')]);setUser(me);setItems(stock.items);setPreview(reminder.text);if(me.role==='admin'){const a=await request('/assignments');setPeople(a.users);setAll(a.items);setMaps(a.assignments)}}
 useEffect(()=>{refresh().catch(()=>{})},[]);
 async function login(id:string){try{await request('/login',{method:'POST',body:JSON.stringify({user:id})});setTarget(undefined);setAnswer('');await refresh()}catch{message.error('模拟登录失败')}}
 async function logout(){await request('/logout',{method:'POST'});setUser(null);setItems([]);setPreview('');setPeople([]);setAll([]);setMaps({});setTarget(undefined);setSelection([]);setAnswer('')}
 async function save(){if(!target)return;try{await request('/assignments',{method:'PUT',body:JSON.stringify({user:target,keys:selection.map(s=>{const [shop,site,sku]=JSON.parse(s);return {shop,site,sku}})})});await refresh();message.success('模拟分配已保存')}catch{message.error('保存失败，请核对选择')}}
 async function ask(){setBusy(true);try{const d=await request('/agent',{method:'POST',body:JSON.stringify({question})});setAnswer(d.answer)}catch(e){setAnswer(e instanceof Error?e.message:'查询失败')}finally{setBusy(false)}}
 return <section className="panel" id="multi-demo"><div className="panelhead"><div><h2>多人权限演示</h2><p>模拟飞书身份和商品负责人分配</p></div><Tag color="orange">仅模拟</Tag></div><Alert type="warning" showIcon message="这是模拟登录，可自由切换身份，不是真实飞书认证。原工作台接口尚未受此演示保护，不能用于真实多人数据。"/>
 <div className="ask"><span>模拟身份：</span><Button onClick={()=>login('admin')}>管理员</Button><Button onClick={()=>login('alice')}>运营小林</Button><Button onClick={()=>login('bob')}>运营小陈</Button>{user&&<Button onClick={logout}>退出模拟</Button>}</div>
 {user&&<><h3>当前身份：{user.name}</h3><p className="muted">{user.role==='admin'?'可查看并分配全部模拟商品':'仅显示分配给你的模拟商品'}</p><Table<Item> size="small" rowKey={key} pagination={false} dataSource={items} columns={[{title:'SKU',dataIndex:'sku'},{title:'商品',dataIndex:'name'},{title:'站点',dataIndex:'site'},{title:'可售',dataIndex:'available'},{title:'状态',render:(_,x)=>x.result.status}]}/><h3>个人提醒预览</h3><div className="answer">{preview}</div><h3>权限范围内的 AI 查询</h3><div className="ask"><Input value={question} onChange={e=>setQuestion(e.target.value)} placeholder="查询我负责的商品"/><Button onClick={ask} loading={busy}>查询</Button></div>{answer&&<div className="answer">{answer}</div>}
 {user.role==='admin'&&<><h3>模拟负责人分配</h3><p className="muted">将商品按店铺、站点和 SKU 分配给模拟员工。</p><div className="ask"><Select placeholder="选择员工" value={target} style={{width:160}} onChange={id=>{setTarget(id);setSelection((maps[id]||[]).map(x=>JSON.stringify([x.shop,x.site,x.sku])))}} options={people.map(x=>({value:x.id,label:x.name}))}/><Select mode="multiple" placeholder="选择负责商品" value={selection} disabled={!target} style={{flex:1}} onChange={setSelection} options={all.map(x=>({value:key(x),label:`${x.site} / ${x.sku} / ${x.name}`}))}/><Button type="primary" disabled={!target} onClick={save}>保存分配</Button></div></>}
 </>}
 </section>
}
