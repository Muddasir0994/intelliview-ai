import {useEffect,useRef,useState} from 'react'
import {Routes,Route,Link,NavLink,useNavigate,Navigate,useParams} from 'react-router-dom'
import {Brain,LayoutDashboard,User,FileText,ShieldCheck,MessageSquare,Mic,Video,ClipboardList,Sparkles,Briefcase,Users,GitCompare,Settings,Bell,LogOut,Play,Square,Send,Upload,Check,X,BarChart3,Search,Download,KanbanSquare,Timer,Volume2,ArrowRight,ArrowLeft,Filter,Trophy,Calendar,Mail,Target,Printer,RotateCcw} from 'lucide-react'

const api=async(path:string,opts:any={})=>{
  const token=localStorage.getItem('iv_token')
  const res=await fetch(path,{...opts,headers:{...(opts.body&&!(opts.body instanceof FormData)?{'Content-Type':'application/json'}:{}),...(token?{Authorization:`Bearer ${token}`}:{}),...(opts.headers||{})}})
  const data=await res.json().catch(()=>({}))
  if(!res.ok) throw new Error(data.detail||`Request failed (${res.status})`)
  return data
}
const post=(p:string,b:any={})=>api(p,{method:'POST',body:JSON.stringify(b)})
const put=(p:string,b:any)=>api(p,{method:'PUT',body:JSON.stringify(b)})
function useData(path:string,deps:any[]=[]){const[d,setD]=useState<any>(null);const[e,setE]=useState('');const[loading,setLoading]=useState(true)
  const load=()=>{setLoading(true);api(path).then((x:any)=>{setD(x);setE('')}).catch((x:any)=>setE(x.message)).finally(()=>setLoading(false))}
  useEffect(()=>{load()},deps);return[d,e,load,loading]}
const Err=({e}:{e:string})=>e?<div className="card" style={{borderColor:'#fecaca',color:'#b91c1c'}}>{e}</div>:null
const Loading=({d}:{d:any})=>d?null:<div className="grid md:grid-cols-3 gap-4"><div className="skeleton"/><div className="skeleton"/><div className="skeleton"/></div>
const Empty=({text}:{text:string})=><div className="card text-center text-slate-500 py-10">{text}</div>
function Stat({label,value,sub}:{label:string,value:any,sub?:string}){return <div className="card"><div className="text-sm text-slate-500 capitalize">{label}</div><div className="text-3xl font-bold mt-1">{value??'—'}</div>{sub&&<div className="text-xs text-slate-500 mt-1">{sub}</div>}</div>}
function statusBadge(s:string){const map:any={verified:'badge-green',hired:'badge-green',offer:'badge-green',completed:'badge-green',under_review:'badge-amber',screening:'badge-amber',interview:'badge-amber',assessment:'badge-amber',rejected:'badge-red',withdrawn:'badge-slate',applied:'badge-slate'}
  return <span className={`badge ${map[s]||''}`}>{(s||'').replaceAll('_',' ')}</span>}
function BarChart({data,title}:{data:any,title:string}){const entries=Object.entries(data||{}) as [string,number][]
  const max=Math.max(1,...entries.map(([,v])=>Number(v)||0))
  return <div className="card"><h2 className="font-bold mb-3">{title}</h2>
   {entries.length===0?<p className="text-sm text-slate-500">No data yet.</p>:entries.map(([k,v])=>
    <div key={k} className="mb-2"><div className="flex justify-between text-sm"><span className="capitalize">{k.replaceAll('_',' ')}</span><b>{v}</b></div>
    <div className="bar-track"><div className="bar-fill" style={{width:`${(Number(v)||0)/max*100}%`}}/></div></div>)}</div>}
function ProgressBar({value,label}:{value:number,label:string}){return <div><div className="flex justify-between text-sm mb-1"><span>{label}</span><b>{Math.round(value)}%</b></div>
  <div className="bar-track"><div className="bar-fill" style={{width:`${Math.min(100,Math.max(0,value))}%`}}/></div></div>}
async function downloadCsv(type:string){const token=localStorage.getItem('iv_token')
  const res=await fetch(`/api/reports/export.csv?type=${type}`,{headers:token?{Authorization:`Bearer ${token}`}:{}})
  if(!res.ok) throw new Error('Export failed')
  const blob=await res.blob();const url=URL.createObjectURL(blob);const a=document.createElement('a')
  a.href=url;a.download=`intelliview-${type}.csv`;a.click();URL.revokeObjectURL(url)}
async function downloadReport(sessionId:number){const token=localStorage.getItem('iv_token')
  const res=await fetch(`/api/interviews/${sessionId}/report.html`,{headers:token?{Authorization:`Bearer ${token}`}:{}})
  if(!res.ok) throw new Error('Report download failed')
  const blob=await res.blob();const url=URL.createObjectURL(blob);const a=document.createElement('a')
  a.href=url;a.download=`intelliview-report-${sessionId}.html`;a.click();URL.revokeObjectURL(url)}
function RecordingPlayer({name}:{name:string}){const[url,setUrl]=useState('');const[e,setE]=useState('')
  useEffect(()=>{let obj='';const token=localStorage.getItem('iv_token')
    fetch(`/api/recordings/${name}`,{headers:token?{Authorization:`Bearer ${token}`}:{}})
      .then(r=>{if(!r.ok)throw new Error('Recording could not be loaded');return r.blob()})
      .then(b=>{obj=URL.createObjectURL(b);setUrl(obj)}).catch((x:any)=>setE(x.message))
    return ()=>{if(obj)URL.revokeObjectURL(obj)}},[name])
  if(e)return <p className="text-xs text-red-600">{e}</p>
  if(!url)return <p className="text-xs text-slate-500">Loading recording…</p>
  return <video controls className="max-w-md w-full rounded-lg bg-black" src={url}/>}

function Landing(){const[jobs]=useData('/api/jobs');const[health]=useData('/api/health');const[q,setQ]=useState('')
  const shown=(jobs||[]).filter((j:any)=>(j.title+' '+j.description+' '+(j.required_skills||[]).join(' ')).toLowerCase().includes(q.toLowerCase()))
  return <div>
   <section className="hero"><div className="max-w-6xl mx-auto px-6 py-16 text-center">
    <div className="badge">AI recruitment & talent intelligence</div>
    <h1 className="text-5xl font-extrabold mt-4">Hire on evidence,<br/><span className="text-indigo-600">not just resumes.</span></h1>
    <p className="text-lg text-slate-600 mt-5 max-w-2xl mx-auto">IntelliView AI verifies candidate claims with an AI agent, evidence review, voice and video interviews, technical assessments and a living Career Twin — with human reviewers making every final decision.</p>
    <div className="flex gap-3 justify-center mt-8"><Link className="btn" to="/register">Get started <ArrowRight size={16}/></Link><Link className="btn2" to="/login">Login</Link></div>
    <p className="text-sm text-slate-500 mt-4">Backend: {health?`online · AI engine: ${health.ai.provider} · ${health.users} users · ${health.jobs} jobs`:'checking…'} · No facial, emotion or personality scoring. Ever.</p>
    <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-10 text-left">
      <Stat label="Open jobs" value={(jobs||[]).length}/><Stat label="Verification steps" value="5" sub="Resume, agent, evidence, interview, assessment"/>
      <Stat label="Auto-rejections" value="0" sub="Humans decide, always"/><Stat label="External AI APIs" value="0" sub="Built-in local engine"/>
    </div>
   </div></section>
   <section className="max-w-6xl mx-auto px-6 pb-6"><h2 className="text-2xl font-bold mb-4">How it works</h2>
    <div className="grid md:grid-cols-5 gap-4">{[['1. Upload resume','PDF, DOCX or TXT parsed into a structured profile you can correct.'],
     ['2. AI agent verifies','Resume-specific questions and follow-ups about your actual claims.'],
     ['3. Submit evidence','GitHub, portfolio and certificates reviewed by a human.'],
     ['4. Apply = AI video interview','Applying matches your resume with the job, generates questions plus a dynamic follow-up after every answer, and records your video answers for the recruiter.'],
     ['5. Career Twin grows','One living profile with gaps, roadmap and verified skills.']].map(([t,d])=>
     <div className="card" key={t}><h3 className="font-bold">{t}</h3><p className="text-slate-600 text-sm mt-1">{d}</p></div>)}</div></section>
   <section className="max-w-6xl mx-auto px-6 grid md:grid-cols-3 gap-4 py-6">
    {[['AI Candidate Agent','Resume-specific verification questions and follow-ups, stored per candidate.'],['Evidence Verification','GitHub, portfolio and certificates reviewed by humans. A link alone is never proof.'],['Voice & Video Interviews','Browser speech recognition, AI follow-ups, transcripts and consented recordings.'],['Technical Assessments','MCQ, short answer and coding tasks with explainable scoring and reviewer override.'],['Career Twin','One living profile updated by resume, evidence, interviews and assessments.'],['Explainable Matching','Skill, evidence, assessment and interview breakdown. No auto-rejection.']].map(([t,d])=>
     <div className="card" key={t}><Brain className="text-indigo-600"/><h3 className="font-bold mt-2">{t}</h3><p className="text-slate-600 text-sm mt-1">{d}</p></div>)}
   </section>
   <section className="max-w-6xl mx-auto px-6 grid md:grid-cols-3 gap-4 pb-6">
    {[['For candidates','Prove your skills once, see your gaps and roadmap, and apply with a verified profile.'],
      ['For recruiters','Pipeline board, candidate comparison, evidence review and reports with CSV export.'],
      ['For admins','Users, audit logs, platform settings and system health in one console.']].map(([t,d])=>
     <div className="card" key={t}><h3 className="font-bold">{t}</h3><p className="text-slate-600 text-sm mt-1">{d}</p></div>)}
   </section>
   <section className="max-w-6xl mx-auto px-6 pb-16"><div className="flex flex-wrap gap-3 justify-between items-center mb-4">
     <h2 className="text-2xl font-bold">Open jobs</h2>
     <div className="relative"><Search size={16} className="absolute left-3 top-3 text-slate-400"/>
       <input className="input pl-9" style={{width:280}} placeholder="Search jobs or skills…" value={q} onChange={e=>setQ(e.target.value)}/></div></div>
    {shown.length===0?<Empty text="No jobs match your search."/>:
    <div className="grid md:grid-cols-2 gap-4">{shown.map((j:any)=><div className="card" key={j.id}>
      <div className="flex justify-between"><h3 className="font-bold">{j.title}</h3><span className="badge">{j.location}</span></div>
      <p className="text-sm text-slate-500">{j.company_name} · {j.experience_level} · {j.applications} applications</p><p className="text-sm mt-2">{j.description}</p>
      <div className="flex gap-2 mt-3 flex-wrap">{(j.required_skills||[]).map((s:string)=><span className="badge" key={s}>{s}</span>)}</div>
      <Link className="btn mt-4" to="/register">Apply as candidate</Link>
    </div>)}</div>}</section></div>}

function Auth({mode}:{mode:string}){const nav=useNavigate();const[f,setF]=useState({email:'',password:'',full_name:'',role:'candidate'});const[e,setE]=useState('');const[busy,setBusy]=useState(false)
  const submit=async(ev:any)=>{ev.preventDefault();setBusy(true);try{const r=await post(mode==='login'?'/api/auth/login':'/api/auth/register',f)
    localStorage.setItem('iv_token',r.token);localStorage.setItem('iv_user',JSON.stringify(r.user));nav('/app')}catch(x:any){setE(x.message)}setBusy(false)}
  const demo=(email:string)=>setF({...f,email,password:'Demo@12345'})
  return <div className="max-w-md mx-auto px-6 py-16"><form className="card space-y-3" onSubmit={submit}>
    <h1 className="text-2xl font-bold">{mode==='login'?'Login':'Create account'}</h1><Err e={e}/>
    {mode!=='login'&&<><input className="input" placeholder="Full name" value={f.full_name} onChange={e=>setF({...f,full_name:e.target.value})} required/>
    <select className="input" value={f.role} onChange={e=>setF({...f,role:e.target.value})}><option value="candidate">Candidate</option><option value="recruiter">Recruiter</option></select></>}
    <input className="input" placeholder="Email" type="email" value={f.email} onChange={e=>setF({...f,email:e.target.value})} required/>
    <input className="input" placeholder="Password (min 8 characters)" type="password" value={f.password} onChange={e=>setF({...f,password:e.target.value})} required/>
    <button className="btn w-full justify-center" disabled={busy}>{busy?'Please wait…':mode==='login'?'Login':'Register'}</button>
    {mode==='login'&&<div className="text-sm text-slate-600 bg-slate-50 rounded-lg p-3 space-y-2">
      <p>Demo accounts (password <b>Demo@12345</b>). Tap to fill:</p>
      <div className="flex gap-2 flex-wrap">{['candidate','recruiter','admin'].map(r=>
        <button type="button" key={r} className="btn2" onClick={()=>demo(`${r}@intelliview.demo`)}>{r}</button>)}</div></div>}
  </form></div>}

function Shell(){const user=JSON.parse(localStorage.getItem('iv_user')||'null');const nav=useNavigate()
  const[notif]=useData('/api/notifications')
  if(!user) return <Navigate to="/login"/>
  const unread=(notif||[]).filter((n:any)=>!n.is_read).length
  const links:any[]=user.role==='candidate'?[
    ['/app','Dashboard',LayoutDashboard],['/app/profile','Profile & Resume',User],['/app/agent','AI Agent',MessageSquare],
    ['/app/evidence','Evidence Center',ShieldCheck],['/app/interview','Voice / Video Interview',Mic],
    ['/app/assessments','Assessments',ClipboardList],['/app/practice','Practice Interview',Target],['/app/twin','Career Twin',Sparkles],['/app/jobs','Jobs & Applications',Briefcase],['/app/scheduling','Interview Schedule',Calendar],
    ['/app/notifications','Notifications',Bell],['/app/settings','Settings',Settings]]
   :user.role==='recruiter'?[
    ['/app','Dashboard',LayoutDashboard],['/app/company','Company',Briefcase],['/app/recruiter-jobs','Jobs',Briefcase],
    ['/app/pipeline','Pipeline Board',KanbanSquare],['/app/candidates','Candidates',Users],['/app/ranking','Ranking',Trophy],
    ['/app/review','Evidence & Interview Review',ShieldCheck],['/app/reports','Reports & Export',BarChart3],['/app/analytics','Analytics',BarChart3],['/app/scheduling','Scheduling',Calendar],
    ['/app/notifications','Notifications',Bell],['/app/settings','Settings',Settings]]
   :[['/app','Admin Dashboard',LayoutDashboard],['/app/admin','Users, Settings & Audit',Settings],['/app/candidates','Candidates',Users],
     ['/app/pipeline','Pipeline Board',KanbanSquare],['/app/ranking','Ranking',Trophy],['/app/review','Reviews',ShieldCheck],['/app/reports','Reports & Export',BarChart3],['/app/analytics','Analytics',BarChart3],['/app/scheduling','Scheduling',Calendar],
     ['/app/notifications','Notifications',Bell],['/app/settings','Settings',Settings]]
  return <div className="flex min-h-screen">
   <aside className="w-64 shrink-0 bg-slate-900 text-white p-5 hidden md:flex md:flex-col sticky top-0 h-screen">
    <Link to="/" className="font-extrabold text-lg flex gap-2"><Brain className="text-indigo-400"/>IntelliView AI</Link>
    <div className="text-sm text-slate-400 mt-3">{user.full_name||user.email}<br/><span className="badge mt-1">{user.role}</span></div>
    <nav className="mt-6 space-y-1 flex-1 overflow-y-auto">{links.map(([to,label,Icon]:any)=>
      <NavLink key={to} to={to} end={to==='/app'} className={({isActive})=>`flex gap-2 items-center px-3 py-2 rounded-lg text-sm ${isActive?'bg-indigo-600':'hover:bg-slate-800'}`}>
        <Icon size={16}/>{label}{label==='Notifications'&&unread>0&&<span className="ml-auto badge badge-red">{unread}</span>}</NavLink>)}</nav>
    <button className="flex gap-2 items-center px-3 py-2 text-sm mt-6 text-slate-300 hover:text-white" onClick={()=>{localStorage.clear();nav('/')}}><LogOut size={16}/>Logout</button>
   </aside>
   <div className="flex-1 min-w-0">
    <div className="bg-white border-b px-6 py-3 flex justify-between items-center sticky top-0 z-10">
      <span className="font-semibold capitalize">{user.role} workspace</span>
      <span className="flex items-center gap-4 text-sm"><Link to="/app/notifications" className="relative"><Bell size={18}/>
        {unread>0&&<span className="absolute -top-2 -right-3 badge badge-red">{unread}</span>}</Link>
        <span className="text-slate-600 hidden sm:block">{user.full_name||user.email}</span></span>
    </div>
    <a href="#main" className="skip-link">Skip to main content</a><main id="main" className="p-4 sm:p-6 max-w-6xl mx-auto w-full">
     <nav aria-label="Workspace" className="md:hidden flex gap-2 overflow-x-auto pb-2 mb-4 mobile-nav">{links.map(([to,label]:any)=><NavLink key={to} to={to} className="badge shrink-0">{label}</NavLink>)}</nav>
     <Routes>
      <Route index element={<Dashboard/>}/><Route path="profile" element={<Profile/>}/><Route path="agent" element={<Agent/>}/>
      <Route path="evidence" element={<Evidence/>}/><Route path="interview" element={<Interview/>}/>
      <Route path="assessments" element={<Assessments/>}/><Route path="twin" element={<Twin/>}/>
      <Route path="jobs" element={<CandidateJobs/>}/><Route path="notifications" element={<Notifications/>}/>
      <Route path="company" element={<Company/>}/><Route path="recruiter-jobs" element={<RecruiterJobs/>}/>
      <Route path="pipeline" element={<Pipeline/>}/><Route path="reports" element={<Reports/>}/><Route path="ranking" element={<Ranking/>}/><Route path="analytics" element={<Analytics/>}/><Route path="scheduling" element={<Scheduling/>}/><Route path="practice" element={<Practice/>}/>
      <Route path="candidates" element={<Candidates/>}/><Route path="candidates/:id" element={<CandidateDetail/>}/>
      <Route path="review" element={<Review/>}/><Route path="admin" element={<Admin/>}/><Route path="settings" element={<SettingsPage/>}/>
      <Route path="*" element={<Empty text="Page not found."/>}/>
     </Routes></main></div></div>}

function Dashboard(){const[d,e]=useData('/api/dashboard');const user=JSON.parse(localStorage.getItem('iv_user')||'{}')
  const skip=['role','ai','pipeline','recent_applications','profile_completeness']
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Welcome{user.full_name?`, ${user.full_name}`:''}</h1><Err e={e}/><Loading d={d}/>
  {d&&<><div className="grid md:grid-cols-3 gap-4">{Object.entries(d).filter(([k])=>!skip.includes(k)).map(([k,v]:any)=>
    <Stat key={k} label={k.replaceAll('_',' ')} value={typeof v==='object'?JSON.stringify(v):v}/>)}</div>
  {d.profile_completeness!==undefined&&<div className="card"><ProgressBar value={d.profile_completeness} label="Profile completeness"/>
    <p className="text-sm text-slate-500 mt-2">Complete your resume, evidence, interview and assessment to reach 100%.</p></div>}
  {d.pipeline&&<BarChart data={d.pipeline} title="Hiring pipeline"/>}
  {d.recent_applications&&<div className="card"><h2 className="font-bold mb-2">Recent applications</h2>
    {d.recent_applications.length===0?<p className="text-sm text-slate-500">No applications yet.</p>:
    <table><thead><tr><th>{d.role==='candidate'?'Job':'Candidate'}</th>{d.role!=='candidate'&&<th>Job</th>}<th>Status</th><th>Match</th></tr></thead>
    <tbody>{d.recent_applications.map((a:any,i:number)=><tr key={i}><td>{d.role==='candidate'?a.job_title:a.candidate_name}</td>
      {d.role!=='candidate'&&<td>{a.job_title}</td>}<td>{statusBadge(a.status)}</td><td>{a.match_score}</td></tr>)}</tbody></table>}</div>}
  {d.ai&&<div className="card">AI engine: <b>{d.ai.provider}</b> — {d.ai.note}</div>}</>}</div>}

function Profile(){const[d,e,load]=useData('/api/profile');const[msg,setMsg]=useState('');const[ex,setEx]=useState<any>(null);const[busy,setBusy]=useState(false)
  useEffect(()=>{if(d?.extracted)setEx(d.extracted)},[d])
  const upload=async(ev:any)=>{const file=ev.target.files[0];if(!file)return;setBusy(true);const fd=new FormData();fd.append('file',file)
    try{const r=await api('/api/resumes/upload',{method:'POST',body:fd});setEx(r.extracted);setMsg('Resume parsed. Review and correct below.');load()}catch(x:any){setMsg(x.message)}setBusy(false)}
  const save=async()=>{try{await put('/api/resumes/extracted',{data:ex});setMsg('Profile corrected and Career Twin updated.')}catch(x:any){setMsg(x.message)}}
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Profile & Resume</h1><Err e={e}/>{msg&&<div className="card">{msg}</div>}
   <div className="card"><h2 className="font-bold flex gap-2"><Upload size={18}/>Upload resume (PDF, DOCX or TXT, max 10 MB)</h2>
    <input type="file" accept=".pdf,.docx,.txt" className="mt-3" onChange={upload} disabled={busy}/>{busy&&<p className="text-sm mt-2">Parsing…</p>}</div>
   {ex&&<div className="card space-y-3"><h2 className="font-bold">Extracted data — review & correct</h2>
    <div className="grid md:grid-cols-2 gap-3">
     {['name','email','phone'].map(k=><label key={k} className="text-sm capitalize">{k}<input className="input" value={ex[k]||''} onChange={e=>setEx({...ex,[k]:e.target.value})}/></label>)}
     <label className="text-sm">Skills (comma separated)<input className="input" value={(ex.skills||[]).join(', ')} onChange={e=>setEx({...ex,skills:e.target.value.split(',').map((s:string)=>s.trim()).filter(Boolean)})}/></label>
    </div>
    <label className="text-sm block">Summary<textarea className="input" rows={3} value={ex.summary||''} onChange={e=>setEx({...ex,summary:e.target.value})}/></label>
    {[['education','Education'],['experience','Experience']].map(([k,label])=>
      <label key={k} className="text-sm block">{label} (one per line)<textarea className="input" rows={3} value={(ex[k]||[]).join('\n')} onChange={e=>setEx({...ex,[k]:e.target.value.split('\n').filter(Boolean)})}/></label>)}
    <div className="text-sm text-slate-600">Projects: {(ex.projects||[]).map((p:any)=>p.name||p).join(' · ')||'none'}<br/>Certifications: {(ex.certifications||[]).map((c:any)=>c.name||c).join(' · ')||'none'}<br/>{ex.parser}</div>
    <button className="btn" onClick={save}>Save corrections</button></div>}</div>}

function Agent(){const[conv,setConv]=useState<any>(null);const[msgs,setMsgs]=useState<any[]>([]);const[input,setInput]=useState('');const[e,setE]=useState('');const[busy,setBusy]=useState(false)
  const start=async()=>{try{const r=await post('/api/agent/start');setConv(r.conversation_id);setMsgs(r.messages)}catch(x:any){setE(x.message)}}
  const send=async()=>{if(!input.trim())return;setBusy(true);setMsgs(m=>[...m,{sender:'candidate',content:input}]);const text=input;setInput('')
    try{const r=await post(`/api/agent/${conv}/message`,{content:text});setMsgs(m=>[...m,{sender:'ai',content:r.reply,meta:r.meta,score:r.answer_evaluation?.score}])}catch(x:any){setE(x.message)}setBusy(false)}
  return <div className="space-y-4"><h1 className="text-2xl font-bold">AI Candidate Agent</h1><Err e={e}/>
   <p className="text-slate-600 text-sm">Questions are generated from your actual resume claims, skills, projects and certifications. Answers and analysis are stored; evidence requests go to the Evidence Center.</p>
   {!conv?<button className="btn" onClick={start}><Play size={16}/>Start verification conversation</button>:
   <div className="card space-y-3">{msgs.map((m,i)=><div key={i} className={m.sender==='ai'?'bg-indigo-50 rounded-xl p-3':'bg-slate-100 rounded-xl p-3 ml-10'}>
     <b>{m.sender==='ai'?'IntelliView AI':'You'}:</b> {m.content}
     {m.score!==undefined&&<span className="badge ml-2">answer score {m.score}/100</span>}
     {m.meta?.evidence_request&&<div className="mt-2"><Link className="btn2" to="/app/evidence">Submit evidence</Link></div>}</div>)}
    <div className="flex gap-2"><input className="input" value={input} onChange={e=>setInput(e.target.value)} placeholder="Type your answer with specifics and links…" onKeyDown={e=>e.key==='Enter'&&send()}/>
    <button className="btn" disabled={busy} onClick={send}><Send size={16}/>{busy?'…':'Send'}</button></div></div>}</div>}

function Evidence(){const[d,e,load]=useData('/api/evidence');const[f,setF]=useState({claim:'',evidence_type:'github',source_url:'',consent:false});const[msg,setMsg]=useState('')
  const submit=async(ev:any)=>{ev.preventDefault();try{await post('/api/evidence',f);setMsg('Evidence submitted for human review. A URL alone is not proof.');load()}catch(x:any){setMsg(x.message)}}
  const upload=async(ev:any)=>{const file=ev.target.files[0];if(!file||!f.claim)return setMsg('Write the claim first, then choose a file.')
    const fd=new FormData();fd.append('file',file);try{await api(`/api/evidence/upload?claim=${encodeURIComponent(f.claim)}`,{method:'POST',body:fd});setMsg('File evidence submitted for review.');load()}catch(x:any){setMsg(x.message)}}
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Evidence Verification Center</h1><Err e={e}/>{msg&&<div className="card">{msg}</div>}
   <form className="card space-y-3" onSubmit={submit}>
    <input className="input" placeholder="Claim to verify, e.g. React skill from Portfolio App" value={f.claim} onChange={e=>setF({...f,claim:e.target.value})} required/>
    <div className="grid md:grid-cols-2 gap-3"><select className="input" value={f.evidence_type} onChange={e=>setF({...f,evidence_type:e.target.value})}>
      {['github','linkedin','portfolio','project','certificate','screenshot','work_sample','url'].map(t=><option key={t}>{t}</option>)}</select>
    <input className="input" placeholder="https:// evidence URL" value={f.source_url} onChange={e=>setF({...f,source_url:e.target.value})}/></div>
    <label className="flex gap-2 text-sm"><input type="checkbox" checked={f.consent} onChange={e=>setF({...f,consent:e.target.checked})}/>
      I consent to IntelliView processing this evidence for verification.</label>
    <div className="flex gap-3 items-center"><button className="btn">Submit evidence</button>
      <label className="btn2 cursor-pointer">Upload file<input type="file" className="hidden" onChange={upload}/></label></div></form>
   {(d||[]).length===0&&d?<Empty text="No evidence submitted yet. Submit your first claim above."/>:
   <div className="space-y-3">{(d||[]).map((x:any)=><div className="card" key={x.id}>
     <div className="flex justify-between"><b>{x.claim}</b>{statusBadge(x.status)}</div>
     <p className="text-sm text-slate-600">{x.evidence_type} · {x.source_url||x.file_ref} · confidence {x.confidence}%</p>
     <div className="mt-2"><ProgressBar value={x.confidence} label="Confidence"/></div>
     <p className="text-sm mt-2">{x.ai_analysis}</p><ul className="text-sm text-slate-500 list-disc ml-5">{(x.observations||[]).map((o:string)=><li key={o}>{o}</li>)}</ul>
   </div>)}</div>}</div>}

function Interview(){const[mode,setMode]=useState('video');const[type,setType]=useState('technical');const[consent,setConsent]=useState(false)
  const[sess,setSess]=useState<any>(null);const[q,setQ]=useState<any>(null);const[answer,setAnswer]=useState('');const[msg,setMsg]=useState('')
  const[listening,setListening]=useState(false);const[recording,setRecording]=useState(false);const[done,setDone]=useState<any>(null)
  const[answered,setAnswered]=useState(0);const[total,setTotal]=useState(0);const[seconds,setSeconds]=useState(0)
  const[transcript,setTranscript]=useState<any[]>([]);const[recFile,setRecFile]=useState('')
  const videoRef=useRef<any>(null);const streamRef=useRef<any>(null);const recorderRef=useRef<any>(null);const chunksRef=useRef<any[]>([])
  useEffect(()=>{if(!sess||done)return;const t=setInterval(()=>setSeconds(s=>s+1),1000);return ()=>clearInterval(t)},[sess,done])
  const clock=`${String(Math.floor(seconds/60)).padStart(2,'0')}:${String(seconds%60).padStart(2,'0')}`
  const speak=(text:string)=>{try{const u=new SpeechSynthesisUtterance(text);speechSynthesis.cancel();speechSynthesis.speak(u)}catch{}}
  const start=async()=>{try{
      if(mode==='video'||mode==='voice'){
        try{const stream=await navigator.mediaDevices.getUserMedia({audio:true,video:mode==='video'});streamRef.current=stream
          if(videoRef.current)videoRef.current.srcObject=stream}catch{setMsg('Microphone/camera permission denied or unavailable. You can still type answers.')}
      }
      const r=await post('/api/interviews/start',{mode,interview_type:type,consent});setSess(r);setQ(r.questions[0]);setTotal(r.questions.length);setSeconds(0);speak(r.questions[0].question);setMsg(r.note)
    }catch(x:any){setMsg(x.message)}}
  const listen=()=>{const SR=(window as any).SpeechRecognition||(window as any).webkitSpeechRecognition
    if(!SR){setMsg('Speech recognition is not supported in this browser. Please type your answer.');return}
    const rec=new SR();rec.lang='en-US';rec.interimResults=false;setListening(true)
    rec.onresult=(e:any)=>{setAnswer(a=>a+' '+e.results[0][0].transcript)};rec.onend=()=>setListening(false);rec.onerror=()=>{setListening(false);setMsg('Speech recognition failed. Please type your answer.')};rec.start()}
  const startRec=()=>{if(!streamRef.current){setMsg('No camera/microphone stream. Allow permission and restart.');return}
    chunksRef.current=[];const rec=new MediaRecorder(streamRef.current);recorderRef.current=rec
    rec.ondataavailable=(e:any)=>chunksRef.current.push(e.data)
    rec.onstop=async()=>{const blob=new Blob(chunksRef.current,{type:rec.mimeType});const fd=new FormData()
      fd.append('file',blob,'interview.webm')
      try{const r=await api(`/api/interviews/${sess.session_id}/recording`,{method:'POST',body:fd});setRecFile(r.file_ref);setMsg('Recording uploaded. Playback below.')}catch(x:any){setMsg(x.message)}}
    rec.start();setRecording(true)}
  const stopRec=()=>{recorderRef.current?.stop();setRecording(false)}
  const submit=async()=>{try{const r=await post(`/api/interviews/${sess.session_id}/answer`,{answer})
      setTranscript(t=>[...t,{q:q.question,a:answer,score:r.evaluation.score}]);setAnswer('');setAnswered(r.answered);setTotal(r.total)
      setMsg(`Answer score ${r.evaluation.score}/100. ${r.follow_up||''}`)
      if(r.next_question){setQ(r.next_question);speak(r.next_question.question)}else{setQ(null);setMsg('All questions answered. Complete the interview below.')}
    }catch(x:any){setMsg(x.message)}}
  const complete=async()=>{try{const r=await post(`/api/interviews/${sess.session_id}/complete`);setDone(r);setMsg(r.summary)
      streamRef.current?.getTracks().forEach((t:any)=>t.stop())}catch(x:any){setMsg(x.message)}}
  return <div className="space-y-4"><h1 className="text-2xl font-bold">AI Voice / Video Interview</h1>{msg&&<div className="card">{msg}</div>}
   {!sess?<div className="card space-y-3">
     <div className="grid md:grid-cols-2 gap-3">
      <select className="input" value={mode} onChange={e=>setMode(e.target.value)}><option value="voice">Voice interview</option><option value="video">Video interview</option><option value="text">Text interview</option></select>
      <select className="input" value={type} onChange={e=>setType(e.target.value)}><option value="technical">Technical</option><option value="behavioral">Behavioral</option><option value="experience">Experience-based</option></select></div>
     <div className="bg-slate-50 rounded-xl p-4 text-sm space-y-1">
       <p><b>Before you start:</b> questions are based on your profile and the role. You can speak or type every answer.</p>
       <p>Recording is optional and only with your consent. Recordings are stored for recruiter review with a 90-day retention setting.</p>
       <p>No facial, emotion, personality or honesty scoring is performed. Only your answer content is evaluated.</p></div>
     <label className="flex gap-2 text-sm"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>
       I consent to microphone/camera use, transcription and recording storage for recruiter review.</label>
     <button className="btn" onClick={start}><Play size={16}/>Start interview</button></div>
   :<div className="card space-y-3">
     <div className="flex justify-between items-center"><span className="badge">{mode} · {type}</span>
       <span className="flex items-center gap-1 text-sm font-semibold"><Timer size={16}/>{clock}</span></div>
     <ProgressBar value={total?answered/total*100:0} label={`Question ${Math.min(answered+1,total)} of ${total}`}/>
     {mode==='video'&&<video ref={videoRef} autoPlay muted playsInline className="w-full max-w-xl rounded-xl bg-black"/>}
     {done?<div className="bg-green-50 rounded-xl p-4"><b>Interview complete.</b><p className="text-sm mt-1">{done.summary}</p>
       <p className="text-sm">Average content score: <b>{done.evaluation.average_score}/100</b> · {done.evaluation.method}</p></div>
     :q?<><div className="bg-indigo-50 rounded-xl p-4"><b>Interviewer:</b> {q.question}
       <button className="btn2 ml-3" onClick={()=>speak(q.question)}><Volume2 size={16}/>Hear question</button></div>
       <textarea className="input" rows={5} value={answer} onChange={e=>setAnswer(e.target.value)} placeholder="Speak or type your answer…"/>
       <div className="flex gap-2 flex-wrap">
        <button className="btn2" onClick={listen}><Mic size={16}/>{listening?'Listening…':'Speak answer'}</button>
        {!recording?<button className="btn2" onClick={startRec}><Video size={16}/>Start recording</button>
                   :<button className="btn2" onClick={stopRec}><Square size={16}/>Stop & upload recording</button>}
        <button className="btn" disabled={!answer.trim()} onClick={submit}>Submit answer</button></div></>
      :<button className="btn" onClick={complete}>Complete interview & evaluate</button>}
     {recFile&&<div><h3 className="font-bold mb-2">Your recording</h3><RecordingPlayer name={recFile}/></div>}
     {transcript.length>0&&<div><h3 className="font-bold mb-2">Live transcript</h3>
       {transcript.map((t,i)=><div key={i} className="border-t py-2 text-sm"><p><b>Interviewer:</b> {t.q}</p>
         <p><b>You:</b> {t.a} <span className="badge">{t.score}/100</span></p></div>)}</div>}
   </div>}</div>}

function Assessments(){const[d,e]=useData('/api/assessments');const[answers,setAnswers]=useState<any>({});const[msg,setMsg]=useState('');const[result,setResult]=useState<any>(null)
  const submit=async(a:any)=>{try{const r=await post(`/api/assessments/${a.id}/submit`,{answers});setResult(r);setMsg(`Score ${r.score}/${r.max_score}. ${r.detail.method}`)}catch(x:any){setMsg(x.message)}}
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Technical Assessments</h1><Err e={e}/>{msg&&<div className="card">{msg}</div>}
   {result&&<div className="card"><h2 className="font-bold">Your result: {result.score}/{result.max_score}</h2>
     <div className="mt-2"><ProgressBar value={result.max_score?result.score/result.max_score*100:0} label="Score"/></div>
     {result.detail.items.map((it:any)=><p key={it.question_id} className="text-sm border-t py-2">{it.skill}: <b>{it.points}/{it.max_points}</b> — {it.explanation}</p>)}</div>}
   {(d||[]).length===0&&d?<Empty text="No assessments published yet."/>:(d||[]).map((a:any)=><div className="card space-y-4" key={a.id}>
    <div><h2 className="font-bold">{a.title}</h2><p className="text-sm text-slate-600">{a.description}</p>
    <p className="text-xs text-slate-500">{a.questions.length} questions · {a.questions.reduce((n:number,q:any)=>n+q.points,0)} points</p></div>
    {a.questions.map((q:any)=><div key={q.id}><p className="font-medium">{q.question} <span className="badge">{q.qtype} · {q.skill} · {q.points} pts</span></p>
      {q.qtype==='mcq'?q.options.map((o:string)=><label key={o} className="flex gap-2 text-sm mt-1">
        <input type="radio" name={'q'+q.id} checked={answers[q.id]===o} onChange={()=>setAnswers({...answers,[q.id]:o})}/>{o}</label>)
      :<textarea className="input mt-2" rows={q.qtype==='coding'?5:3} value={answers[q.id]||''} onChange={e=>setAnswers({...answers,[q.id]:e.target.value})} placeholder={q.qtype==='coding'?'Paste code. It is evaluated statically and never executed on the server.':'Write your answer…'}/>}</div>)}
    <button className="btn" onClick={()=>submit(a)}>Submit assessment</button></div>)}</div>}

function Twin(){const[d,e]=useData('/api/career-twin');return <div className="space-y-4"><h1 className="text-2xl font-bold">Career Twin</h1><Err e={e}/><Loading d={d}/>
  {d&&<><div className="grid md:grid-cols-3 gap-4">
    <Stat label="Skills" value={d.data.skills?.length}/><Stat label="Verified skills" value={d.data.verified_skills?.length}/>
    <Stat label="Open risk flags" value={d.data.risk_flags_open}/></div>
   <div className="card"><h2 className="font-bold">Skills</h2><div className="flex gap-2 flex-wrap mt-2">{(d.data.skills||[]).map((s:string)=>
     <span className={`badge ${(d.data.verified_skills||[]).includes(s)?'badge-green':''}`} key={s}>{s}{(d.data.verified_skills||[]).includes(s)?' ✓ verified':''}</span>)}</div>
    <h2 className="font-bold mt-4">Target jobs</h2><p className="text-sm">{(d.data.target_jobs||[]).join(', ')||'Apply to a job to set targets.'}</p>
    <h2 className="font-bold mt-4">Skill gaps from your applications</h2><p className="text-sm">{(d.data.skill_gaps||[]).join(', ')||'None detected yet.'}</p></div>
   {(d.data.roadmap||[]).length>0&&<div className="card"><h2 className="font-bold">Learning roadmap</h2>
     {d.data.roadmap.map((r:any)=><div key={r.step} className="border-t py-3"><b>Step {r.step}: {r.skill}</b>
       <p className="text-sm text-slate-600">{r.why}</p><p className="text-sm">{r.action}</p>
       <p className="text-xs text-slate-500">Evidence to submit: {r.evidence_to_submit}</p></div>)}</div>}
   <div className="card"><h2 className="font-bold">Recommendations</h2>{d.recommendations.length===0?<p className="text-sm text-slate-500">No recommendations right now.</p>:
     d.recommendations.map((r:any)=><div key={r.id} className="border-t py-2"><b>{r.title}</b> <span className="badge">{r.priority}</span><p className="text-sm text-slate-600">{r.detail}</p></div>)}</div>
   <div className="grid md:grid-cols-2 gap-4">
    <div className="card"><h2 className="font-bold mb-2">Evidence</h2>{(d.data.evidence||[]).length===0?<p className="text-sm text-slate-500">None yet.</p>:
      d.data.evidence.map((x:any,i:number)=><p key={i} className="text-sm border-t py-2">{x.claim} {statusBadge(x.status)} <span className="text-slate-500">{x.confidence}%</span></p>)}</div>
    <div className="card"><h2 className="font-bold mb-2">Interviews & assessments</h2>
      {(d.data.interviews||[]).map((x:any,i:number)=><p key={'i'+i} className="text-sm border-t py-2">{x.mode} {x.type}: {x.summary}</p>)}
      {(d.data.assessments||[]).map((x:any,i:number)=><p key={'a'+i} className="text-sm border-t py-2">Assessment: {x.score}/{x.max_score}</p>)}
      {(d.data.interviews||[]).length===0&&(d.data.assessments||[]).length===0&&<p className="text-sm text-slate-500">None yet.</p>}</div>
   </div>
   <div className="card"><h2 className="font-bold">Change history</h2>{(d.history||[]).slice().reverse().map((h:any,i:number)=>
     <p className="text-sm border-t py-1" key={i}>{new Date(h.at).toLocaleString()} — {h.reason} (skills {h.skills}, evidence {h.evidence}, interviews {h.interviews}, assessments {h.assessments})</p>)}</div></>}</div>}

function InterviewReport({sessionId}:{sessionId:number}){const[d,e]=useData(`/api/interviews/${sessionId}/report`,[sessionId])
  if(e)return <Err e={e}/>; if(!d)return <p className="text-sm text-slate-500">Loading report…</p>
  return <div className="space-y-4 mt-3">
   <div className="flex flex-wrap gap-2 items-center">
     <span className="badge">Attempt {d.attempt_number||1}</span>
     {d.is_practice&&<span className="badge badge-amber">Practice, not sent to recruiter</span>}
     <button className="btn2" onClick={()=>downloadReport(sessionId)}><Printer size={16}/>Download report (printable HTML / PDF)</button></div>
   <div className="grid md:grid-cols-5 gap-3">
     <Stat label="Candidate" value={d.candidate_name} sub={d.candidate_email}/>
     <Stat label="Resume match" value={d.match_score??'—'} sub={(d.matched_skills||[]).join(', ')}/>
     <Stat label="Answer quality avg" value={d.answer_quality_avg}/>
     <Stat label="Activity avg" value={d.activity_avg} sub="Active indicators only"/>
     <Stat label="Weighted score" value={d.weighted?.weighted_score??'—'} sub="Match 35 · Interview 25 · Assessment 15 · Evidence 15 · Activity 10"/></div>
   {d.weighted&&<div className="grid md:grid-cols-5 gap-3">{Object.entries(d.weighted.breakdown).map(([k,v]:any)=>
     <div key={k}><ProgressBar value={v.score} label={`${k} (${v.points}/${v.weight} pts)`}/></div>)}</div>}
   <div className="card" style={{background:'#fffbeb'}}>
     <h3 className="font-bold">Integrity signals: {d.integrity?.level||'none'}</h3>
     {(d.integrity?.flags||[]).length===0?<p className="text-sm">No integrity signals flagged.</p>:
       <ul className="text-sm list-disc ml-5">{d.integrity.flags.map((f:string)=><li key={f}>{f}</li>)}</ul>}
     <p className="text-xs text-slate-500 mt-1">{d.integrity?.note||'Integrity signals are prompts for human review only, never proof of cheating.'}</p></div>
   <p className="text-sm text-slate-600">{d.match_explanation}</p>
   {(d.missing_requirements||[]).length>0&&<p className="text-sm">Missing requirements: <b>{d.missing_requirements.join(', ')}</b></p>}
   <div className="grid md:grid-cols-3 gap-4">
     <BarChart data={d.graphs?.skill_match} title="Graph: skill match breakdown"/>
     <BarChart data={d.graphs?.answer_quality_per_question} title="Graph: answer quality per question"/>
     <BarChart data={d.graphs?.activity_per_question} title="Graph: activity per question"/></div>
   {(d.questions||[]).map((q:any,i:number)=><div key={q.question_id||i} className="border-t py-3">
     <p><b>Q{i+1}.</b> {q.question} {q.skill&&<span className="badge">{q.skill}</span>} <span className="badge">{(q.kind||'').replaceAll('_',' ')}</span></p>
     <p className="text-sm mt-2"><b>Answer:</b> {q.answer||'No answer recorded.'}</p>
     <div className="grid md:grid-cols-2 gap-3 mt-2">
       <ProgressBar value={q.score||0} label="Answer quality"/>
       <ProgressBar value={q.activity_score||0} label={`Activity ${q.activity?.label||''}`}/></div>
     <p className="text-xs text-slate-500 mt-1">{(q.notes||[]).join(' · ')}{(q.activity?.notes||[]).length?' | Activity: '+q.activity.notes.join(' · '):''} · {Math.round(q.duration_sec||0)}s</p>
     {q.why&&<p className="text-xs text-indigo-700 mt-1">Why asked: {q.why}</p>}
     {(q.integrity?.flags||[]).length>0&&<p className="text-xs text-amber-700 mt-1">Integrity: {q.integrity.flags.join(' · ')}</p>}
     {q.recording_ref?<div className="mt-2"><RecordingPlayer name={q.recording_ref}/></div>
       :<p className="text-xs text-slate-500 mt-1">No video recording for this answer.</p>}
   </div>)}
   <p className="text-xs text-slate-500">{d.note}</p></div>}

function ApplyInterview({job,onClose,onDone,practice,resumeSessionId}:{job:any,onClose:()=>void,onDone:()=>void,practice?:boolean,resumeSessionId?:number}){
  const[stage,setStage]=useState('checking');const[msg,setMsg]=useState('');const[step,setStep]=useState(0)
  const[match,setMatch]=useState<any>(null);const[sess,setSess]=useState<any>(null);const[qs,setQs]=useState<any[]>([])
  const[idx,setIdx]=useState(0);const[answer,setAnswer]=useState('');const[consent,setConsent]=useState(false)
  const[recording,setRecording]=useState(false);const[seconds,setSeconds]=useState(0);const[report,setReport]=useState<any>(null)
  const[activityNow,setActivityNow]=useState<any>({});const[previewLeft,setPreviewLeft]=useState(0);const[retakeMsg,setRetakeMsg]=useState('')
  const integrityRef=useRef<any>({tab_switches:0,window_blurs:0,paste_events:0,paste_chars:0,multiple_faces_count:0})
  const videoRef=useRef<any>(null);const streamRef=useRef<any>(null);const recorderRef=useRef<any>(null)
  const chunksRef=useRef<any[]>([]);const recogRef=useRef<any>(null);const startRef=useRef(0)
  const sampleRef=useRef<any>({samples:0,face:0,faceSeen:false,gaze:0,speak:0,pauses:0,lastSpeech:0,multi:0,silenceSec:0})
  const steps=['Reading your resume','Matching resume with job description','Finding matched skills and gaps','Generating your interview questions']
  const speak=(text:string)=>{try{const u=new SpeechSynthesisUtterance(text);speechSynthesis.cancel();speechSynthesis.speak(u)}catch{}}
  useEffect(()=>{
    if(resumeSessionId){api(`/api/interviews/${resumeSessionId}/state`).then((st:any)=>{
        setSess({session_id:resumeSessionId,question_preview_seconds:st.question_preview_seconds,retake_limit:st.retake_limit})
        setQs(st.questions);const nextIdx=st.questions.findIndex((q:any)=>!q.answered)
        setIdx(nextIdx<0?st.questions.length-1:nextIdx);setStage(st.next_question?'consent':'done')
        setMsg(`Interview resumed reliably: ${st.answered} of ${st.total} answered. Continue from the next question.`)
      }).catch((x:any)=>{setMsg(x.message);setStage('error')})}
    else if(practice){post('/api/interviews/practice').then((r:any)=>{
        setSess(r);setQs(r.questions);setStage('consent')
        setMsg('Practice mode: feedback is only for you, nothing is sent to recruiters.')
      }).catch((x:any)=>{setMsg(x.message);setStage('error')})}
    else api('/api/profile').then((p:any)=>{
      if((p.extracted?.skills||[]).length>0) beginApply()
      else setStage('resume')
    }).catch((x:any)=>{setMsg(x.message);setStage('resume')})
    return ()=>{streamRef.current?.getTracks().forEach((t:any)=>t.stop());try{recogRef.current?.stop()}catch{}}},[])
  useEffect(()=>{if(!recording)return;const t=setInterval(()=>setSeconds(s=>s+1),1000);return ()=>clearInterval(t)},[recording])
  useEffect(()=>{if(stage!=='interview')return
    const onVis=()=>{if(document.hidden)integrityRef.current.tab_switches++}
    const onBlur=()=>{integrityRef.current.window_blurs++}
    document.addEventListener('visibilitychange',onVis);window.addEventListener('blur',onBlur)
    return ()=>{document.removeEventListener('visibilitychange',onVis);window.removeEventListener('blur',onBlur)}},[stage])
  useEffect(()=>{if(stage==='interview'&&!recording)setPreviewLeft(sess?.question_preview_seconds??10)},[stage,idx])
  useEffect(()=>{if(previewLeft<=0||recording)return;const t=setTimeout(()=>setPreviewLeft(s=>Math.max(0,s-1)),1000);return ()=>clearTimeout(t)},[previewLeft,recording])
  const uploadResume=async(file:any)=>{if(!file)return;try{const fd=new FormData();fd.append('file',file)
      const r=await api('/api/resumes/upload',{method:'POST',body:fd})
      setMsg(`Resume parsed: ${(r.extracted.skills||[]).join(', ')}`);beginApply()}catch(x:any){setMsg(x.message)}}
  const beginApply=async()=>{setStage('processing');setStep(0)
    const timer=setInterval(()=>setStep(s=>Math.min(s+1,steps.length-1)),2500)
    try{const [r]=await Promise.all([post(`/api/jobs/${job.id}/apply`,{cover_note:''}),
        new Promise(res=>setTimeout(res,10000))])
      clearInterval(timer);setMatch(r.match);setSess(r.interview);setQs(r.interview.questions);setStage('consent');onDone()
    }catch(x:any){clearInterval(timer);setMsg(x.message);setStage('error')}}
  const startCamera=async()=>{try{await post(`/api/interviews/${sess.session_id}/consent`,{consent:true})
      const stream=await navigator.mediaDevices.getUserMedia({video:true,audio:true});streamRef.current=stream
      setStage('interview');setTimeout(()=>{if(videoRef.current)videoRef.current.srcObject=stream
        if(qs[0])speak(qs[0].question)},100)
    }catch(x:any){setMsg('Camera/microphone permission is needed for the video interview. Allow it in the browser and try again. '+x.message)}}
  const sampleActivity=()=>{const s=sampleRef.current;s.samples++
    const FD=(window as any).FaceDetector
    if(FD&&videoRef.current){try{new FD({fastMode:true}).detect(videoRef.current).then((faces:any[])=>{
      s.faceSeen=true;if(faces.length>1)s.multi++
      if(faces.length){s.face++
        const b=faces[0].boundingBox,v=videoRef.current
        const cx=(b.x+b.width/2)/(v.videoWidth||640)
        if(cx>0.3&&cx<0.7)s.gaze++}}).catch(()=>{})}catch{}}
    try{const ctx=new (window as any).AudioContext();const src=ctx.createMediaStreamSource(streamRef.current)
      const an=ctx.createAnalyser();an.fftSize=512;src.connect(an);const buf=new Uint8Array(an.frequencyBinCount)
      an.getByteFrequencyData(buf);const avg=buf.reduce((a:number,b:number)=>a+b,0)/buf.length
      if(avg>12){s.speak++;const now=Date.now()
        if(s.lastSpeech&&now-s.lastSpeech>4000)s.pauses++;s.lastSpeech=now}
      else if(s.lastSpeech&&Date.now()-s.lastSpeech>4000)s.silenceSec+=0.7
      ctx.close()}catch{}
    setActivityNow({face:s.faceSeen&&s.samples?Math.round(s.face/s.samples*100):null,
      speaking:s.samples?Math.round(s.speak/s.samples*100):0})}
  const startAnswer=()=>{sampleRef.current={samples:0,face:0,faceSeen:false,gaze:0,speak:0,pauses:0,lastSpeech:Date.now(),multi:0,silenceSec:0}
    integrityRef.current={tab_switches:0,window_blurs:0,paste_events:0,paste_chars:0,multiple_faces_count:0}
    chunksRef.current=[];startRef.current=Date.now();setSeconds(0);setAnswer('')
    try{const rec=new MediaRecorder(streamRef.current);recorderRef.current=rec
      rec.ondataavailable=(e:any)=>chunksRef.current.push(e.data);rec.start()}catch{setMsg('Video recording is not supported in this browser. Your typed/spoken answer will still be submitted.')}
    const SR=(window as any).SpeechRecognition||(window as any).webkitSpeechRecognition
    if(SR){const rec=new SR();rec.lang='en-US';rec.continuous=true;rec.interimResults=true;recogRef.current=rec
      rec.onresult=(e:any)=>{let final='';for(let i=e.resultIndex;i<e.results.length;i++)
        if(e.results[i].isFinal)final+=e.results[i][0].transcript+' '
        if(final)setAnswer(a=>(a+' '+final).trim())}
      rec.onerror=()=>{};try{rec.start()}catch{}}
    else setMsg('Speech recognition is not supported here. Please type your answer while the video records.')
    setRecording(true)
    ;(window as any).__ivSample=setInterval(sampleActivity,700)}
  const stopRecorder=()=>new Promise<any>(resolve=>{const rec=recorderRef.current
    if(!rec||rec.state==='inactive')return resolve(null)
    rec.onstop=()=>resolve(new Blob(chunksRef.current,{type:rec.mimeType||'video/webm'}));rec.stop()})
  const submitAnswer=async()=>{clearInterval((window as any).__ivSample);setRecording(false)
    try{recogRef.current?.stop()}catch{}
    const blob=await stopRecorder();const q=qs[idx]
    const s=sampleRef.current;const duration=Math.max(1,(Date.now()-startRef.current)/1000)
    const activity={face_present_percent:s.faceSeen&&s.samples?Math.round(s.face/s.samples*100):null,
      looking_at_camera_percent:s.faceSeen&&s.face?Math.round(s.gaze/s.face*100):null,
      speaking_percent:s.samples?Math.round(s.speak/s.samples*100):null,long_pauses:s.pauses}
    const integrity={...integrityRef.current,multiple_faces_count:s.multi||0,
      multiple_faces_percent:s.samples?Math.round((s.multi||0)/s.samples*100):0,
      long_silence_sec:Math.round(s.silenceSec||0),long_silence_count:s.pauses}
    try{if(blob&&blob.size>0){const fd=new FormData();fd.append('file',blob,`answer-${idx+1}.webm`)
        fd.append('question_id',String(q.id));fd.append('duration_sec',String(duration))
        await api(`/api/interviews/${sess.session_id}/recording`,{method:'POST',body:fd})}
      const r=await post(`/api/interviews/${sess.session_id}/answer`,
        {answer:answer.trim()||'(No spoken answer captured)',activity,integrity,duration_sec:duration})
      let nextQs=qs
      if(r.follow_up_question){nextQs=[...qs.slice(0,idx+1),r.follow_up_question,...qs.slice(idx+1)];setQs(nextQs)}
      setMsg(`Answer submitted. Quality ${r.evaluation.score}/100 · Activity ${r.activity.activity_score}/100 (${r.activity.label})`+
        (r.follow_up_question?` Dynamic follow-up added: ${r.follow_up_question.why}`:'')+
        (r.integrity?.flags?.length?` Integrity note: ${r.integrity.flags.join('; ')}`:''))
      if(idx+1<nextQs.length){setIdx(idx+1);setAnswer('');speak(nextQs[idx+1].question)}
      else{const done=await post(`/api/interviews/${sess.session_id}/complete`)
        setReport(done.report);setStage('done')
        streamRef.current?.getTracks().forEach((t:any)=>t.stop())}
    }catch(x:any){setMsg(x.message)}}
  const clock=`${String(Math.floor(seconds/60)).padStart(2,'0')}:${String(seconds%60).padStart(2,'0')}`
  return <div className="card space-y-4" style={{borderColor:'#c7d2fe'}}>
   <div className="flex justify-between items-start"><div>
     <h2 className="text-xl font-bold">{practice?'Practice AI Video Interview':`AI Video Interview: ${job.title}`}</h2>
     <p className="text-sm text-slate-500">Applying starts your AI interview. Questions come from your resume and this job description.</p></div>
     <button className="btn2" onClick={onClose}><X size={16}/>Close</button></div>
   {msg&&<div className="bg-indigo-50 rounded-xl p-3 text-sm">{msg}</div>}
   {stage==='checking'&&<p>Checking your resume…</p>}
   {stage==='resume'&&<div className="space-y-3">
     <p className="text-sm">First upload your resume (PDF, DOCX or TXT). The AI will read it, match it with the job description, then start your video interview automatically.</p>
     <input className="input" type="file" accept=".pdf,.docx,.txt" onChange={e=>uploadResume(e.target.files?.[0])}/></div>}
   {stage==='processing'&&<div className="space-y-3">
     <ProgressBar value={(step+1)/steps.length*100} label="AI is preparing your interview (about 10 seconds)"/>
     {steps.map((s,i)=><p key={s} className="text-sm flex gap-2 items-center">
       {i<step?<Check size={16} className="text-green-600"/>:i===step?<Timer size={16} className="text-indigo-600"/>:<span style={{width:16}}/>}
       <span className={i===step?'font-bold':''}>{s}{i===step?'…' :''}</span></p>)}</div>}
   {stage==='consent'&&<div className="space-y-3">
     {match&&<div className="bg-slate-50 rounded-xl p-4 text-sm">
       <p><b>Resume matched with job description:</b> {match.score}/100</p>
       <p>Matched skills: {(match.skill_match||[]).join(', ')||'none yet'} · Gaps: {(match.missing_requirements||[]).join(', ')||'none'}</p>
       {(match.unknown_terms||[]).length>0&&<p className="text-xs text-amber-700">Custom/unknown terms matched dynamically: {match.unknown_terms.join(', ')}.
         Confidence is lower for terms outside the built-in dictionary, so evidence is requested in the interview.</p>}
       <p className="text-slate-500">{qs.length} questions generated from your resume and this job.</p></div>}
     <p className="text-sm">Your video interview is ready. Each answer is recorded on video, transcribed, and sent to the recruiter with a report.
       Activity indicators only are measured: face in frame, looking toward camera, speaking, answer length and pauses.
       No emotion, honesty, intelligence or personality scoring.</p>
     <label className="flex gap-2 text-sm"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/>
       I consent to camera/microphone recording and transcription for recruiter review.</label>
     <button className="btn" disabled={!consent} onClick={startCamera}><Video size={16}/>Allow camera & start video interview</button></div>}
   {stage==='interview'&&qs[idx]&&<div className="space-y-3">
     <div className="flex justify-between"><span className="badge badge-red">{recording?'● Recording':'Ready'}</span>
       <span className="flex gap-1 items-center font-semibold"><Timer size={16}/>{clock}</span></div>
     <ProgressBar value={idx/qs.length*100} label={`Question ${idx+1} of ${qs.length}`}/>
     <video ref={videoRef} autoPlay muted playsInline className="w-full max-w-xl rounded-xl bg-black"/>
     {recording&&<p className="text-xs text-slate-500">Activity now: face in frame {activityNow.face??'not measured in this browser'}% · speaking {activityNow.speaking??0}%</p>}
     <div className="bg-indigo-50 rounded-xl p-4"><b>AI Interviewer:</b> {qs[idx].question}
       <button className="btn2 ml-3" onClick={()=>speak(qs[idx].question)}><Volume2 size={16}/>Hear question</button>
       <p className="text-xs text-slate-500 mt-1">Why this question: {qs[idx].why||'From your resume and the job description'}</p></div>
     {!recording?<div className="space-y-2">
        {previewLeft>0&&<div aria-live="polite"><ProgressBar value={previewLeft/((sess?.question_preview_seconds??10)||10)*100}
          label={`Question preview: think for ${previewLeft} seconds`}/></div>}
        <div className="flex gap-2 flex-wrap">
        <button className="btn" onClick={startAnswer}><Video size={16}/>Start answering on video</button>
        {previewLeft>0&&<button className="btn2" onClick={()=>setPreviewLeft(0)}>Skip preview</button>}</div></div>
     :<><textarea className="input" rows={4} value={answer} onChange={e=>setAnswer(e.target.value)}
          onPaste={e=>{integrityRef.current.paste_events++;integrityRef.current.paste_chars+=(e.clipboardData.getData('text')||'').length}}
          placeholder="Your spoken words appear here. You can also type or correct them."/>
        <button className="btn" onClick={submitAnswer}><Send size={16}/>Finish answer & submit</button></>}
   </div>}
   {stage==='done'&&report&&<div className="space-y-3">
     <div className="bg-green-50 rounded-xl p-4"><b>Interview submitted to the recruiter.</b>
       <p className="text-sm mt-1">Overall {report.overall}/100 · Answer quality {report.answer_quality_avg}/100 · Activity {report.activity_avg}/100 · Resume match {report.match_score}/100</p></div>
     {!practice&&<div className="flex gap-2 flex-wrap items-center">
       <button className="btn2" onClick={async()=>{try{const r=await post(`/api/interviews/${sess.session_id}/retake`)
         setSess({...sess,session_id:r.session_id,question_preview_seconds:r.question_preview_seconds})
         setQs(r.questions);setIdx(0);setReport(null);setStage('consent')
         setMsg(`Retake attempt ${r.attempt_number} started. Retakes remaining after this: ${r.retakes_remaining}.`)
       }catch(x:any){setRetakeMsg(x.message)}}}><RotateCcw size={16}/>Retake interview (policy permitting)</button>
       {retakeMsg&&<span className="text-sm text-red-600">{retakeMsg}</span>}</div>}
     <InterviewReport sessionId={sess.session_id}/></div>}
   {stage==='error'&&<p className="text-sm text-red-600">Could not start. Close and try again.</p>}
  </div>}

function CandidateJobs(){const[f,setF]=useState({q:'',skill:'',location:'',level:''})
  const qs=new URLSearchParams(Object.entries(f).filter(([,v])=>v) as any).toString()
  const[jobs,e]=useData(`/api/jobs${qs?'?'+qs:''}`,[qs]);const[apps,,loadApps]=useData('/api/applications');const[msg,setMsg]=useState('')
  const[applyJob,setApplyJob]=useState<any>(null);const[resumeId,setResumeId]=useState<number|undefined>(undefined)
  const apply=(j:any)=>{setApplyJob(j);setMsg('AI interview starting: resume matching with the job description.')}
  const appliedIds=new Set((apps||[]).map((a:any)=>a.job_id))
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Jobs & Applications</h1><Err e={e}/>{msg&&<div className="card">{msg}</div>}
   <div className="card grid md:grid-cols-4 gap-3">
     <input className="input" placeholder="Search title or keyword" value={f.q} onChange={e=>setF({...f,q:e.target.value})}/>
     <input className="input" placeholder="Skill, e.g. React" value={f.skill} onChange={e=>setF({...f,skill:e.target.value})}/>
     <input className="input" placeholder="Location" value={f.location} onChange={e=>setF({...f,location:e.target.value})}/>
     <select className="input" value={f.level} onChange={e=>setF({...f,level:e.target.value})}>
       <option value="">Any level</option>{['Entry','Mid','Senior','Lead'].map(x=><option key={x}>{x}</option>)}</select></div>
   {(jobs||[]).length===0&&jobs?<Empty text="No jobs match these filters."/>:
   <div className="grid md:grid-cols-2 gap-4">{(jobs||[]).map((j:any)=><div className="card" key={j.id}>
     <div className="flex justify-between"><h3 className="font-bold">{j.title}</h3><span className="badge">{j.location}</span></div>
     <p className="text-sm text-slate-500">{j.company_name} · {j.experience_level} · {j.applications} applications</p>
     <p className="text-sm mt-2">{j.description}</p><div className="flex gap-2 mt-2 flex-wrap">{(j.required_skills||[]).map((s:string)=><span className="badge" key={s}>{s}</span>)}</div>
     <button className="btn mt-3" disabled={appliedIds.has(j.id)} onClick={()=>apply(j)}>{appliedIds.has(j.id)?'Applied ✓':'Apply & start AI video interview'}</button></div>)}</div>}
   {applyJob&&<ApplyInterview job={applyJob} resumeSessionId={resumeId} onClose={()=>{setApplyJob(null);setResumeId(undefined)}} onDone={loadApps}/>}
   <div className="card"><h2 className="font-bold">My applications</h2>
    {(apps||[]).length===0?<p className="text-sm text-slate-500">No applications yet.</p>:
    <div className="overflow-x-auto"><table><thead><tr><th>Job</th><th>Status</th><th>Match</th><th>Why</th><th>Interview</th></tr></thead>
    <tbody>{(apps||[]).map((a:any)=><tr key={a.id}><td>{a.job_title}</td><td>{statusBadge(a.status)}</td><td>{a.match_score}</td>
      <td className="text-xs text-slate-500">{a.match_detail?.explanation||''}</td>
      <td>{a.status==='interview'&&a.interview_session_id?
        <button className="btn2" onClick={()=>{setResumeId(a.interview_session_id);setApplyJob({id:a.job_id,title:a.job_title})}}>Resume AI interview</button>
        :<span className="text-xs text-slate-500">Submitted</span>}</td></tr>)}</tbody></table></div>}</div></div>}

function Notifications(){const[d,e,load]=useData('/api/notifications');const[outbox]=useData('/api/outbox');const[msg,setMsg]=useState('')
  return <div className="space-y-3"><div className="flex justify-between items-center"><h1 className="text-2xl font-bold">Notifications</h1>
   <button className="btn2" onClick={async()=>{const r=await post('/api/notifications/read-all');setMsg(`${r.marked_read} marked read.`);load()}}>Mark all read</button></div>
   <Err e={e}/>{msg&&<div className="card">{msg}</div>}
   {(d||[]).length===0&&d?<Empty text="No notifications yet."/>:(d||[]).map((n:any)=>
    <div className={`card flex justify-between ${n.is_read?'opacity-70':''}`} key={n.id}>
     <div><b>{n.title}</b>{!n.is_read&&<span className="badge badge-red ml-2">new</span>}
     <p className="text-sm text-slate-600">{n.body}</p>
     <p className="text-xs text-slate-400">{n.created_at?new Date(n.created_at).toLocaleString():''}</p></div>
     {!n.is_read&&<button className="btn2 self-start" onClick={async()=>{await post(`/api/notifications/${n.id}/read`);load()}}>Mark read</button>}</div>)}
   <div className="card"><h2 className="font-bold flex gap-2"><Mail size={18}/>Email outbox log</h2>
     <p className="text-xs text-slate-500">{outbox?.note}</p>
     {(outbox?.entries||[]).slice(0,20).map((x:any)=><div key={x.id} className="border-t py-2 text-sm">
       <b>{x.subject}</b> <span className="badge badge-amber">{x.status.replaceAll('_',' ')}</span>
       <p className="text-slate-600">{x.body}</p>
       <p className="text-xs text-slate-400">To {x.to_email} · {x.created_at?new Date(x.created_at).toLocaleString():''}</p></div>)}
     {(outbox?.entries||[]).length===0&&<p className="text-sm text-slate-500">No outbox entries yet.</p>}</div></div>}

function SettingsPage(){const user=JSON.parse(localStorage.getItem('iv_user')||'{}')
  const[f,setF]=useState({full_name:user.full_name||'',current_password:'',new_password:''});const[msg,setMsg]=useState('')
  const save=async(ev:any)=>{ev.preventDefault();try{const r=await put('/api/profile/account',f)
    localStorage.setItem('iv_user',JSON.stringify(r));setMsg('Account updated.'+(f.new_password?' Password changed.':''));setF({...f,current_password:'',new_password:''})}catch(x:any){setMsg(x.message)}}
  return <div className="space-y-4 max-w-xl"><h1 className="text-2xl font-bold">Settings</h1>{msg&&<div className="card">{msg}</div>}
   <form className="card space-y-3" onSubmit={save}>
    <label className="text-sm block">Full name<input className="input" value={f.full_name} onChange={e=>setF({...f,full_name:e.target.value})}/></label>
    <p className="text-sm text-slate-500">Email: {user.email} · Role: {user.role}</p>
    <h2 className="font-bold pt-2">Change password</h2>
    <input className="input" type="password" placeholder="Current password" value={f.current_password} onChange={e=>setF({...f,current_password:e.target.value})}/>
    <input className="input" type="password" placeholder="New password (min 8 characters)" value={f.new_password} onChange={e=>setF({...f,new_password:e.target.value})}/>
    <button className="btn">Save settings</button></form>
   <div className="card text-sm text-slate-600">AI engine: built-in local rules. No external AI API is used or configured.
     Notifications are in-app only. Interview recordings are stored locally with a 90-day retention setting.</div></div>}

function Company(){const[d,,load]=useData('/api/profile');const[f,setF]=useState<any>(null);const[msg,setMsg]=useState('')
  useEffect(()=>{if(d)setF({...d.company,title:d.profile?.title||''})},[d])
  if(!f)return <Loading d={null}/>
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Company Profile</h1>{msg&&<div className="card">{msg}</div>}
   <form className="card space-y-3" onSubmit={async e=>{e.preventDefault();await put('/api/profile/company',f);setMsg('Company saved.');load()}}>
    {['name','website','industry','title'].map(k=><label key={k} className="text-sm block capitalize">{k==='title'?'Your title':k}
      <input className="input" value={f[k]||''} onChange={e=>setF({...f,[k]:e.target.value})}/></label>)}
    <textarea className="input" placeholder="Company description" value={f.description||''} onChange={e=>setF({...f,description:e.target.value})}/>
    <button className="btn">Save company</button></form></div>}

function RecruiterJobs(){const[jobs,,load]=useData('/api/jobs');const[templates]=useData('/api/job-templates');const[policy,setPolicy]=useState<any>({});const[f,setF]=useState<any>({title:'',required_skills:'',experience_level:'Mid',location:'Remote',description:'',qualifications:'',responsibilities:'',assessment_criteria:''});const[msg,setMsg]=useState('')
  const skillsArr=()=>f.required_skills.split(',').map((s:string)=>s.trim()).filter(Boolean)
  const generate=async()=>{try{const r=await post('/api/jobs/generate-description',{title:f.title,required_skills:skillsArr(),experience_level:f.experience_level})
    setF({...f,...r});setMsg(`Job description generated by ${r.provider}. Edit before publishing.`)}catch(x:any){setMsg(x.message)}}
  const create=async()=>{try{await post('/api/jobs',{...f,required_skills:skillsArr()});setMsg('Job published.');load()}catch(x:any){setMsg(x.message)}}
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Job Management</h1>{msg&&<div className="card">{msg}</div>}
   <div className="card space-y-3"><h2 className="font-bold">Create job with AI description generator</h2>
    <div className="grid md:grid-cols-2 gap-3">
     <input className="input" placeholder="Job title" value={f.title} onChange={e=>setF({...f,title:e.target.value})}/>
     <input className="input" placeholder="Required skills, comma separated. Any custom skill works, even if not in the dictionary" aria-label="Required skills, custom skills allowed" value={f.required_skills} onChange={e=>setF({...f,required_skills:e.target.value})}/>
     <select className="input" value={f.experience_level} onChange={e=>setF({...f,experience_level:e.target.value})}>{['Entry','Mid','Senior','Lead'].map(x=><option key={x}>{x}</option>)}</select>
     <input className="input" placeholder="Location" value={f.location} onChange={e=>setF({...f,location:e.target.value})}/></div>
    <button className="btn2" disabled={!f.title} onClick={generate}><Sparkles size={16}/>Generate description</button>
    {['description','responsibilities','qualifications','assessment_criteria'].map(k=>
      <label key={k} className="text-sm block capitalize">{k.replaceAll('_',' ')}
      <textarea className="input" rows={4} value={f[k]||''} onChange={e=>setF({...f,[k]:e.target.value})}/></label>)}
    <button className="btn" disabled={!f.title} onClick={create}>Publish job</button></div>
   <div className="card"><h2 className="font-bold mb-2">Job templates library</h2>
     <div className="grid md:grid-cols-2 gap-3">{(templates||[]).map((tpl:any)=><div key={tpl.id} className="border rounded-xl p-3">
       <b>{tpl.name}</b> <span className="badge">{tpl.category}</span> <span className="badge">{tpl.experience_level}</span>
       <p className="text-xs text-slate-500 mt-1">{(tpl.required_skills||[]).join(', ')}</p>
       <div className="flex gap-2 mt-2 flex-wrap">
         <button className="btn2" onClick={()=>setF({...f,title:tpl.title,required_skills:(tpl.required_skills||[]).join(', '),
           experience_level:tpl.experience_level,location:tpl.location,description:tpl.description,
           qualifications:tpl.qualifications,responsibilities:tpl.responsibilities,assessment_criteria:tpl.assessment_criteria})}>Load into form</button>
         <button className="btn" onClick={async()=>{await post(`/api/job-templates/${tpl.id}/create-job`);setMsg(`Job published from template: ${tpl.name}`);load()}}>Publish from template</button>
       </div></div>)}</div>
     <button className="btn2 mt-3" disabled={!f.title} onClick={async()=>{
       await post('/api/job-templates',{name:f.title+' template',title:f.title,required_skills:skillsArr(),
         experience_level:f.experience_level,location:f.location,description:f.description,
         qualifications:f.qualifications,responsibilities:f.responsibilities,assessment_criteria:f.assessment_criteria})
       setMsg('Template saved to your library. Reload to see it.')}}>Save current form as template</button></div>
   <div className="card"><h2 className="font-bold">Published jobs</h2>
    {(jobs||[]).length===0&&jobs?<p className="text-sm text-slate-500">No published jobs.</p>:(jobs||[]).map((j:any)=>
     <div key={j.id} className="flex justify-between items-center border-t py-2"><span><b>{j.title}</b>
       <span className="text-slate-500 text-sm"> · {j.location} · {j.experience_level} · {j.applications} applications</span><br/>
       {(j.required_skills||[]).map((s:string)=><span className="badge mr-1" key={s}>{s}</span>)}</span>
     <span className="flex gap-2 flex-wrap items-center">
       <label className="text-xs">Retakes <input className="input" style={{width:64,padding:'5px 8px'}} type="number" min="0" max="5"
         value={policy[j.id]?.retake_limit??j.retake_limit??1}
         onChange={e=>setPolicy({...policy,[j.id]:{...policy[j.id],retake_limit:Number(e.target.value)}})}/></label>
       <label className="text-xs">Preview sec <input className="input" style={{width:72,padding:'5px 8px'}} type="number" min="0" max="60"
         value={policy[j.id]?.question_preview_seconds??j.question_preview_seconds??10}
         onChange={e=>setPolicy({...policy,[j.id]:{...policy[j.id],question_preview_seconds:Number(e.target.value)}})}/></label>
       <label className="text-xs flex gap-1 items-center"><input type="checkbox"
         checked={policy[j.id]?.followups_enabled??j.followups_enabled??true}
         onChange={e=>setPolicy({...policy,[j.id]:{...policy[j.id],followups_enabled:e.target.checked}})}/>Follow-ups</label>
       <button className="btn2" onClick={async()=>{const r=await put(`/api/jobs/${j.id}/interview-policy`,
         {retake_limit:policy[j.id]?.retake_limit??j.retake_limit??1,
          question_preview_seconds:policy[j.id]?.question_preview_seconds??j.question_preview_seconds??10,
          followups_enabled:policy[j.id]?.followups_enabled??j.followups_enabled??true})
         setMsg(`Interview policy saved for ${j.title}: ${r.retake_limit} retake(s), ${r.question_preview_seconds}s preview.`);load()}}>Save policy</button>
       <button className="btn2" onClick={async()=>{await api(`/api/jobs/${j.id}`,{method:'DELETE'});load()}}>Archive</button></span></div>)}</div></div>}

const STAGES=['applied','screening','interview','assessment','offer','hired','rejected']
function Pipeline(){const[apps,e,load]=useData('/api/applications');const[msg,setMsg]=useState('')
  const move=async(a:any,dir:number)=>{const i=STAGES.indexOf(a.status);const next=STAGES[i+dir]
    if(!next)return;try{await post(`/api/applications/${a.id}/status`,{status:next,note:'Moved on pipeline board'})
    setMsg(`${a.candidate_name} moved to ${next}. Candidate notified.`);load()}catch(x:any){setMsg(x.message)}}
  const setStatus=async(id:number,status:string)=>{await post(`/api/applications/${id}/status`,{status,note:'Updated by recruiter'});load()}
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Hiring Pipeline Board</h1><Err e={e}/>{msg&&<div className="card">{msg}</div>}
   <p className="text-sm text-slate-500">Move candidates stage by stage. Match scores are explainable support only; final decisions require human review, never auto-reject on a score.</p>
   {(apps||[]).length===0&&apps?<Empty text="No applications in the pipeline yet."/>:
   <div className="flex gap-3 overflow-x-auto pb-3">{STAGES.map(stage=>{const col=(apps||[]).filter((a:any)=>a.status===stage)
     return <div key={stage} className="pipeline-col"><div className="flex justify-between items-center mb-2">
       <h2 className="font-bold capitalize">{stage}</h2><span className="badge">{col.length}</span></div>
       <div className="space-y-3">{col.map((a:any)=><div className="card" key={a.id} style={{padding:14}}>
         <Link to={`/app/candidates/${a.candidate_id}`} className="font-bold text-indigo-700">{a.candidate_name}</Link>
         <p className="text-xs text-slate-500">{a.job_title}</p>
         <p className="text-sm mt-1">Match <b>{a.match_score}/100</b></p>
         <div className="bar-track mt-1"><div className="bar-fill" style={{width:`${a.match_score||0}%`}}/></div>
         {a.match_detail?.missing_requirements?.length>0&&<p className="text-xs text-slate-500 mt-1">Missing: {a.match_detail.missing_requirements.join(', ')}</p>}
         <div className="flex gap-1 mt-3">
           <button className="btn2" style={{padding:'5px 9px'}} disabled={stage==='applied'} onClick={()=>move(a,-1)}><ArrowLeft size={14}/></button>
           <button className="btn2" style={{padding:'5px 9px'}} disabled={stage==='rejected'} onClick={()=>move(a,1)}><ArrowRight size={14}/></button>
           <select className="input" style={{padding:'5px 8px'}} value={a.status} onChange={e=>setStatus(a.id,e.target.value)}>
             {STAGES.map(s=><option key={s}>{s}</option>)}</select></div>
       </div>)}{col.length===0&&<div className="text-sm text-slate-400 text-center py-6 border border-dashed rounded-xl">Empty</div>}</div>
     </div>})}</div>}</div>}

function Candidates(){const[f,setF]=useState({q:'',skill:'',stage:'',location:'',min_score:'',sort:'weighted',verified_only:''})
  const qs=new URLSearchParams(Object.entries(f).filter(([,v])=>v) as any).toString()
  const[d,e]=useData(`/api/candidates${qs?'?'+qs:''}`,[qs]);const[sel,setSel]=useState<number[]>([]);const[cmp,setCmp]=useState<any>(null);const[msg,setMsg]=useState('')
  const compare=async()=>{try{setCmp(await api(`/api/candidates/compare?ids=${sel.join(',')}`))}catch(x:any){setMsg(x.message)}}
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Candidates & Comparison</h1><Err e={e}/>{msg&&<div className="card">{msg}</div>}
   <div className="card grid md:grid-cols-3 gap-3">
     <input className="input" placeholder="Search name, email, headline or skill" value={f.q} onChange={e=>setF({...f,q:e.target.value})}/>
     <input className="input" placeholder="Filter by skill, e.g. Python" value={f.skill} onChange={e=>setF({...f,skill:e.target.value})}/>
     <input className="input" placeholder="Location" value={f.location} onChange={e=>setF({...f,location:e.target.value})}/>
     <select className="input" aria-label="Stage" value={f.stage} onChange={e=>setF({...f,stage:e.target.value})}>
       <option value="">Any stage</option>{STAGES.map(s=><option key={s}>{s}</option>)}</select>
     <input className="input" type="number" placeholder="Min weighted score" value={f.min_score} onChange={e=>setF({...f,min_score:e.target.value})}/>
     <select className="input" aria-label="Sort candidates" value={f.sort} onChange={e=>setF({...f,sort:e.target.value})}>
       <option value="weighted">Sort: weighted score</option><option value="match">Sort: best match</option>
       <option value="assessment">Sort: assessment</option><option value="interview">Sort: interview</option>
       <option value="applications">Sort: applications</option><option value="name">Sort: name</option></select>
     <label className="flex gap-2 text-sm items-center"><input type="checkbox" checked={!!f.verified_only}
       onChange={e=>setF({...f,verified_only:e.target.checked?'true':''})}/>Verified skill only</label></div>
   <div className="card"><h2 className="font-bold">Bulk resume import</h2>
     <p className="text-sm text-slate-600">Import up to 20 resumes (PDF, DOCX, TXT). Candidates are parsed, deduplicated by email,
       and become searchable and rankable immediately. No emails are sent; import is logged in the outbox.</p>
     <input className="input mt-2" type="file" multiple accept=".pdf,.docx,.txt" aria-label="Bulk resume files"
       onChange={async e=>{const files=Array.from(e.target.files||[]);if(!files.length)return
         const fd=new FormData();files.forEach(file=>fd.append('files',file))
         try{const r=await api('/api/candidates/bulk-import',{method:'POST',body:fd})
           setMsg(`Bulk import: ${r.created.length} created, ${r.skipped.length} skipped, ${r.errors.length} errors. ${r.note}`)
         }catch(x:any){setMsg(x.message)}}}/></div>
   <div className="card overflow-x-auto">{(d||[]).length===0&&d?<p className="text-sm text-slate-500">No candidates match.</p>:
    <table><thead><tr><th></th><th>Candidate</th><th>Skills</th><th>Verified</th><th>Weighted</th><th>Stages</th><th>Assessment avg</th><th>Interview avg</th><th>Apps</th><th>Risk flags</th></tr></thead>
    <tbody>{(d||[]).map((c:any)=><tr key={c.id}><td><input type="checkbox" checked={sel.includes(c.id)}
      onChange={e=>setSel(e.target.checked?[...sel,c.id]:sel.filter(x=>x!==c.id))}/></td>
      <td><Link to={`/app/candidates/${c.id}`} className="font-bold text-indigo-700">{c.name}</Link>
        <br/><span className="text-slate-500">{c.headline||c.email}</span></td>
      <td>{c.skills.join(', ')}</td><td>{c.verified_skills.join(', ')||'—'}</td>
      <td><b>{c.weighted_score}</b></td><td>{(c.stages||[]).map((s:string)=><span key={s} className="badge mr-1">{s}</span>)}</td><td>{Math.round(c.assessment_avg)}</td><td>{Math.round(c.interview_avg)}</td><td>{c.applications}</td><td>{c.open_risk_flags}</td></tr>)}</tbody></table>}
    <button className="btn mt-3" disabled={sel.length<1} onClick={compare}><GitCompare size={16}/>Compare selected ({sel.length}) against latest job</button></div>
   {cmp&&<div className="card overflow-x-auto"><h2 className="font-bold mb-2">Comparison for {cmp.job?.title}</h2>
    <table><thead><tr><th>Candidate</th><th>Match</th><th>Skills /50</th><th>Evidence /20</th><th>Assessment /20</th><th>Interview /10</th><th>Matched</th><th>Missing</th></tr></thead>
    <tbody>{cmp.candidates.map((c:any)=><tr key={c.id}><td><b>{c.name}</b></td><td><b>{c.match?.score}</b></td>
      <td>{c.match?.breakdown.skills}</td><td>{c.match?.breakdown.evidence}</td><td>{c.match?.breakdown.assessment}</td><td>{c.match?.breakdown.interview}</td>
      <td>{c.match?.skill_match.join(', ')||'none'}</td><td>{c.match?.missing_requirements.join(', ')||'none'}</td></tr>)}</tbody></table>
    <div className="grid md:grid-cols-2 gap-4 mt-4">{cmp.candidates.map((c:any)=><div key={c.id}>
      <h3 className="font-bold">{c.name} · weighted {c.weighted_score}/100</h3>
      {Object.entries(c.radar||{}).map(([k,v]:any)=><ProgressBar key={k} value={v} label={k}/>)}</div>)}</div>
    {cmp.candidates.map((c:any)=><p key={c.id} className="text-xs text-slate-500 mt-2"><b>{c.name}:</b> {c.match?.explanation}</p>)}</div>}</div>}

function CandidateDetail(){const{id}=useParams();const[d,e]=useData(`/api/candidates/${id}`,[id])
  if(e)return <Err e={e}/>; if(!d)return <Loading d={null}/>
  return <div className="space-y-4"><Link to="/app/candidates" className="btn2"><ArrowLeft size={16}/>All candidates</Link>
   <div className="card"><h1 className="text-2xl font-bold">{d.name}</h1>
    <p className="text-slate-500">{d.profile.headline} · {d.profile.location} · {d.email}</p>
    <p className="text-sm mt-2">{d.profile.summary}</p>
    <div className="flex gap-2 flex-wrap mt-3">{d.skills.map((s:string)=>
      <span key={s} className={`badge ${d.verified_skills.includes(s)?'badge-green':''}`}>{s}{d.verified_skills.includes(s)?' ✓':''}</span>)}</div>
    <div className="grid md:grid-cols-4 gap-4 mt-4">
      <Stat label="Assessment avg" value={Math.round(d.assessment_avg)}/><Stat label="Interview avg" value={Math.round(d.interview_avg)}/>
      <Stat label="Verified evidence" value={d.evidence_verified}/><Stat label="Applications" value={d.applications.length}/></div></div>
   <div className="grid md:grid-cols-2 gap-4">
    <div className="card"><h2 className="font-bold mb-2">Projects</h2>{d.projects.length===0?<p className="text-sm text-slate-500">None listed.</p>:
      d.projects.map((p:any)=><div key={p.id} className="border-t py-2"><b>{p.name}</b><p className="text-sm text-slate-600">{p.description}</p>
      {p.url&&<a className="text-indigo-600 text-sm" href={p.url} target="_blank" rel="noreferrer">{p.url}</a>}</div>)}
      <h2 className="font-bold mt-4 mb-2">Certifications</h2>{d.certifications.length===0?<p className="text-sm text-slate-500">None listed.</p>:
      d.certifications.map((c:any)=><p key={c.id} className="text-sm border-t py-2">{c.name} {c.issuer} {c.year}</p>)}</div>
    <div className="card"><h2 className="font-bold mb-2">Applications</h2>{d.applications.length===0?<p className="text-sm text-slate-500">None yet.</p>:
      d.applications.map((a:any)=><div key={a.id} className="border-t py-2"><b>{a.job_title}</b> {statusBadge(a.status)}
        <p className="text-xs text-slate-500">Match {a.match_score}/100. {a.match_detail?.explanation||''}</p></div>)}</div>
   </div>
   <div className="grid md:grid-cols-2 gap-4">
    <div className="card"><h2 className="font-bold mb-2">Evidence</h2>{d.evidence.length===0?<p className="text-sm text-slate-500">None submitted.</p>:
      d.evidence.map((x:any)=><div key={x.id} className="border-t py-2"><b className="text-sm">{x.claim}</b> {statusBadge(x.status)}
        <p className="text-xs text-slate-500">{x.source_url||x.file_ref} · confidence {x.confidence}%</p></div>)}</div>
    <div className="card"><h2 className="font-bold mb-2">Interviews & assessments</h2>
      {d.interviews.map((x:any)=><p key={'i'+x.id} className="text-sm border-t py-2">{x.mode} {x.interview_type} {statusBadge(x.status)}<br/><span className="text-slate-500">{x.summary}</span></p>)}
      {d.assessments.map((x:any)=><p key={'a'+x.id} className="text-sm border-t py-2">Assessment score {x.reviewer_override??x.score}/{x.max_score}</p>)}
      {d.interviews.length===0&&d.assessments.length===0&&<p className="text-sm text-slate-500">None yet.</p>}</div>
   </div>
   {d.risk_flags.length>0&&<div className="card"><h2 className="font-bold mb-2">Open risk flags</h2>
     {d.risk_flags.map((f:any)=><p key={f.id} className="text-sm border-t py-2"><b>{f.flag_type}</b> ({f.severity}): {f.explanation}</p>)}
     <p className="text-xs text-slate-500 mt-2">Flags are prompts for human review, not proof of fraud.</p></div>}
   {d.career_twin?.skill_gaps?.length>0&&<div className="card"><h2 className="font-bold">Skill gaps</h2>
     <p className="text-sm">{d.career_twin.skill_gaps.join(', ')}</p></div>}</div>}

function Review(){const[ev,,loadEv]=useData('/api/evidence');const[iv]=useData('/api/interviews');const[flags,,loadFlags]=useData('/api/risk-flags')
  const[results,,loadRes]=useData('/api/assessments/results');const[msg,setMsg]=useState('')
  const review=async(id:number,decision:string)=>{await post(`/api/evidence/${id}/review`,{decision,note:'Reviewed in dashboard'});setMsg('Evidence decision saved. Candidate notified.');loadEv()}
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Evidence, Interview & Risk Review</h1>{msg&&<div className="card">{msg}</div>}
   <div className="card"><h2 className="font-bold">Evidence records</h2>{(ev||[]).length===0&&ev?<p className="text-sm text-slate-500">No evidence submitted yet.</p>:(ev||[]).map((x:any)=>
     <div key={x.id} className="border-t py-3"><b>{x.claim}</b> {statusBadge(x.status)}
      <p className="text-sm text-slate-600">Candidate #{x.candidate_id} · {x.source_url||x.file_ref} · confidence {x.confidence}% · {x.ai_analysis}</p>
      <div className="flex gap-2 mt-2 flex-wrap">{['verified','partially_verified','unverified','rejected'].map(dec=>
        <button key={dec} className="btn2" onClick={()=>review(x.id,dec)}>{dec.replaceAll('_',' ')}</button>)}</div></div>)}</div>
   <div className="card"><h2 className="font-bold">AI interview reports: watch answers, graphs & scores</h2>{(iv||[]).length===0&&iv?<p className="text-sm text-slate-500">No interviews yet.</p>:(iv||[]).map((x:any)=>
     <div key={x.id} className="border-t py-3"><b>{x.candidate_name}</b> · {x.mode} · {x.interview_type} · {statusBadge(x.status)}
      <p className="text-sm">{x.summary}</p><pre className="text-xs whitespace-pre-wrap bg-slate-50 p-3 rounded-lg">{x.transcript||'No transcript yet.'}</pre>
      <InterviewReport sessionId={x.id}/></div>)}</div>
   <div className="card"><h2 className="font-bold">Assessment results & reviewer override</h2>{(results||[]).length===0&&results?<p className="text-sm text-slate-500">No results yet.</p>:(results||[]).map((r:any)=>
     <div key={r.id} className="border-t py-2 flex justify-between"><span>Candidate #{r.candidate_id}: {r.reviewer_override??r.score}/{r.max_score}</span>
      <button className="btn2" onClick={async()=>{const v=prompt('Override score',String(r.score));if(v!==null){await post(`/api/assessments/results/${r.id}/override`,{score:Number(v),note:'Human reviewer override'});loadRes()}}}>Override</button></div>)}</div>
   <div className="card"><h2 className="font-bold">Risk / inconsistency flags (explainable, human review required)</h2>{(flags||[]).length===0&&flags?<p className="text-sm text-slate-500">No flags.</p>:(flags||[]).map((f:any)=>
     <div key={f.id} className="border-t py-3"><b>{f.flag_type}</b> <span className="badge">{f.severity} · {f.status}</span>
      <p className="text-sm">{f.explanation}</p><p className="text-xs text-slate-500">Evidence: {JSON.stringify(f.evidence)} · A flag is not proof of fraud.</p>
      <div className="flex gap-2 mt-2">{['reviewed','dismissed','confirmed'].map(dec=>
        <button key={dec} className="btn2" onClick={async()=>{await post(`/api/risk-flags/${f.id}/review`,{decision:dec,note:'Human review'});loadFlags()}}>{dec}</button>)}</div></div>)}</div></div>}

function Reports(){const[d,e]=useData('/api/reports/overview');const[msg,setMsg]=useState('')
  const exp=async(type:string)=>{try{await downloadCsv(type);setMsg(`${type} CSV downloaded.`)}catch(x:any){setMsg(x.message)}}
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Reports & Export</h1><Err e={e}/>{msg&&<div className="card">{msg}</div>}<Loading d={d}/>
   {d&&<><div className="grid md:grid-cols-4 gap-4">
     <Stat label="Total applications" value={d.total_applications}/><Stat label="Candidates" value={d.candidates}/>
     <Stat label="Open risk flags" value={d.open_risk_flags}/>
     <Stat label="Evidence records" value={Object.values(d.evidence_by_status).reduce((a:any,b:any)=>a+b,0)}/></div>
    <div className="grid md:grid-cols-2 gap-4">
      <BarChart data={d.pipeline} title="Pipeline by stage"/>
      <BarChart data={d.skill_demand} title="Skill demand (open jobs)"/>
      <BarChart data={d.skill_supply} title="Skill supply (candidates)"/>
      <BarChart data={d.evidence_by_status} title="Evidence by status"/>
    </div>
    <div className="grid md:grid-cols-2 gap-4">
      <div className="card"><h2 className="font-bold mb-2">Assessment averages</h2>
        {d.assessment_averages.map((a:any)=><div key={a.assessment} className="border-t py-2">
          <div className="flex justify-between text-sm"><span>{a.assessment}</span><b>{a.average_percent}%</b></div>
          <p className="text-xs text-slate-500">{a.submissions} submissions</p>
          <div className="bar-track mt-1"><div className="bar-fill" style={{width:`${a.average_percent}%`}}/></div></div>)}</div>
      <div className="card"><h2 className="font-bold mb-2">Applications per job</h2>
        {d.applications_per_job.map((j:any)=><p key={j.job} className="text-sm border-t py-2 flex justify-between"><span>{j.job}</span><b>{j.applications}</b></p>)}
        <h2 className="font-bold mt-4 mb-2">Interviews by status</h2>
        {Object.entries(d.interviews_by_status).map(([k,v]:any)=><p key={k} className="text-sm flex justify-between"><span className="capitalize">{k.replaceAll('_',' ')}</span><b>{v}</b></p>)}</div>
    </div>
    <div className="card"><h2 className="font-bold mb-3">Export CSV</h2>
      <div className="flex gap-2 flex-wrap">{['applications','candidates','jobs'].map(t=>
        <button key={t} className="btn" onClick={()=>exp(t)}><Download size={16}/>{t}.csv</button>)}</div>
      <p className="text-xs text-slate-500 mt-2">{d.note}</p></div></>}</div>}

function Admin(){const[stats]=useData('/api/admin/stats');const[users,,loadUsers]=useData('/api/admin/users')
  const[audit]=useData('/api/admin/audit-logs');const[settings]=useData('/api/admin/settings');const[report]=useData('/api/reports/overview')
  const[q,setQ]=useState('')
  const shown=(users||[]).filter((u:any)=>(u.full_name+' '+u.email+' '+u.role).toLowerCase().includes(q.toLowerCase()))
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Admin Console</h1>
   {stats&&<div className="grid md:grid-cols-3 gap-4">{Object.entries(stats).filter(([k])=>k!=='ai'&&k!=='role').map(([k,v]:any)=>
     <Stat key={k} label={k.replaceAll('_',' ')} value={v}/>)}</div>}
   {report&&<BarChart data={report.pipeline} title="Pipeline report"/>}
   <div className="card"><div className="flex justify-between items-center mb-2"><h2 className="font-bold">Users & recruiters</h2>
     <input className="input" style={{width:260}} placeholder="Search users…" value={q} onChange={e=>setQ(e.target.value)}/></div>
    <div className="overflow-x-auto"><table><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Active</th><th></th></tr></thead>
    <tbody>{shown.map((u:any)=><tr key={u.id}><td>{u.full_name}</td><td>{u.email}</td><td><span className="badge">{u.role}</span></td>
     <td>{u.is_active?'yes':'no'}</td><td><button className="btn2" onClick={async()=>{await post(`/api/admin/users/${u.id}/toggle`);loadUsers()}}>Toggle active</button></td></tr>)}</tbody></table></div></div>
   <div className="card"><h2 className="font-bold">AI configuration & platform settings</h2>
     <p className="text-sm">Engine: <b>{settings?.ai?.provider}</b> — {settings?.ai?.note}</p>
     <pre className="text-xs overflow-auto mt-2">{JSON.stringify(settings?.settings,null,2)}</pre></div>
   <div className="card"><h2 className="font-bold">Audit logs</h2><div className="overflow-x-auto">
    <table><thead><tr><th>When</th><th>User</th><th>Action</th><th>Detail</th></tr></thead>
    <tbody>{(audit||[]).slice(0,50).map((a:any)=><tr key={a.id}><td>{a.created_at?new Date(a.created_at).toLocaleString():''}</td><td>{a.user_id||'system'}</td><td>{a.action}</td><td>{a.detail}</td></tr>)}</tbody></table></div></div></div>}

function RadarChart({rows}:{rows:any[]}){
  const axes=['Match','Interview','Assessment','Evidence','Activity']
  const colors=['#4f46e5','#059669','#d97706','#db2777','#0284c7']
  const cx=130,cy=120,R=88
  const point=(i:number,v:number)=>{const a=-Math.PI/2+i*2*Math.PI/axes.length
    return `${cx+Math.cos(a)*R*Math.min(100,Math.max(0,v))/100},${cy+Math.sin(a)*R*Math.min(100,Math.max(0,v))/100}`}
  return <div className="card"><h2 className="font-bold mb-2">Radar comparison: top candidates</h2>
   {rows.length===0?<p className="text-sm text-slate-500">No ranked candidates yet.</p>:
   <div className="flex flex-wrap gap-4 items-center">
    <svg viewBox="0 0 260 240" className="w-64 max-w-full" role="img" aria-label="Radar chart comparing top candidates">
      {[25,50,75,100].map(r=><polygon key={r} fill="none" stroke="#e2e8f0"
        points={axes.map((_,i)=>point(i,r)).join(' ')}/>)}
      {axes.map((a,i)=>{const [x,y]=point(i,118).split(',').map(Number)
        return <text key={a} x={x} y={y} textAnchor="middle" fontSize="11" fill="#475569">{a}</text>})}
      {rows.slice(0,5).map((r:any,ri:number)=><polygon key={r.application_id}
        points={axes.map((a,i)=>point(i,r.radar?.[a]||0)).join(' ')}
        fill={colors[ri%colors.length]+'33'} stroke={colors[ri%colors.length]} strokeWidth="2"/>)}
    </svg>
    <div className="space-y-2 text-sm">{rows.slice(0,5).map((r:any,ri:number)=>
      <p key={r.application_id}><span className="badge" style={{background:colors[ri%colors.length],color:'#fff'}}>{ri+1}</span>
      {' '}<b>{r.candidate_name}</b> weighted {r.weighted_score}/100</p>)}
      <p className="text-xs text-slate-500">Axes: match, interview quality, assessment, evidence, activity. Human review required.</p>
    </div></div>}</div>}

function Ranking(){const[jobs]=useData('/api/jobs');const[f,setF]=useState({job_id:'',stage:'',skill:'',q:'',sort:'weighted'})
  const qs=new URLSearchParams(Object.entries(f).filter(([,v])=>v) as any).toString()
  const[d,e]=useData(`/api/ranking${qs?'?'+qs:''}`,[qs])
  return <div className="space-y-4"><h1 className="text-2xl font-bold flex gap-2"><Trophy/>Candidate Ranking Leaderboard</h1>
   <Err e={e}/><p className="text-sm text-slate-600">{d?.formula} {d?.note}</p>
   <div className="card grid md:grid-cols-5 gap-3">
     <select className="input" aria-label="Job" value={f.job_id} onChange={e=>setF({...f,job_id:e.target.value})}>
       <option value="">All jobs</option>{(jobs||[]).map((j:any)=><option key={j.id} value={j.id}>{j.title}</option>)}</select>
     <select className="input" aria-label="Stage" value={f.stage} onChange={e=>setF({...f,stage:e.target.value})}>
       <option value="">All stages</option>{STAGES.map(s=><option key={s}>{s}</option>)}</select>
     <input className="input" placeholder="Skill filter" value={f.skill} onChange={e=>setF({...f,skill:e.target.value})}/>
     <input className="input" placeholder="Search name or skill" value={f.q} onChange={e=>setF({...f,q:e.target.value})}/>
     <select className="input" aria-label="Sort" value={f.sort} onChange={e=>setF({...f,sort:e.target.value})}>
       <option value="weighted">Sort: weighted score</option><option value="match">Sort: resume match</option>
       <option value="interview">Sort: interview quality</option><option value="name">Sort: name</option></select></div>
   <RadarChart rows={(d?.ranking||[]).filter((r:any,i:number,arr:any[])=>arr.findIndex((x:any)=>x.candidate_id===r.candidate_id)===i)}/>
   <div className="card overflow-x-auto"><h2 className="font-bold mb-2">Leaderboard ({d?.count??0})</h2>
    {(d?.ranking||[]).length===0&&d?<p className="text-sm text-slate-500">No applications match these filters.</p>:
    <table><thead><tr><th>Rank</th><th>Candidate</th><th>Job / stage</th><th>Weighted</th><th>Breakdown (points)</th><th>Integrity</th></tr></thead>
    <tbody>{(d?.ranking||[]).map((r:any)=><tr key={r.application_id}>
      <td><span className={`badge ${r.rank<=3?'badge-green':''}`}>#{r.rank}</span></td>
      <td><Link to={`/app/candidates/${r.candidate_id}`} className="font-bold text-indigo-700">{r.candidate_name}</Link>
        <br/><span className="text-slate-500 text-xs">{r.skills.join(', ')}</span></td>
      <td>{r.job_title}<br/>{statusBadge(r.stage)}</td>
      <td><b>{r.weighted_score}/100</b><div className="bar-track mt-1" style={{width:110}}>
        <div className="bar-fill" style={{width:`${r.weighted_score}%`}}/></div></td>
      <td className="text-xs">{Object.entries(r.breakdown).map(([k,v]:any)=>
        <span key={k} className="badge mr-1 mb-1">{k} {v.points}/{v.weight}</span>)}</td>
      <td>{r.integrity_level==='none'?<span className="badge badge-green">none</span>
        :<span className="badge badge-amber">{r.integrity_level} attention</span>}</td></tr>)}</tbody></table>}
   </div></div>}

function Analytics(){const[d,e]=useData('/api/analytics')
  return <div className="space-y-4"><h1 className="text-2xl font-bold">Hiring Analytics</h1><Err e={e}/><Loading d={d}/>
   {d&&<><div className="grid md:grid-cols-4 gap-4">
     <Stat label="Total applications" value={d.total_applications}/>
     <Stat label="Avg resume match" value={d.avg_match_score}/>
     <Stat label="Time to hire estimate (days)" value={d.time_to_hire_days_estimate??'—'} sub={d.time_to_hire_note}/>
     <Stat label="Interview completion" value={`${d.interview_completion.rate_percent}%`}
       sub={`${d.interview_completion.completed} of ${d.interview_completion.started} completed · ${d.interview_completion.practice_sessions} practice`}/></div>
    <div className="card"><h2 className="font-bold mb-3">Funnel conversion</h2>
      {d.funnel.map((x:any)=><div key={x.stage} className="mb-2">
        <div className="flex justify-between text-sm"><span className="capitalize">{x.stage}</span>
        <b>{x.count} · {x.percent_of_total}%{x.conversion_from_previous!==null?` · ${x.conversion_from_previous}% of previous`:''}</b></div>
        <div className="bar-track"><div className="bar-fill" style={{width:`${x.percent_of_total}%`}}/></div></div>)}</div>
    <div className="grid md:grid-cols-2 gap-4">
      <div className="card overflow-x-auto"><h2 className="font-bold mb-2">Skill demand vs supply</h2>
        <table><thead><tr><th>Skill</th><th>Demand (jobs)</th><th>Supply (candidates)</th><th>Gap</th></tr></thead>
        <tbody>{d.skill_demand_vs_supply.map((x:any)=><tr key={x.skill}><td><b>{x.skill}</b></td>
          <td>{x.demand}</td><td>{x.supply}</td>
          <td>{x.gap>0?<span className="badge badge-red">short {x.gap}</span>:<span className="badge badge-green">covered</span>}</td></tr>)}</tbody></table></div>
      <BarChart data={d.applications_by_day} title="Applications by day (last 14 days with data)"/>
    </div><p className="text-xs text-slate-500">{d.note}</p></>}</div>}

function Scheduling(){const user=JSON.parse(localStorage.getItem('iv_user')||'{}')
  const[d,e,load]=useData('/api/schedules');const[msg,setMsg]=useState('')
  const[f,setF]=useState({starts_at:'',duration_min:30,note:'Human interview',meeting_note:'Video call link shared after booking.'})
  const act=async(fn:()=>Promise<any>,ok:string)=>{try{await fn();setMsg(ok);load()}catch(x:any){setMsg(x.message)}}
  return <div className="space-y-4"><h1 className="text-2xl font-bold flex gap-2"><Calendar/>Interview Scheduling</h1>
   <Err e={e}/>{msg&&<div className="card">{msg}</div>}
   {user.role!=='candidate'&&<div className="card space-y-3"><h2 className="font-bold">Create an open slot</h2>
     <div className="grid md:grid-cols-3 gap-3">
       <input className="input" type="datetime-local" aria-label="Slot date and time" value={f.starts_at}
         onChange={e=>setF({...f,starts_at:e.target.value})}/>
       <input className="input" type="number" aria-label="Duration minutes" value={f.duration_min}
         onChange={e=>setF({...f,duration_min:Number(e.target.value)})}/>
       <input className="input" placeholder="Note" value={f.note} onChange={e=>setF({...f,note:e.target.value})}/></div>
     <button className="btn" disabled={!f.starts_at}
       onClick={()=>act(()=>post('/api/schedules',{...f,starts_at:new Date(f.starts_at).toISOString()}),'Slot created. Candidates can book it.')}>
       Create slot</button></div>}
   {(d||[]).length===0&&d?<Empty text="No interview slots yet."/>:
   <div className="space-y-3">{(d||[]).map((x:any)=><div className="card flex flex-wrap justify-between gap-3" key={x.id}>
     <div><b>{new Date(x.starts_at).toLocaleString()}</b> <span className="text-slate-500">({x.timezone})</span> {statusBadge(x.status)}
       <p className="text-sm text-slate-600">{x.duration_min} minutes · {x.note}
       {x.candidate_name?` · Candidate: ${x.candidate_name}`:''}{x.job_title?` · ${x.job_title}`:''}</p>
       <p className="text-xs text-slate-500">{x.meeting_note}</p></div>
     <div className="flex gap-2 flex-wrap items-start">
       {user.role==='candidate'&&x.status==='open'&&
         <button className="btn" onClick={()=>act(()=>post(`/api/schedules/${x.id}/book`),'Slot booked. See notifications and outbox log.')}>Book this slot</button>}
       {x.status!=='cancelled'&&<>
         <button className="btn2" onClick={()=>{const v=prompt('New date/time (YYYY-MM-DDTHH:MM)',x.starts_at.slice(0,16))
           if(v)act(()=>post(`/api/schedules/${x.id}/reschedule`,{starts_at:new Date(v).toISOString()}),'Interview rescheduled. Other side notified.')}}>Reschedule</button>
         <button className="btn2" onClick={()=>act(()=>post(`/api/schedules/${x.id}/cancel`),'Interview cancelled. Other side notified.')}>Cancel</button></>}
     </div></div>)}</div>}</div>}

function Practice(){const[open,setOpen]=useState(false)
  return <div className="space-y-4"><h1 className="text-2xl font-bold flex gap-2"><Target/>Practice AI Interview</h1>
   <div className="card space-y-3">
     <p className="text-sm text-slate-600">Practice the exact video interview flow before a real application:
       question preview countdown, camera recording, spoken or typed answers, a dynamic follow-up after
       every answer, activity feedback and a full report. Practice results stay with you and are
       <b> not sent to recruiters</b>.</p>
     {!open&&<button className="btn" onClick={()=>setOpen(true)}><Play size={16}/>Start practice interview</button>}
   </div>
   {open&&<ApplyInterview job={{title:'Practice'}} practice onClose={()=>setOpen(false)} onDone={()=>{}}/>}
  </div>}


export default function App(){
  return <div>
   <header className="bg-white border-b"><div className="max-w-6xl mx-auto px-6 py-3 flex justify-between items-center">
    <Link to="/" className="font-extrabold flex gap-2"><Brain className="text-indigo-600"/>IntelliView AI</Link>
    <nav className="flex gap-4 text-sm font-medium"><Link to="/">Home</Link><Link to="/login">Login</Link><Link to="/register">Register</Link><Link to="/app">Dashboard</Link></nav>
   </div></header>
   <Routes><Route path="/" element={<Landing/>}/><Route path="/login" element={<Auth mode="login"/>}/>
    <Route path="/register" element={<Auth mode="register"/>}/><Route path="/app/*" element={<Shell/>}/>
    <Route path="*" element={<div className="max-w-6xl mx-auto px-6 py-16"><Empty text="Page not found."/></div>}/></Routes>
   <footer className="text-center text-sm text-slate-500 py-8">IntelliView AI · Evidence-based hiring with human decisions · No facial/emotion/personality scoring</footer>
  </div>}
