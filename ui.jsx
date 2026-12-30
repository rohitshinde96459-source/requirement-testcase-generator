import { ResponsiveContainer, PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, Tooltip, Legend } from 'recharts'
export const COLORS = ['#8b5cf6', '#22d3ee', '#3b82f6', '#f472b6', '#34d399', '#fbbf24', '#f87171']
export async function api(path, method = 'GET', body) {
  const form = body instanceof FormData
  const r = await fetch('/api' + path, { method, body: form ? body : body && JSON.stringify(body), headers: body && !form ? { 'Content-Type': 'application/json' } : {} })
  const j = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(typeof j.detail === 'string' ? j.detail : j.detail?.[0]?.msg || 'Cannot reach the server. Is the backend running?')
  return j
}
export const Select = ({ value, onChange, options, label }) => (
  <select className="field" aria-label={label} value={value} onChange={e => onChange(e.target.value)}>
    {options.map(o => <option key={o.id ?? o} value={o.id ?? o}>{o.name ?? o}</option>)}
  </select>)
export const Chart = ({ title, data, pie }) => (
  <div className="glass h-72"><h3 className="font-semibold">{title}</h3>
    <ResponsiveContainer width="100%" height="90%">
      {pie ? <PieChart><Pie data={data} dataKey="value" nameKey="name" innerRadius={50}>{data.map((d, i) => <Cell key={d.name} fill={COLORS[i % 7]} />)}</Pie><Tooltip /><Legend /></PieChart>
        : <BarChart data={data}><XAxis dataKey="name" fontSize={11} /><YAxis allowDecimals={false} width={30} /><Tooltip cursor={false} contentStyle={{ background: '#0d1330' }} /><Bar dataKey="value" fill="#8b5cf6" /></BarChart>}
    </ResponsiveContainer></div>)
