import { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { LayoutDashboard, FolderPlus, FileText, Sparkles, Library, GitBranch, SearchCheck, BarChart3, Settings } from 'lucide-react'
import { api, Select, Chart } from './ui'
import { Requirements, Repository, Trace } from './pages'
import './index.css'

const NAV = [['Dashboard', LayoutDashboard], ['New Project', FolderPlus], ['Requirements', FileText], ['Generate Test Cases', Sparkles], ['Test Case Repository', Library], ['Requirement Traceability', GitBranch], ['Gap Analysis', SearchCheck], ['Reports', BarChart3], ['Settings', Settings]]
const TYPES = ['All', 'Positive', 'Negative', 'Boundary', 'Validation', 'Functional', 'Security', 'Error Handling']

function App() {
  const [page, setPage] = useState('Dashboard'), [projects, setProjects] = useState([]), [pid, setPid] = useState('')
  const [d, setD] = useState({ stats: null, reqs: [], cases: [], gaps: [], trace: [] }), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false)
  const [form, setForm] = useState({ name: '', description: '', text: '', type: 'All', priority: 'High' })
  const set = k => v => setForm(f => ({ ...f, [k]: v?.target ? v.target.value : v }))

  async function load(id = pid) {
    const ps = await api('/projects'); setProjects(ps)
    const p = ps.find(x => x.id == id)?.id ?? ps[0]?.id ?? ''; setPid(p)
    const q = p ? `?project_id=${p}` : ''
    const [stats, reqs, cases, gaps, trace] = await Promise.all(['dashboard', 'requirements', 'testcases', 'gaps', 'traceability'].map(x => api(`/${x}${q}`)))
    setD(p ? { stats, reqs, cases, gaps, trace } : { stats, reqs: [], cases: [], gaps: [], trace: [] })
  }
  useEffect(() => { load().catch(e => setMsg(e.message)) }, [])
  async function run(fn, done) {
    setBusy(true); setMsg('')
    try { const r = await fn(); await load(r?.newProject ?? pid); setMsg(typeof done === 'function' ? done(r) : done || '') }
    catch (e) { setMsg(e.message) }
    setBusy(false)
  }
  const s = d.stats, props = { ...d, pid, run, busy }
  const stats = s && <div className="grid grid-cols-2 lg:grid-cols-3 gap-4">
    {[['Total projects', s.projects], ['Total requirements', s.requirements], ['Generated test cases', s.cases], ['Requirement coverage', s.coverage + '%'], ['Missing test cases', s.missing], ['Critical test cases', s.critical]].map(([k, v]) =>
      <div key={k} className="glass"><div className="text-slate-400 text-sm">{k}</div><div className="text-3xl font-bold text-cyan-300">{v}</div></div>)}</div>
  const charts = s && <div className="grid md:grid-cols-2 gap-4"><Chart pie title="Requirement coverage" data={s.by_status} /><Chart title="Test cases by type" data={s.by_type} /><Chart title="Priority distribution" data={s.by_priority} /></div>

  return <div className="md:flex min-h-screen">
    <nav className="md:w-60 shrink-0 p-3 flex md:flex-col gap-1 overflow-x-auto border-r border-white/10">
      <div className="hidden md:block font-bold text-lg p-2 bg-gradient-to-r from-violet-400 to-cyan-300 bg-clip-text text-transparent">Testcase Generator</div>
      {NAV.map(([n, I]) => <button key={n} onClick={() => { setPage(n); setMsg('') }} className={`flex items-center gap-2 p-2 rounded-lg text-sm whitespace-nowrap cursor-pointer ${page === n ? 'bg-violet-600/40' : 'hover:bg-white/10'}`}><I size={17} />{n}</button>)}
    </nav>
    <main className="flex-1 min-w-0 p-5 space-y-4">
      <header className="flex flex-wrap gap-3 justify-between"><h1 className="text-2xl font-bold">{page}</h1>
        <div className="w-64"><Select label="Project" value={pid} onChange={v => run(async () => ({ newProject: v }))} options={projects} /></div></header>
      {(msg || busy) && <div role="status" className="glass border-cyan-400/40">{busy ? 'Working…' : msg}</div>}
      {page === 'Dashboard' && s && <>{stats}{charts}
        <div className="grid md:grid-cols-3 gap-4">
          <div className="glass"><h3 className="font-semibold">AI analysis summary</h3><p>{s.summary}</p></div>
          <div className="glass"><h3 className="font-semibold">Recent projects</h3>{s.recent.map(p => <p key={p.id}>{p.name}</p>)}</div>
          <div className="glass text-sm"><h3 className="font-semibold">Recent activities</h3>{s.activities.map(a => <p key={a.id}>{a.message}</p>)}</div>
        </div></>}
      {page === 'New Project' && <div className="glass space-y-3 max-w-xl">
        <input className="field" placeholder="Project name" value={form.name} onChange={set('name')} />
        <textarea className="field" placeholder="Description" value={form.description} onChange={set('description')} />
        <button className="btn" disabled={busy} onClick={() => run(async () => ({ newProject: (await api('/projects', 'POST', form)).id }), 'Project created')}>Create project</button>
        {pid && <button className="ml-3 text-red-300 cursor-pointer" onClick={() => confirm('Delete the selected project and all its data?') && run(() => api('/projects/' + pid, 'DELETE'), 'Project deleted')}>Delete selected project</button>}
      </div>}
      {page === 'Requirements' && <Requirements {...props} />}
      {page === 'Generate Test Cases' && <div className="glass space-y-3">
        <textarea className="field h-48" placeholder="Paste new requirements, one per line. Leave empty to generate for saved requirements." value={form.text} onChange={set('text')} />
        <div className="grid sm:grid-cols-2 gap-3"><Select label="Testing type" value={form.type} onChange={set('type')} options={TYPES} /><Select label="Priority" value={form.priority} onChange={set('priority')} options={['Critical', 'High', 'Medium', 'Low']} /></div>
        <button className="btn" disabled={busy || !pid} onClick={() => run(async () => { const r = await api('/generate', 'POST', { project_id: pid, text: form.text, test_type: form.type, priority: form.priority }); set('text')(''); return r }, r => `${r.created} test cases created (${r.engines.join(', ') || 'nothing missing'})`)}>Generate test cases</button>
      </div>}
      {page === 'Test Case Repository' && <Repository {...props} />}
      {page === 'Requirement Traceability' && <Trace {...props} />}
      {page === 'Gap Analysis' && (d.gaps.length ? d.gaps.map((g, i) => <div key={i} className="glass"><b className={{ Critical: 'text-red-400', High: 'text-orange-300', Medium: 'text-yellow-200', Low: 'text-emerald-300' }[g.severity]}>{g.severity}</b> {g.req_code}: {g.issue}<p className="text-sm text-slate-400">{g.recommendation}</p></div>) : <p>No gaps found.</p>)}
      {page === 'Reports' && <>{stats}{charts}<div className="flex gap-3">{['csv', 'xlsx', 'pdf'].map(f => <a key={f} className="btn" href={`/api/export/${f}${pid ? `?project_id=${pid}` : ''}`}>Download {f.toUpperCase()}</a>)}</div></>}
      {page === 'Settings' && <div className="glass">Generation engine: <b>{s?.engine}</b><p className="text-slate-400">To use an LLM, set LLM_API_URL, LLM_API_KEY and LLM_MODEL in backend/.env, then restart the backend.</p></div>}
    </main></div>
}
createRoot(document.getElementById('root')).render(<App />)
