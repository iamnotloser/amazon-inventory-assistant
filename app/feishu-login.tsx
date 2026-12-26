'use client';
import {useEffect,useState} from 'react';
import {Alert,Button,Tag} from 'antd';

export default function FeishuLogin(){
  const [role,setRole]=useState<string|null>(null);
  useEffect(()=>{fetch('/api/auth/me',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(x=>setRole(x?.role||null)).catch(()=>setRole(null))},[]);
  async function logout(){await fetch('/api/auth/logout',{method:'POST'});setRole(null)}
  return <div className="panel"><div className="panelhead"><div><h2>飞书登录联调</h2><p>验证你的飞书身份和企业信息</p></div><Tag color={role?'green':'orange'}>{role?'已登录':'待登录'}</Tag></div><Alert type="warning" showIcon message="当前只验证飞书身份，工作台接口尚未启用真实权限保护，请继续只使用模拟数据。"/><div className="ask">{role?<><span>已验证飞书身份（{role==='admin'?'管理员':'普通用户'}）</span><Button onClick={logout}>退出飞书登录</Button></>:<Button type="primary" href="/api/auth/login">使用飞书登录</Button>}</div></div>
}
