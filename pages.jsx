import { useState } from 'react'
import { api, Select } from './ui'
const CATS = ['Functional', 'Non-functional']

export function Requirements({ reqs, pid, run, busy }) {
  const [f, setF] = useState({ text: '', category: CATS[0] })
  const save = () => run(async () => { await api(f.id ? `/requirements/${f.id}` : '/requirements', f.id ? 'PUT' : 'POST', { ...f, project_id: pid }); setF({ text: '', category: CATS[0] }) }, 'Requirement saved')
  const upload = e => { const body = new FormData(), el = e.target; body.append('file', el.files[0]); run(() => api(`/projects/${pid}/upload`, 'POST', body), r => `${r.length} requirements imported`).then(() => el.value = '') }
  return <>
    <div className="glass space-y-3">
      <textarea className="field" placeholder="The system shall…" value={f.text} onChange={e => setF({ ...f, text: e.target.value })} />
      <Select label="Category" value={f.category} onChange={category => setF({ ...f, category })} options={CATS} />
      <button className="btn" disabled={busy || !pid} onClick={save}>{f.id ? 'Save changes' : 'Add requirement'}</button>
      {f.id && <button className="ml-3 cursor-pointer" onClick={() => setF({ text: '', category: CATS[0] })}>Cancel</button>}
      <label className="block text-sm">Upload TXT, PDF or DOCX (one requirement per line) <input type="file" accept=".txt,.pdf,.docx" disabled={!pid} onChange={upload} /></label>
    </div>
    {reqs.map(r => <div key={r.id} className="glass"><b className="text-cyan-300">{r.code}</b> <span className="text-xs">{r.category}</span><p>{r.text}</p>
      <button className="mr-4 cursor-pointer text-violet-300" onClick={() => setF(r)}>Edit</button>
      <button className="cursor-pointer text-red-300" onClick={() => confirm(`Delete ${r.code} and its test cases?`) && run(() => api('/requirements/' + r.id, 'DELETE'), 'Requirement deleted')}>Delete</button></div>)}
  </>
}

function Case({ c, run }) {
  const [edit, setEdit] = useState(null)
  const patch = body => run(() => api('/testcases/' + c.id, 'PATCH', body), 'Test case updated')
  return <details className="glass"><summary className="cursor-pointer"><b className="text-cyan-300">{c.code}</b> {c.title} <span className="text-xs text-slate-400">{c.req_code}, {c.test_type}, {c.priority}, {c.status}</span></summary>
    <div className="mt-3 space-y-2 text-sm whitespace-pre-wrap">
      {['scenario', 'preconditions', 'title', 'steps', 'test_data', 'expected'].map(k => <div key={k}><b className="capitalize">{k.replace('_', ' ')}</b>
        {edit && !['scenario', 'preconditions'].includes(k) ? <textarea className="field" value={edit[k]} onChange={e => setEdit({ ...edit, [k]: e.target.value })} /> : <p>{c[k]}</p>}</div>)}
      <Select label="Execution status" value={c.status} onChange={status => patch({ status })} options={['Not Run', 'Passed', 'Failed', 'Blocked']} />
      <Select label="Priority" value={c.priority} onChange={priority => patch({ priority })} options={['Critical', 'High', 'Medium', 'Low']} />
      <button className="btn" onClick={() => { if (edit) { patch({ title: edit.title, steps: edit.steps, test_data: edit.test_data, expected: edit.expected }); setEdit(null) } else setEdit(c) }}>{edit ? 'Save changes' : 'Edit'}</button>
      <button className="ml-4 text-red-300 cursor-pointer" onClick={() => confirm(`Delete ${c.code}?`) && run(() => api('/testcases/' + c.id, 'DELETE'), 'Test case deleted')}>Delete</button>
    </div></details>
}

export function Repository({ cases, run, pid }) {
  const [q, setQ] = useState(''), [pr, setPr] = useState('All priorities'), [ty, setTy] = useState('All types')
  const shown = cases.filter(c => (pr.startsWith('All') || c.priority === pr) && (ty.startsWith('All') || c.test_type === ty) && `${c.code} ${c.req_code} ${c.title} ${c.scenario}`.toLowerCase().includes(q.toLowerCase()))
  return <>
    <div className="grid sm:grid-cols-3 gap-3"><input className="field" placeholder="Search test cases" value={q} onChange={e => setQ(e.target.value)} />
      <Select label="Priority filter" value={pr} onChange={setPr} options={['All priorities', 'Critical', 'High', 'Medium', 'Low']} />
      <Select label="Type filter" value={ty} onChange={setTy} options={['All types', ...new Set(cases.map(c => c.test_type))]} /></div>
    <div>Export all project test cases: {['csv', 'xlsx', 'pdf'].map(f => <a key={f} className="underline mr-3" href={`/api/export/${f}?project_id=${pid}`}>{f.toUpperCase()}</a>)}</div>
    {shown.length ? shown.map(c => <Case key={c.id} c={c} run={run} />) : <p>No matching test cases.</p>}
  </>
}

export function Trace({ trace, run }) {
  const [open, setOpen] = useState(null)
  return <>{trace.map(r => <div key={r.id} className="glass">
    <button className="w-full text-left cursor-pointer" onClick={() => setOpen(open === r.id ? null : r.id)}>
      <b className="text-cyan-300">{r.code}</b> {r.text} <b className={{ Covered: 'text-emerald-300', Partial: 'text-yellow-200', Uncovered: 'text-red-400' }[r.status]}>{r.status}</b>
      {r.cases.map(c => <div key={c.id} className="text-sm text-slate-400 pl-4">{c.code}: {c.scenario}</div>)}
    </button>
    {open === r.id && <div className="mt-2 space-y-2">{r.cases.map(c => <Case key={c.id} c={c} run={run} />)}</div>}
  </div>)}</>
}
