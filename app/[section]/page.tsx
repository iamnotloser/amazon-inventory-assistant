import {notFound} from 'next/navigation';

const sections = ['shipments', 'agent', 'reminders', 'settings', 'access'] as const;
export function generateStaticParams() {return sections.map(section => ({section}));}
export default async function SectionPage({params}:{params:Promise<{section:string}>}) {
  const {section}=await params;
  if (!sections.includes(section as typeof sections[number])) notFound();
  return null;
}
