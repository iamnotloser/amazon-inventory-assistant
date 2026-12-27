import type { Metadata } from 'next';
import { AntdRegistry } from '@ant-design/nextjs-registry';
import './style.css';
import './login.css';
import './workbench.css';
import './spaces.css';
import Workbench from './workspace';
export const metadata: Metadata = {title:'库存与补货决策',description:'模拟数据工作台'};
export default function Layout({children}:{children:React.ReactNode}) {return <html lang="zh-CN" suppressHydrationWarning><body><AntdRegistry><Workbench>{children}</Workbench></AntdRegistry></body></html>}
