import os, re, json, hashlib, secrets, subprocess, sys, tempfile, csv, io
from datetime import datetime, timezone, timedelta
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Request, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy import create_engine, func
from sqlalchemy.orm import sessionmaker, Session
import jwt
from . import models as M
from .ai_engine import provider_status, extract_jd_terms, skill_confidence, is_dictionary_skill, agent_questions, agent_followup, evaluate_answer, interview_questions, generate_job_description, match_candidate, risk_checks, career_roadmap, apply_interview_questions, activity_score, interview_report, dynamic_followup, integrity_assessment, weighted_score
from .resume_parser import extract_text, parse_resume

BASE = Path(__file__).resolve().parents[2]
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", BASE/"uploads")); UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
DB_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE/'intelliview.db'}")
engine = create_engine(DB_URL, connect_args={"check_same_thread": False} if DB_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, autoflush=False)
SECRET = os.getenv("JWT_SECRET", "dev-only-change-me-intelliview")
MAX_UPLOAD = int(os.getenv("MAX_UPLOAD_MB","10"))*1024*1024

app = FastAPI(title="IntelliView AI", version="1.3.0")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS","http://localhost:5173,http://127.0.0.1:5173").split(","),
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

def db():
    s=SessionLocal()
    try: yield s
    finally: s.close()

def hash_pw(pw): 
    salt=secrets.token_hex(16); return salt+"$"+hashlib.pbkdf2_hmac("sha256",pw.encode(),bytes.fromhex(salt),120000).hex()
def verify_pw(pw, stored):
    try:
        salt,h=stored.split("$"); return secrets.compare_digest(hashlib.pbkdf2_hmac("sha256",pw.encode(),bytes.fromhex(salt),120000).hex(),h)
    except Exception: return False
def token(user):
    return jwt.encode({"sub":str(user.id),"role":user.role,"exp":datetime.now(timezone.utc)+timedelta(days=7)},SECRET,algorithm="HS256")
def current_user(request: Request, s: Session=Depends(db)):
    auth=request.headers.get("authorization","")
    if not auth.startswith("Bearer "): raise HTTPException(401,"Login required")
    try: payload=jwt.decode(auth[7:],SECRET,algorithms=["HS256"])
    except Exception: raise HTTPException(401,"Invalid or expired token")
    u=s.get(M.User,int(payload["sub"]))
    if not u or not u.is_active: raise HTTPException(401,"User not found or inactive")
    return u
def require(*roles):
    def dep(u=Depends(current_user)):
        if u.role not in roles: raise HTTPException(403,f"Requires role: {', '.join(roles)}")
        return u
    return dep
def learn_skills(s,skills,source):
    """Dictionary grows: custom/unknown skills seen in jobs and resumes are
    remembered (PlatformSetting skill_dictionary) with source and count."""
    row=s.query(M.PlatformSetting).filter_by(key="skill_dictionary").first()
    data=dict(row.value or {}) if row else {}
    changed=False
    for sk in skills or []:
        name=str(sk).strip()
        if not name or is_dictionary_skill(name): continue
        key=name.lower()
        entry=data.get(key,{"name":name,"sources":[],"count":0})
        if source not in entry["sources"]: entry["sources"].append(source)
        entry["count"]=entry.get("count",0)+1; data[key]=entry; changed=True
    if changed:
        if row: row.value=data
        else: s.add(M.PlatformSetting(key="skill_dictionary",value=data))
    return data
def audit(s,user_id,action,detail=""):
    s.add(M.AuditLog(user_id=user_id,action=action,detail=str(detail)[:500]))
def notify(s,user_id,title,body=""):
    s.add(M.Notification(user_id=user_id,title=title,body=body))
    # v1.3 email-style outbox log (no SMTP configured: logged, not sent)
    u=s.get(M.User,user_id)
    s.add(M.EmailOutbox(user_id=user_id,to_email=(u.email if u else ""),subject=title,body=body,
        event="notification",status="logged_not_sent"))
def notify_recruiters(s,title,body=""):
    for r in s.query(M.User).filter_by(role="recruiter",is_active=True).all():
        notify(s,r.id,title,body)
def user_out(u): return {"id":u.id,"email":u.email,"full_name":u.full_name,"role":u.role,"is_active":u.is_active}
def row_out(r, fields=None):
    def conv(v): return v.isoformat() if isinstance(v,datetime) else v
    if fields: return {f:conv(getattr(r,f)) for f in fields}
    return {c.name:conv(getattr(r,c.name)) for c in r.__table__.columns if c.name!="password_hash"}

class AuthIn(BaseModel): email:str; password:str; full_name:str=""; role:str="candidate"
class LoginIn(BaseModel): email:str; password:str
class ProfileIn(BaseModel): headline:str=""; phone:str=""; location:str=""; summary:str=""; education:list=[]; experience:list=[]
class CompanyIn(BaseModel): name:str=""; website:str=""; industry:str=""; description:str=""; title:str=""
class JobIn(BaseModel): title:str; description:str=""; required_skills:list=[]; experience_level:str="Mid"; qualifications:str=""; responsibilities:str=""; assessment_criteria:str=""; location:str="Remote"; status:str="published"
class JobGenIn(BaseModel): title:str; required_skills:list=[]; experience_level:str="Mid"
class ApplyIn(BaseModel): cover_note:str=""
class StatusIn(BaseModel): status:str; note:str=""
class EvidenceIn(BaseModel): claim:str; evidence_type:str="url"; source_url:str=""; consent:bool=False
class ReviewIn(BaseModel): decision:str; note:str=""
class MessageIn(BaseModel): content:str
class InterviewStartIn(BaseModel): mode:str="voice"; interview_type:str="technical"; job_id:int|None=None; consent:bool=False
class AnswerIn(BaseModel): answer:str; activity:dict={}; duration_sec:float=0; integrity:dict={}
class AssessmentIn(BaseModel): title:str; role_target:str=""; description:str=""; questions:list=[]
class SubmitIn(BaseModel): answers:dict={}
class OverrideIn(BaseModel): score:float; note:str=""
class ExtractedIn(BaseModel): data:dict
class SettingIn(BaseModel): key:str; value:dict={}
class AccountIn(BaseModel): full_name:str=""; current_password:str=""; new_password:str=""

def get_extracted(s,candidate_id):
    r=s.query(M.ExtractedResumeData).filter_by(candidate_id=candidate_id).order_by(M.ExtractedResumeData.id.desc()).first()
    return r.data if r else {}
def sync_candidate_records(s,user,data):
    s.query(M.CandidateSkill).filter_by(candidate_id=user.id).delete()
    for sk in data.get("skills") or []:
        s.add(M.CandidateSkill(candidate_id=user.id,name=str(sk),source="resume"))
    s.query(M.Project).filter_by(candidate_id=user.id).delete()
    for p in data.get("projects") or []:
        if isinstance(p,dict): s.add(M.Project(candidate_id=user.id,name=p.get("name","Project"),description=p.get("description",""),url=p.get("url","")))
        else: s.add(M.Project(candidate_id=user.id,name=str(p)[:200],description=str(p)))
    s.query(M.Certification).filter_by(candidate_id=user.id).delete()
    for c in data.get("certifications") or []:
        s.add(M.Certification(candidate_id=user.id,name=(c.get("name") if isinstance(c,dict) else str(c))[:200]))
    prof=s.query(M.CandidateProfile).filter_by(user_id=user.id).first()
    if not prof: prof=M.CandidateProfile(user_id=user.id); s.add(prof)
    prof.phone=data.get("phone",prof.phone); prof.summary=data.get("summary",prof.summary)
    prof.education=data.get("education",[]); prof.experience=data.get("experience",[])
    if data.get("name") and not user.full_name: user.full_name=data["name"]
def refresh_risk_flags(s,candidate_id):
    data=get_extracted(s,candidate_id)
    answers=" ".join(a.answer for a in s.query(M.InterviewAnswer).join(M.InterviewSession,M.InterviewAnswer.session_id==M.InterviewSession.id).filter(M.InterviewSession.candidate_id==candidate_id).all())
    existing={(f.flag_type,f.explanation) for f in s.query(M.RiskFlag).filter_by(candidate_id=candidate_id).all()}
    for f in risk_checks(data,answers):
        if (f["flag_type"],f["explanation"]) not in existing:
            s.add(M.RiskFlag(candidate_id=candidate_id,**f))
def update_career_twin(s,candidate_id,reason="update"):
    data=get_extracted(s,candidate_id)
    skills=[r.name for r in s.query(M.CandidateSkill).filter_by(candidate_id=candidate_id).all()]
    verified=[r.name for r in s.query(M.CandidateSkill).filter_by(candidate_id=candidate_id,verified=True).all()]
    evidence=s.query(M.EvidenceRecord).filter_by(candidate_id=candidate_id).all()
    interviews=s.query(M.InterviewSession).filter_by(candidate_id=candidate_id,status="completed").all()
    results=s.query(M.AssessmentResult).filter_by(candidate_id=candidate_id).all()
    apps=s.query(M.Application).filter_by(candidate_id=candidate_id).all()
    gaps=[]; target_jobs=[]
    for a in apps:
        job=s.get(M.Job,a.job_id)
        if job:
            target_jobs.append(job.title)
            gaps += [x for x in (job.required_skills or []) if x.lower() not in {k.lower() for k in skills}]
    twin_data={"profile":data,"skills":skills,"verified_skills":verified,
      "projects":[row_out(p) for p in s.query(M.Project).filter_by(candidate_id=candidate_id).all()],
      "certifications":[row_out(c) for c in s.query(M.Certification).filter_by(candidate_id=candidate_id).all()],
      "evidence":[{"claim":e.claim,"status":e.status,"confidence":e.confidence} for e in evidence],
      "interviews":[{"mode":i.mode,"type":i.interview_type,"summary":i.summary,"evaluation":i.evaluation} for i in interviews],
      "assessments":[{"score":r.reviewer_override if r.reviewer_override is not None else r.score,"max_score":r.max_score} for r in results],
      "applications":[{"job_id":a.job_id,"status":a.status,"match_score":a.match_score} for a in apps],
      "skill_gaps":sorted(set(gaps)),"target_jobs":sorted(set(target_jobs)),
      "roadmap":career_roadmap(sorted(set(gaps)),sorted(set(target_jobs))),
      "risk_flags_open":s.query(M.RiskFlag).filter_by(candidate_id=candidate_id,status="open").count()}
    twin=s.query(M.CareerTwin).filter_by(candidate_id=candidate_id).first()
    if not twin: twin=M.CareerTwin(candidate_id=candidate_id,data={},history=[]); s.add(twin); s.flush()
    hist=list(twin.history or []); hist.append({"at":datetime.now(timezone.utc).isoformat(),"reason":reason,
        "skills":len(skills),"evidence":len(evidence),"interviews":len(interviews),"assessments":len(results)})
    twin.data=twin_data; twin.history=hist[-50:]
    s.query(M.CareerRecommendation).filter_by(candidate_id=candidate_id).delete()
    for step in career_roadmap(sorted(set(gaps)),sorted(set(target_jobs))):
        s.add(M.CareerRecommendation(candidate_id=candidate_id,title=f"Step {step['step']}: Learn {step['skill']}",
            detail=f"{step['why']} {step['action']} Evidence to submit: {step['evidence_to_submit']}",priority="high"))
    if not verified:
        s.add(M.CareerRecommendation(candidate_id=candidate_id,title="Verify your top skill",detail="Submit GitHub, portfolio, certificate or work-sample evidence for your strongest skill.",priority="medium"))
    if not interviews:
        s.add(M.CareerRecommendation(candidate_id=candidate_id,title="Complete an AI interview",detail="A voice or video interview adds evaluated evidence to your Career Twin.",priority="medium"))
    return twin

def ensure_columns():
    # Lightweight SQLite migration for columns added after first release.
    from sqlalchemy import inspect, text
    insp=inspect(engine)
    wanted={"applications":{"interview_session_id":"INTEGER"},
      "jobs":{"retake_limit":"INTEGER DEFAULT 1","question_preview_seconds":"INTEGER DEFAULT 10","followups_enabled":"BOOLEAN DEFAULT 1"},
      "interview_sessions":{"application_id":"INTEGER","is_practice":"BOOLEAN DEFAULT 0","integrity":"JSON DEFAULT '{}'","attempt_number":"INTEGER DEFAULT 1","retake_of_id":"INTEGER"},
      "interview_questions":{"kind":"VARCHAR DEFAULT ''","skill":"VARCHAR DEFAULT ''","parent_question_id":"INTEGER","why":"TEXT DEFAULT ''"},
      "interview_answers":{"activity":"JSON DEFAULT '{}'","duration_sec":"FLOAT DEFAULT 0","recording_ref":"VARCHAR DEFAULT ''","integrity":"JSON DEFAULT '{}'"},
      "video_recordings":{"question_id":"INTEGER"}}
    with engine.begin() as conn:
        for table, cols in wanted.items():
            if table not in insp.get_table_names(): continue
            have={c["name"] for c in insp.get_columns(table)}
            for col, ddl in cols.items():
                if col not in have: conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}"))

@app.on_event("startup")
def startup():
    M.Base.metadata.create_all(engine); ensure_columns()
    s=SessionLocal()
    try:
        if not s.query(M.User).first():
            seed(s)
        seed_v13(s)
    finally: s.close()

def seed(s):
    demo=[("candidate@intelliview.demo","Demo Candidate","candidate"),
          ("recruiter@intelliview.demo","Demo Recruiter","recruiter"),
          ("admin@intelliview.demo","Demo Admin","admin")]
    users={}
    for email,name,role in demo:
        u=M.User(email=email,password_hash=hash_pw("Demo@12345"),full_name=name,role=role); s.add(u); s.flush(); users[role]=u
    comp=M.Company(name="IntelliView Demo Company",industry="Technology",description="Demo company for local evaluation."); s.add(comp); s.flush()
    s.add(M.RecruiterProfile(user_id=users["recruiter"].id,company_id=comp.id,title="Talent Lead"))
    s.add(M.CandidateProfile(user_id=users["candidate"].id,headline="React and Python Developer",location="Lahore, Pakistan",
        summary="Demo candidate profile. Upload a real resume to replace this data.",
        education=["BS Computer Science, Demo University, 2022"],experience=["Frontend Developer, Demo Studio, 2022-2025"]))
    for sk in ["React","Python","TypeScript","SQL"]:
        s.add(M.CandidateSkill(candidate_id=users["candidate"].id,name=sk,proficiency=70,source="seed"))
    s.add(M.Project(candidate_id=users["candidate"].id,name="Demo Portfolio",description="Sample project record",url="https://example.com"))
    job=M.Job(recruiter_id=users["recruiter"].id,company_id=comp.id,title="Frontend React Developer",
        description="Build accessible React interfaces, integrate REST APIs, and write tested TypeScript.",
        required_skills=["React","TypeScript","REST API","Testing"],experience_level="Mid",location="Remote",
        qualifications="Evidence of React projects",responsibilities="Ship UI features with tests",
        assessment_criteria="Assessment, evidence review and human interview")
    s.add(job)
    a=M.Assessment(creator_id=users["recruiter"].id,title="React and Problem Solving Assessment",role_target="Frontend Developer",
        description="MCQ, short answer and a coding explanation task. Code is evaluated statically, never executed on the server.")
    s.add(a); s.flush()
    qs=[("mcq","In React, what does useEffect primarily handle?",["Side effects","Routing only","Database storage","CSS compilation"],"Side effects","React",10),
        ("mcq","Which HTTP method is normally used to create a resource?",["GET","POST","HEAD","OPTIONS"],"POST","REST API",10),
        ("short","Explain how you would debug a slow React page. Mention at least two concrete checks.",[],"","React",20),
        ("coding","Write a JavaScript function sumEven(numbers) that returns the sum of even numbers. Paste code only; it will be evaluated statically, not executed.",[],"","JavaScript",20),
        ("behavioral","Describe a time you received critical feedback and what you changed.",[],"","Communication",10)]
    for qtype,q,opts,correct,skill,pts in qs:
        s.add(M.AssessmentQuestion(assessment_id=a.id,qtype=qtype,question=q,options=opts,correct_answer=correct,skill=skill,points=pts))
    # Richer demo data so dashboards, pipeline and reports look alive.
    extra_candidates=[
      ("ayesha@intelliview.demo","Ayesha Khan","Python Backend Developer","Karachi, Pakistan",
       ["Python","FastAPI","PostgreSQL","Docker","REST API"],["REST API for a school management system","Data cleaning toolkit"]),
      ("bilal@intelliview.demo","Bilal Ahmed","Data Analyst","Islamabad, Pakistan",
       ["SQL","Excel","Power BI","Python","Data Analysis"],["Sales dashboard in Power BI","Customer churn analysis"]),
      ("fatima@intelliview.demo","Fatima Noor","UI/UX Designer","Lahore, Pakistan",
       ["Figma","UI/UX","HTML","CSS","Communication"],["Mobile banking app redesign","E-commerce checkout flow"]),
      ("usman@intelliview.demo","Usman Ali","Full Stack Developer","Remote",
       ["JavaScript","Node","React","MongoDB","Git"],["Task manager web app","Chat application with websockets"])]
    extra_users=[]
    for email,name,headline,loc,skills,projects in extra_candidates:
        cu=M.User(email=email,password_hash=hash_pw("Demo@12345"),full_name=name,role="candidate")
        s.add(cu); s.flush(); extra_users.append(cu)
        s.add(M.CandidateProfile(user_id=cu.id,headline=headline,location=loc,
            summary=f"Demo candidate: {headline}. Seeded sample data for local evaluation.",
            education=["BS, Demo University, 2021"],experience=[f"{headline}, Demo Company, 2021-2025"]))
        for sk in skills:
            s.add(M.CandidateSkill(candidate_id=cu.id,name=sk,proficiency=65,source="seed",
                                   verified=(sk==skills[0])))
        for pr in projects:
            s.add(M.Project(candidate_id=cu.id,name=pr,description=f"Sample project: {pr}",url="https://example.com"))
    extra_jobs=[
      ("Python Backend Developer",["Python","FastAPI","PostgreSQL","Docker"],"Mid","Remote",
       "Build and maintain FastAPI services with PostgreSQL, tested endpoints and Docker deployment."),
      ("Data Analyst",["SQL","Excel","Power BI","Data Analysis"],"Entry","Islamabad, Pakistan",
       "Turn raw data into clear dashboards and weekly insight reports for the business team."),
      ("UI/UX Designer",["Figma","UI/UX","HTML","CSS"],"Mid","Lahore, Pakistan",
       "Design accessible product interfaces in Figma and hand off clean specs to developers.")]
    seeded_jobs=[job]
    for title,skills,level,loc,desc in extra_jobs:
        j=M.Job(recruiter_id=users["recruiter"].id,company_id=comp.id,title=title,description=desc,
            required_skills=skills,experience_level=level,location=loc,
            qualifications="Evidence of relevant work",responsibilities="Deliver with quality and documentation",
            assessment_criteria="Assessment, evidence review and human interview")
        s.add(j); s.flush(); seeded_jobs.append(j)
    s.flush()
    stages=["screening","interview","assessment","applied","offer"]
    demo_apps=[(users["candidate"],seeded_jobs[0],"screening"),
               (extra_users[0],seeded_jobs[1],"interview"),
               (extra_users[1],seeded_jobs[2],"assessment"),
               (extra_users[2],seeded_jobs[3],"applied"),
               (extra_users[3],seeded_jobs[0],"offer"),
               (extra_users[0],seeded_jobs[0],"applied")]
    for cand,job_row,stage in demo_apps:
        snap={"skills":[x.name for x in s.query(M.CandidateSkill).filter_by(candidate_id=cand.id).all()],
              "verified_skills":[x.name for x in s.query(M.CandidateSkill).filter_by(candidate_id=cand.id,verified=True).all()],
              "evidence_verified":0,"assessment_avg":0,"interview_avg":0}
        m=match_candidate(row_out(job_row),snap)
        s.add(M.Application(job_id=job_row.id,candidate_id=cand.id,status=stage,
                            match_score=m["score"],match_detail=m,cover_note="Seeded demo application."))
    s.add(M.EvidenceRecord(candidate_id=extra_users[0].id,claim="Python skill from REST API project",
        evidence_type="github",source_url="https://example.com",consent=True,status="verified",
        ai_analysis="Demo verified evidence.",observations=["Seeded demo record."],confidence=90,
        reviewer_decision="verified"))
    s.add(M.EvidenceRecord(candidate_id=users["candidate"].id,claim="React skill from Demo Portfolio",
        evidence_type="portfolio",source_url="https://example.com",consent=True,status="under_review",
        ai_analysis="Local evidence triage only; not independently verified yet.",
        observations=["Seeded demo record awaiting review."],confidence=35))
    s.add(M.PlatformSetting(key="ai",value=provider_status()))
    s.add(M.PlatformSetting(key="recording_retention_days",value={"days":90}))
    for u in users.values(): notify(s,u.id,"Welcome to IntelliView AI","Demo account ready. Change demo passwords before any real deployment.")
    audit(s,None,"seed","Demo accounts, company, job and assessment created")
    s.commit()
    update_career_twin(s,users["candidate"].id,"seed"); s.commit()

@app.get("/api/health")
def health(s:Session=Depends(db)):
    return {"status":"ok","service":"IntelliView AI","ai":provider_status(),
            "users":s.query(M.User).count(),"jobs":s.query(M.Job).count(),"database":DB_URL.split("://")[0]}
@app.post("/api/auth/register")
def register(body:AuthIn,s:Session=Depends(db)):
    if body.role not in ("candidate","recruiter"): raise HTTPException(400,"Self-registration is for candidate or recruiter")
    if len(body.password)<8: raise HTTPException(400,"Password must be at least 8 characters")
    if s.query(M.User).filter_by(email=body.email.lower()).first(): raise HTTPException(409,"Email already registered")
    u=M.User(email=body.email.lower(),password_hash=hash_pw(body.password),full_name=body.full_name,role=body.role)
    s.add(u); s.flush()
    if body.role=="candidate": s.add(M.CandidateProfile(user_id=u.id))
    else:
        comp=M.Company(name=""); s.add(comp); s.flush(); s.add(M.RecruiterProfile(user_id=u.id,company_id=comp.id))
    audit(s,u.id,"register",body.role); notify(s,u.id,"Welcome to IntelliView AI","Complete your profile to get started.")
    s.commit(); return {"token":token(u),"user":user_out(u)}
@app.post("/api/auth/login")
def login(body:LoginIn,s:Session=Depends(db)):
    u=s.query(M.User).filter_by(email=body.email.lower()).first()
    if not u or not verify_pw(body.password,u.password_hash): raise HTTPException(401,"Invalid email or password")
    audit(s,u.id,"login"); s.commit(); return {"token":token(u),"user":user_out(u)}
@app.get("/api/auth/me")
def me(u=Depends(current_user)): return user_out(u)

@app.get("/api/profile")
def get_profile(u=Depends(current_user),s:Session=Depends(db)):
    if u.role=="candidate":
        p=s.query(M.CandidateProfile).filter_by(user_id=u.id).first()
        return {"user":user_out(u),"profile":row_out(p) if p else {},"extracted":get_extracted(s,u.id)}
    if u.role=="recruiter":
        p=s.query(M.RecruiterProfile).filter_by(user_id=u.id).first()
        comp=s.get(M.Company,p.company_id) if p and p.company_id else None
        return {"user":user_out(u),"profile":row_out(p) if p else {},"company":row_out(comp) if comp else {}}
    return {"user":user_out(u)}
@app.put("/api/profile/candidate")
def put_candidate(body:ProfileIn,u=Depends(require("candidate")),s:Session=Depends(db)):
    p=s.query(M.CandidateProfile).filter_by(user_id=u.id).first() or M.CandidateProfile(user_id=u.id)
    for k,v in body.model_dump().items(): setattr(p,k,v)
    s.add(p); audit(s,u.id,"profile_update"); s.commit(); update_career_twin(s,u.id,"profile"); s.commit()
    return row_out(p)
@app.put("/api/profile/company")
def put_company(body:CompanyIn,u=Depends(require("recruiter")),s:Session=Depends(db)):
    p=s.query(M.RecruiterProfile).filter_by(user_id=u.id).first()
    if not p: p=M.RecruiterProfile(user_id=u.id); s.add(p); s.flush()
    comp=s.get(M.Company,p.company_id) if p.company_id else M.Company()
    for k in ("name","website","industry","description"): setattr(comp,k,getattr(body,k))
    s.add(comp); s.flush(); p.company_id=comp.id; p.title=body.title
    audit(s,u.id,"company_update",comp.name); s.commit(); return row_out(comp)

async def save_upload(file:UploadFile, allowed):
    ext=Path(file.filename or "").suffix.lower()
    if ext not in allowed: raise HTTPException(400,f"Allowed file types: {', '.join(sorted(allowed))}")
    content=await file.read()
    if len(content)>MAX_UPLOAD: raise HTTPException(413,f"File exceeds {MAX_UPLOAD//1024//1024} MB limit")
    if not content: raise HTTPException(400,"Empty file")
    stored=f"{secrets.token_hex(8)}{ext}"; (UPLOAD_DIR/stored).write_bytes(content)
    return stored,content

@app.post("/api/resumes/upload")
async def upload_resume(file:UploadFile=File(...),u=Depends(require("candidate")),s:Session=Depends(db)):
    stored,content=await save_upload(file,{".pdf",".docx",".txt"})
    try: text=extract_text(file.filename,content)
    except Exception as e: raise HTTPException(422,f"Could not parse resume: {e}")
    if len(text.strip())<30: raise HTTPException(422,"Resume text could not be extracted. Try a text-based PDF, DOCX or TXT.")
    data=parse_resume(text)
    r=M.Resume(candidate_id=u.id,filename=file.filename,stored_path=stored,content_type=file.content_type or "",raw_text=text)
    s.add(r); s.flush()
    ex=M.ExtractedResumeData(resume_id=r.id,candidate_id=u.id,data=data); s.add(ex)
    sync_candidate_records(s,u,data); refresh_risk_flags(s,u.id); learn_skills(s,data.get("unknown_skills") or [],"resume")
    audit(s,u.id,"resume_upload",file.filename); notify(s,u.id,"Resume parsed","Review and correct the extracted profile.")
    s.commit(); update_career_twin(s,u.id,"resume"); s.commit()
    return {"resume_id":r.id,"filename":r.filename,"extracted":data}
@app.get("/api/resumes")
def list_resumes(u=Depends(current_user),s:Session=Depends(db)):
    q=s.query(M.Resume)
    if u.role=="candidate": q=q.filter_by(candidate_id=u.id)
    elif u.role not in ("recruiter","admin"): raise HTTPException(403,"Forbidden")
    return [row_out(r,["id","candidate_id","filename","created_at"]) for r in q.order_by(M.Resume.id.desc()).all()]
@app.put("/api/resumes/extracted")
def correct_extracted(body:ExtractedIn,u=Depends(require("candidate")),s:Session=Depends(db)):
    ex=s.query(M.ExtractedResumeData).filter_by(candidate_id=u.id).order_by(M.ExtractedResumeData.id.desc()).first()
    if not ex:
        r=M.Resume(candidate_id=u.id,filename="manual-profile.txt",stored_path="",raw_text=""); s.add(r); s.flush()
        ex=M.ExtractedResumeData(resume_id=r.id,candidate_id=u.id,data={}); s.add(ex)
    ex.data=body.data; sync_candidate_records(s,u,body.data); refresh_risk_flags(s,u.id)
    audit(s,u.id,"resume_corrected"); s.commit(); update_career_twin(s,u.id,"resume correction"); s.commit()
    return {"extracted":ex.data}

@app.post("/api/agent/start")
def agent_start(u=Depends(require("candidate")),s:Session=Depends(db)):
    data=get_extracted(s,u.id)
    conv=M.AIConversation(candidate_id=u.id,context={"skills":data.get("skills",[]),"provider":provider_status()["provider"]})
    s.add(conv); s.flush()
    qs=agent_questions(data,[])
    first=qs[0] if qs else {"question":"Tell me about your strongest professional skill and evidence for it.","kind":"general","evidence_request":True}
    intro=(f"Assalam o alaikum {u.full_name or ''}. I reviewed your profile"
           + (f" including skills such as {', '.join((data.get('skills') or [])[:4])}" if data.get("skills") else " (no resume parsed yet, upload one for sharper questions)")
           + ". I will verify claims one by one. " + first["question"])
    s.add(M.AIMessage(conversation_id=conv.id,sender="ai",content=intro,meta=first))
    audit(s,u.id,"agent_start"); s.commit()
    return {"conversation_id":conv.id,"provider":provider_status(),"messages":[{"sender":"ai","content":intro,"meta":first}]}
@app.post("/api/agent/{conv_id}/message")
def agent_message(conv_id:int,body:MessageIn,u=Depends(require("candidate")),s:Session=Depends(db)):
    conv=s.get(M.AIConversation,conv_id)
    if not conv or conv.candidate_id!=u.id: raise HTTPException(404,"Conversation not found")
    if not body.content.strip(): raise HTTPException(400,"Message is empty")
    s.add(M.AIMessage(conversation_id=conv.id,sender="candidate",content=body.content)); s.flush()
    data=get_extracted(s,u.id)
    asked=[m.content for m in s.query(M.AIMessage).filter_by(conversation_id=conv.id,sender="ai").all()]
    remaining=agent_questions(data,asked)
    # alternate: follow-up on the answer, then next resume-specific question
    ai_count=len(asked)
    nxt=agent_followup(body.content,data) if ai_count%2==1 else (remaining[0] if remaining else agent_followup(body.content,data))
    ev=evaluate_answer(asked[-1] if asked else "",body.content,data.get("skills") or [])
    reply=nxt["question"]
    s.add(M.AIMessage(conversation_id=conv.id,sender="ai",content=reply,meta={**nxt,"answer_evaluation":ev}))
    conv.analysis=f"Last answer score {ev['score']}/100. {'; '.join(ev['notes'])}"
    refresh_risk_flags(s,u.id); audit(s,u.id,"agent_message"); s.commit(); update_career_twin(s,u.id,"agent conversation"); s.commit()
    return {"reply":reply,"meta":nxt,"answer_evaluation":ev,"provider":provider_status()}
@app.get("/api/agent/conversations")
def agent_list(u=Depends(current_user),s:Session=Depends(db)):
    q=s.query(M.AIConversation)
    if u.role=="candidate": q=q.filter_by(candidate_id=u.id)
    out=[]
    for c in q.order_by(M.AIConversation.id.desc()).limit(20).all():
        msgs=s.query(M.AIMessage).filter_by(conversation_id=c.id).order_by(M.AIMessage.id).all()
        out.append({"id":c.id,"candidate_id":c.candidate_id,"status":c.status,"analysis":c.analysis,
                    "messages":[{"sender":m.sender,"content":m.content,"meta":m.meta} for m in msgs]})
    return out

@app.post("/api/evidence")
def create_evidence(body:EvidenceIn,u=Depends(require("candidate")),s:Session=Depends(db)):
    if not body.consent: raise HTTPException(400,"Explicit consent is required before evidence processing")
    if body.source_url and not re.match(r"https?://",body.source_url): raise HTTPException(400,"Evidence URL must start with http:// or https://")
    obs=["Submitted by candidate with consent.","A URL or document alone is not proof; human review required."]
    conf=20 if body.source_url else 10
    if "github.com" in body.source_url: obs.append("GitHub source: reviewer should check repositories, commits and ownership."); conf=35
    if "linkedin.com" in body.source_url: obs.append("LinkedIn source: reviewer should compare role and dates with resume."); conf=30
    e=M.EvidenceRecord(candidate_id=u.id,claim=body.claim,evidence_type=body.evidence_type,source_url=body.source_url,
        consent=True,status="under_review",ai_analysis="Local evidence triage only; not independently verified yet.",
        observations=obs,confidence=conf)
    s.add(e); notify_recruiters(s,"Evidence submitted for review",f"{u.full_name or u.email}: {body.claim[:100]}"); audit(s,u.id,"evidence_submit",body.claim[:120]); s.commit(); update_career_twin(s,u.id,"evidence submitted"); s.commit()
    return row_out(e)
@app.post("/api/evidence/upload")
async def upload_evidence(claim:str,file:UploadFile=File(...),u=Depends(require("candidate")),s:Session=Depends(db)):
    stored,content=await save_upload(file,{".pdf",".png",".jpg",".jpeg",".txt",".docx"})
    e=M.EvidenceRecord(candidate_id=u.id,claim=claim,evidence_type="file",file_ref=stored,consent=True,status="under_review",
        ai_analysis="File received; contents require human review. Upload alone is not proof.",
        observations=["File stored with size and type validation."],confidence=15)
    s.add(e); notify_recruiters(s,"Evidence file submitted",f"{u.full_name or u.email}: {claim[:100]}"); audit(s,u.id,"evidence_upload",file.filename); s.commit(); update_career_twin(s,u.id,"evidence file"); s.commit()
    return row_out(e)
@app.get("/api/evidence")
def list_evidence(u=Depends(current_user),s:Session=Depends(db)):
    q=s.query(M.EvidenceRecord)
    if u.role=="candidate": q=q.filter_by(candidate_id=u.id)
    return [row_out(e) for e in q.order_by(M.EvidenceRecord.id.desc()).all()]
@app.post("/api/evidence/{eid}/review")
def review_evidence(eid:int,body:ReviewIn,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    e=s.get(M.EvidenceRecord,eid)
    if not e: raise HTTPException(404,"Evidence not found")
    if body.decision not in ("verified","partially_verified","unverified","rejected"): raise HTTPException(400,"Invalid decision")
    e.status=body.decision; e.reviewer_decision=body.decision; e.verified_at=datetime.now(timezone.utc)
    if body.decision=="verified": e.confidence=max(e.confidence,85)
    s.add(M.EvidenceReview(evidence_id=e.id,reviewer_id=u.id,decision=body.decision,note=body.note))
    if body.decision in ("verified","partially_verified"):
        for sk in s.query(M.CandidateSkill).filter_by(candidate_id=e.candidate_id).all():
            if sk.name.lower() in e.claim.lower(): sk.verified=True
    notify(s,e.candidate_id,"Evidence reviewed",f"Your evidence was marked {body.decision.replace('_',' ')}.")
    audit(s,u.id,"evidence_review",f"{eid}:{body.decision}"); s.commit(); update_career_twin(s,e.candidate_id,"evidence review"); s.commit()
    return row_out(e)

def job_out(s,j):
    comp=s.get(M.Company,j.company_id) if j.company_id else None
    d=row_out(j); d["company_name"]=comp.name if comp else ""; 
    d["applications"]=s.query(M.Application).filter_by(job_id=j.id).count()
    d["jd_terms"]=extract_jd_terms(d); return d
@app.get("/api/jobs")
def list_jobs(q:str="",skill:str="",location:str="",level:str="",limit:int=50,offset:int=0,s:Session=Depends(db)):
    query=s.query(M.Job).filter_by(status="published")
    rows=query.order_by(M.Job.id.desc()).all()
    def keep(j):
        if q and q.lower() not in (j.title+" "+(j.description or "")).lower(): return False
        if skill and skill.lower() not in [x.lower() for x in (j.required_skills or [])]: return False
        if location and location.lower() not in (j.location or "").lower(): return False
        if level and level.lower()!=(j.experience_level or "").lower(): return False
        return True
    rows=[j for j in rows if keep(j)]
    return [job_out(s,j) for j in rows[offset:offset+max(1,min(limit,200))]]
@app.post("/api/jobs")
def create_job(body:JobIn,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    comp_id=None
    if u.role=="recruiter":
        p=s.query(M.RecruiterProfile).filter_by(user_id=u.id).first(); comp_id=p.company_id if p else None
    j=M.Job(recruiter_id=u.id,company_id=comp_id,**body.model_dump()); s.add(j); s.flush()
    learn_skills(s,[x["skill"] for x in extract_jd_terms(body.model_dump())],"job")
    audit(s,u.id,"job_create",j.title); s.commit(); return job_out(s,j)
@app.put("/api/jobs/{jid}")
def update_job(jid:int,body:JobIn,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    j=s.get(M.Job,jid)
    if not j or (u.role=="recruiter" and j.recruiter_id!=u.id): raise HTTPException(404,"Job not found")
    for k,v in body.model_dump().items(): setattr(j,k,v)
    learn_skills(s,[x["skill"] for x in extract_jd_terms(body.model_dump())],"job")
    audit(s,u.id,"job_update",j.title); s.commit(); return job_out(s,j)
@app.delete("/api/jobs/{jid}")
def delete_job(jid:int,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    j=s.get(M.Job,jid)
    if not j or (u.role=="recruiter" and j.recruiter_id!=u.id): raise HTTPException(404,"Job not found")
    j.status="archived"; audit(s,u.id,"job_archive",j.title); s.commit(); return {"ok":True,"status":"archived"}
@app.post("/api/jobs/generate-description")
def gen_job(body:JobGenIn,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    company=""
    if u.role=="recruiter":
        p=s.query(M.RecruiterProfile).filter_by(user_id=u.id).first()
        comp=s.get(M.Company,p.company_id) if p and p.company_id else None; company=comp.name if comp else ""
    return generate_job_description(body.title,body.required_skills,body.experience_level,company)

def candidate_snapshot(s,candidate_id):
    skills=s.query(M.CandidateSkill).filter_by(candidate_id=candidate_id).all()
    results=s.query(M.AssessmentResult).filter_by(candidate_id=candidate_id).all()
    interviews=s.query(M.InterviewSession).filter_by(candidate_id=candidate_id,status="completed").all()
    return {"skills":[x.name for x in skills],"verified_skills":[x.name for x in skills if x.verified],
      "evidence_verified":s.query(M.EvidenceRecord).filter_by(candidate_id=candidate_id,status="verified").count(),
      "assessment_avg":(sum((r.reviewer_override if r.reviewer_override is not None else r.score)/(r.max_score or 1)*100 for r in results)/len(results)) if results else 0,
      "interview_avg":(sum((i.evaluation or {}).get("average_score",0) for i in interviews)/len(interviews)) if interviews else 0}
@app.post("/api/jobs/{jid}/apply")
def apply_job(jid:int,body:ApplyIn,u=Depends(require("candidate")),s:Session=Depends(db)):
    j=s.get(M.Job,jid)
    if not j or j.status!="published": raise HTTPException(404,"Job not found")
    if s.query(M.Application).filter_by(job_id=jid,candidate_id=u.id).first(): raise HTTPException(409,"Already applied to this job")
    match=match_candidate(row_out(j),candidate_snapshot(s,u.id))
    a=M.Application(job_id=jid,candidate_id=u.id,cover_note=body.cover_note,match_score=match["score"],match_detail=match,status="interview")
    s.add(a); s.flush()
    # v1.2: applying immediately starts the AI video interview. Resume is
    # matched with this job description and questions are generated from both.
    extracted=get_extracted(s,u.id)
    sess=M.InterviewSession(candidate_id=u.id,job_id=jid,application_id=a.id,mode="video",
        interview_type="apply",status="awaiting_consent",consent=False)
    s.add(sess); s.flush(); a.interview_session_id=sess.id
    qrows=[]
    for i,q in enumerate(apply_interview_questions(extracted,row_out(j),match,u.full_name or "")):
        row=M.InterviewQuestion(session_id=sess.id,question=q["question"],order_index=i,kind=q.get("kind",""),skill=q.get("skill",""),why=q.get("why",""))
        s.add(row); s.flush(); qrows.append({**q,"id":row.id})
    s.add(M.InterviewTranscript(session_id=sess.id,transcript=""))
    notify(s,j.recruiter_id,"New application",f"{u.full_name or u.email} applied for {j.title}. AI video interview started.")
    audit(s,u.id,"apply_ai_interview",j.title); s.commit(); update_career_twin(s,u.id,"application"); s.commit()
    return {"application_id":a.id,"status":a.status,"match":match,
      "processing_steps":["Reading your resume","Matching resume with job description","Finding matched skills and gaps","Generating your interview questions"],
      "interview":{"session_id":sess.id,"mode":"video","status":sess.status,"questions":qrows,
        "question_preview_seconds":j.question_preview_seconds if j.question_preview_seconds is not None else 10,
        "retake_limit":j.retake_limit if j.retake_limit is not None else 1,"followups_enabled":bool(j.followups_enabled),
        "note":"AI video interview starts now. Consent and camera are required before recording. Activity indicators only; no emotion or honesty scoring."}}
@app.get("/api/applications")
def list_applications(u=Depends(current_user),s:Session=Depends(db)):
    q=s.query(M.Application)
    if u.role=="candidate": q=q.filter_by(candidate_id=u.id)
    elif u.role=="recruiter":
        job_ids=[j.id for j in s.query(M.Job).filter_by(recruiter_id=u.id).all()]; q=q.filter(M.Application.job_id.in_(job_ids or [-1]))
    out=[]
    for a in q.order_by(M.Application.id.desc()).all():
        j=s.get(M.Job,a.job_id); cand=s.get(M.User,a.candidate_id)
        out.append({**row_out(a),"job_title":j.title if j else "","candidate_name":cand.full_name if cand else "",
                    "candidate_email":cand.email if cand else ""})
    return out
@app.post("/api/applications/{aid}/status")
def app_status(aid:int,body:StatusIn,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    a=s.get(M.Application,aid)
    if not a: raise HTTPException(404,"Application not found")
    if body.status not in ("applied","screening","interview","assessment","offer","hired","rejected","withdrawn"):
        raise HTTPException(400,"Invalid pipeline status")
    a.status=body.status
    s.add(M.HiringDecision(application_id=a.id,decided_by=u.id,decision=body.status,note=body.note))
    s.add(M.RecruiterReview(recruiter_id=u.id,candidate_id=a.candidate_id,application_id=a.id,note=body.note))
    notify(s,a.candidate_id,"Application update",f"Your application status is now {body.status}.")
    audit(s,u.id,"application_status",f"{aid}:{body.status}"); s.commit(); update_career_twin(s,a.candidate_id,"application status"); s.commit()
    return row_out(a)
@app.get("/api/candidates")
def list_candidates(q:str="",skill:str="",stage:str="",location:str="",min_score:float=0,
                    verified_only:bool=False,sort:str="weighted",u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    out=[]
    for cand in s.query(M.User).filter_by(role="candidate").all():
        snap=candidate_snapshot(s,cand.id); prof=s.query(M.CandidateProfile).filter_by(user_id=cand.id).first()
        if q and q.lower() not in ((cand.full_name or "")+" "+cand.email+" "+(prof.headline if prof else "")+" "+" ".join(snap["skills"])).lower(): continue
        if skill and skill.lower() not in [x.lower() for x in snap["skills"]]: continue
        if location and location.lower() not in (prof.location if prof else "").lower(): continue
        if verified_only and not snap["verified_skills"]: continue
        apps=s.query(M.Application).filter_by(candidate_id=cand.id).all()
        stages=sorted({a.status for a in apps})
        if stage and stage not in stages: continue
        best_match=max([a.match_score or 0 for a in apps],default=0)
        activity_vals=[(x.evaluation or {}).get("report",{}).get("activity_avg",0)
                       for x in s.query(M.InterviewSession).filter_by(candidate_id=cand.id,status="completed").all()]
        activity_avg=round(sum(activity_vals)/len(activity_vals),1) if activity_vals else 0
        weighted=weighted_score({"match":best_match,"interview":snap["interview_avg"],
            "assessment":snap["assessment_avg"],"evidence":min(100,snap["evidence_verified"]*34),
            "activity":activity_avg})
        if weighted["weighted_score"]<min_score: continue
        out.append({"id":cand.id,"name":cand.full_name,"email":cand.email,"headline":prof.headline if prof else "",
                    "location":prof.location if prof else "","applications":len(apps),"stages":stages,
                    "best_match":best_match,"activity_avg":activity_avg,**weighted,
                    **snap,"open_risk_flags":s.query(M.RiskFlag).filter_by(candidate_id=cand.id,status="open").count()})
    key={"weighted":lambda x:-x["weighted_score"],"match":lambda x:-x["best_match"],
         "assessment":lambda x:-x["assessment_avg"],"interview":lambda x:-x["interview_avg"],
         "applications":lambda x:-x["applications"],"name":lambda x:(x["name"] or "").lower()}
    return sorted(out,key=key.get(sort,key["weighted"]))
@app.get("/api/candidates/{cid:int}")
def candidate_detail(cid:int,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    cand=s.get(M.User,cid)
    if not cand or cand.role!="candidate": raise HTTPException(404,"Candidate not found")
    prof=s.query(M.CandidateProfile).filter_by(user_id=cid).first()
    twin=s.query(M.CareerTwin).filter_by(candidate_id=cid).first()
    apps=[]
    for a in s.query(M.Application).filter_by(candidate_id=cid).order_by(M.Application.id.desc()).all():
        j=s.get(M.Job,a.job_id)
        apps.append({**row_out(a),"job_title":j.title if j else ""})
    return {"id":cand.id,"name":cand.full_name,"email":cand.email,
      "profile":row_out(prof) if prof else {},"extracted":get_extracted(s,cid),
      **candidate_snapshot(s,cid),
      "projects":[row_out(x) for x in s.query(M.Project).filter_by(candidate_id=cid).all()],
      "certifications":[row_out(x) for x in s.query(M.Certification).filter_by(candidate_id=cid).all()],
      "evidence":[row_out(x) for x in s.query(M.EvidenceRecord).filter_by(candidate_id=cid).order_by(M.EvidenceRecord.id.desc()).all()],
      "interviews":[row_out(x) for x in s.query(M.InterviewSession).filter_by(candidate_id=cid).order_by(M.InterviewSession.id.desc()).all()],
      "assessments":[row_out(x) for x in s.query(M.AssessmentResult).filter_by(candidate_id=cid).order_by(M.AssessmentResult.id.desc()).all()],
      "applications":apps,
      "risk_flags":[row_out(x) for x in s.query(M.RiskFlag).filter_by(candidate_id=cid,status="open").all()],
      "career_twin":(twin.data if twin else {})}
@app.get("/api/candidates/compare")
def compare(ids:str,job_id:int|None=None,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    job=s.get(M.Job,job_id) if job_id else s.query(M.Job).filter_by(status="published").first()
    out=[]
    for raw in ids.split(","):
        if not raw.strip().isdigit(): continue
        cand=s.get(M.User,int(raw))
        if not cand or cand.role!="candidate": continue
        snap=candidate_snapshot(s,cand.id)
        m=match_candidate(row_out(job),snap) if job else None
        acts=[(x.evaluation or {}).get("report",{}).get("activity_avg",0)
              for x in s.query(M.InterviewSession).filter_by(candidate_id=cand.id,status="completed").all()]
        activity_avg=round(sum(acts)/len(acts),1) if acts else 0
        radar={"Match":m["score"] if m else 0,
               "Skills":round((m["breakdown"]["skills"]/50*100) if m else 0,1),
               "Evidence":min(100,snap["evidence_verified"]*34),
               "Assessment":round(snap["assessment_avg"],1),
               "Interview":round(snap["interview_avg"],1),"Activity":activity_avg}
        out.append({"id":cand.id,"name":cand.full_name,"email":cand.email,**snap,"match":m,
                    "activity_avg":activity_avg,"radar":radar,
                    **weighted_score({"match":radar["Match"],"interview":radar["Interview"],
                      "assessment":radar["Assessment"],"evidence":radar["Evidence"],"activity":activity_avg})})
    return {"job":job_out(s,job) if job else None,"candidates":sorted(out,key=lambda x:-(x["match"]["score"] if x["match"] else 0))}

@app.get("/api/assessments")
def list_assessments(u=Depends(current_user),s:Session=Depends(db)):
    out=[]
    for a in s.query(M.Assessment).filter_by(status="published").all():
        qs=s.query(M.AssessmentQuestion).filter_by(assessment_id=a.id).all()
        out.append({**row_out(a),"questions":[{"id":q.id,"qtype":q.qtype,"question":q.question,"options":q.options,"skill":q.skill,"points":q.points} for q in qs]})
    return out
@app.post("/api/assessments")
def create_assessment(body:AssessmentIn,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    a=M.Assessment(creator_id=u.id,title=body.title,role_target=body.role_target,description=body.description)
    s.add(a); s.flush()
    for q in body.questions:
        s.add(M.AssessmentQuestion(assessment_id=a.id,qtype=q.get("qtype","mcq"),question=q.get("question",""),
            options=q.get("options",[]),correct_answer=q.get("correct_answer",""),skill=q.get("skill",""),points=float(q.get("points",10))))
    audit(s,u.id,"assessment_create",a.title); s.commit(); return row_out(a)
def evaluate_coding_static(code:str,question:str):
    checks={"defines_function":bool(re.search(r"function|def |=>",code)),"handles_even_logic":bool(re.search(r"% ?2|even",code,re.I)),
            "returns_value":"return" in code,"has_loop_or_reduce":bool(re.search(r"for|while|reduce|filter|sum\(",code))}
    score=sum(checks.values())/len(checks)*100
    return score,{"static_checks":checks,"note":"Static evaluation only. Untrusted code was NOT executed on the server."}
@app.post("/api/assessments/{aid}/submit")
def submit_assessment(aid:int,body:SubmitIn,u=Depends(require("candidate")),s:Session=Depends(db)):
    a=s.get(M.Assessment,aid)
    if not a: raise HTTPException(404,"Assessment not found")
    qs=s.query(M.AssessmentQuestion).filter_by(assessment_id=aid).all()
    sub=M.AssessmentSubmission(assessment_id=aid,candidate_id=u.id,answers=body.answers); s.add(sub); s.flush()
    total=0; max_total=0; detail=[]
    for q in qs:
        ans=str(body.answers.get(str(q.id),"")).strip(); max_total+=q.points; pts=0; note=""
        if q.qtype=="mcq":
            pts=q.points if ans.lower()==(q.correct_answer or "").lower() else 0
            note="Correct" if pts else f"Expected: {q.correct_answer}"
        elif q.qtype=="coding":
            pct,info=evaluate_coding_static(ans,q.question); pts=q.points*pct/100; note=json.dumps(info)
        else:
            ev=evaluate_answer(q.question,ans,[q.skill] if q.skill else []); pts=q.points*ev["score"]/100; note="; ".join(ev["notes"])
        total+=pts; detail.append({"question_id":q.id,"skill":q.skill,"points":round(pts,1),"max_points":q.points,"explanation":note})
        if q.skill and pts>=q.points*0.6:
            sk=s.query(M.CandidateSkill).filter_by(candidate_id=u.id,name=q.skill).first()
            if not sk: s.add(M.CandidateSkill(candidate_id=u.id,name=q.skill,proficiency=pts/q.points*100,source="assessment"))
            else: sk.proficiency=max(sk.proficiency,pts/q.points*100)
    result=M.AssessmentResult(submission_id=sub.id,candidate_id=u.id,score=round(total,1),max_score=max_total,
        detail={"items":detail,"method":"MCQ exact, short-answer rubric, coding static checks. No untrusted code execution."})
    s.add(result); notify_recruiters(s,"Assessment completed",f"{u.full_name or u.email} scored {result.score}/{max_total} on {a.title}."); audit(s,u.id,"assessment_submit",a.title); s.commit(); update_career_twin(s,u.id,"assessment"); s.commit()
    return {"result_id":result.id,"score":result.score,"max_score":max_total,"detail":result.detail}
@app.get("/api/assessments/results")
def assessment_results(u=Depends(current_user),s:Session=Depends(db)):
    q=s.query(M.AssessmentResult)
    if u.role=="candidate": q=q.filter_by(candidate_id=u.id)
    return [row_out(r) for r in q.order_by(M.AssessmentResult.id.desc()).all()]
@app.post("/api/assessments/results/{rid}/override")
def override_result(rid:int,body:OverrideIn,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    r=s.get(M.AssessmentResult,rid)
    if not r: raise HTTPException(404,"Result not found")
    r.reviewer_override=body.score; r.override_note=body.note
    audit(s,u.id,"assessment_override",str(rid)); s.commit(); update_career_twin(s,r.candidate_id,"assessment override"); s.commit()
    return row_out(r)

@app.post("/api/interviews/start")
def start_interview(body:InterviewStartIn,u=Depends(require("candidate")),s:Session=Depends(db)):
    if body.mode in ("voice","video") and not body.consent:
        raise HTTPException(400,"Explicit consent is required for voice/video interview recording and transcription")
    job=s.get(M.Job,body.job_id) if body.job_id else None
    sess=M.InterviewSession(candidate_id=u.id,job_id=body.job_id,mode=body.mode,interview_type=body.interview_type,consent=body.consent)
    s.add(sess); s.flush()
    qs=interview_questions(body.interview_type,get_extracted(s,u.id),job.title if job else "")
    qrows=[]
    for i,q in enumerate(qs):
        row=M.InterviewQuestion(session_id=sess.id,question=q,order_index=i); s.add(row); s.flush(); qrows.append(row)
    s.add(M.InterviewTranscript(session_id=sess.id,transcript=""))
    audit(s,u.id,"interview_start",body.mode); s.commit()
    return {"session_id":sess.id,"mode":sess.mode,"questions":[{"id":q.id,"question":q.question} for q in qrows],
            "note":"No facial, emotion, personality or honesty scoring is performed."}
class ConsentIn(BaseModel): consent:bool=False
@app.post("/api/interviews/{sid}/consent")
def interview_consent(sid:int,body:ConsentIn,u=Depends(require("candidate")),s:Session=Depends(db)):
    sess=s.get(M.InterviewSession,sid)
    if not sess or sess.candidate_id!=u.id: raise HTTPException(404,"Interview not found")
    if not body.consent: raise HTTPException(400,"Explicit consent is required for video interview recording and transcription")
    sess.consent=True
    if sess.status=="awaiting_consent": sess.status="in_progress"
    audit(s,u.id,"interview_consent",str(sid)); s.commit()
    return {"session_id":sid,"status":sess.status,"consent":True}

@app.post("/api/interviews/{sid}/answer")
def answer_interview(sid:int,body:AnswerIn,u=Depends(require("candidate")),s:Session=Depends(db)):
    sess=s.get(M.InterviewSession,sid)
    if not sess or sess.candidate_id!=u.id: raise HTTPException(404,"Interview not found")
    answered={a.question_id for a in s.query(M.InterviewAnswer).filter_by(session_id=sid).all()}
    q=s.query(M.InterviewQuestion).filter_by(session_id=sid).order_by(M.InterviewQuestion.order_index).all()
    current=next((x for x in q if x.id not in answered),None)
    if not current: raise HTTPException(409,"All questions already answered. Complete the interview.")
    if sess.mode in ("voice","video") and not sess.consent:
        raise HTTPException(403,"Consent is required before answering a recorded interview")
    ev=evaluate_answer(current.question,body.answer,(get_extracted(s,u.id).get("skills") or []))
    act=activity_score({**(body.activity or {}),"word_count":len(body.answer.split()),"duration_sec":body.duration_sec})
    integ=integrity_assessment(body.integrity or {})
    ev={**ev,"activity":act,"integrity":integ}
    s.add(M.InterviewAnswer(session_id=sid,question_id=current.id,answer=body.answer,evaluation=ev,activity=act,integrity=integ,duration_sec=body.duration_sec))
    tr=s.query(M.InterviewTranscript).filter_by(session_id=sid).first()
    if tr: tr.transcript=(tr.transcript or "")+f"\nInterviewer: {current.question}\nCandidate: {body.answer}\n"
    # v1.3: dynamic follow-up after every original (non-follow-up) answer,
    # generated from answer quality and keywords, inserted as next question.
    job_row=s.get(M.Job,sess.job_id) if sess.job_id else None
    followups_on=True if not job_row else bool(job_row.followups_enabled)
    follow_q=None
    if followups_on and current.kind!="followup":
        fq=dynamic_followup(current.question,body.answer,current.skill or "")
        for x in q:
            if x.order_index>current.order_index: x.order_index+=1
        follow_q=M.InterviewQuestion(session_id=sid,question=fq["question"],order_index=current.order_index+1,
            kind="followup",skill=fq.get("skill",""),parent_question_id=current.id,why=fq.get("why",""))
        s.add(follow_q); s.flush()
    remaining=sorted([x for x in s.query(M.InterviewQuestion).filter_by(session_id=sid).all()
                      if x.id not in answered and x.id!=current.id],key=lambda x:x.order_index)
    audit(s,u.id,"interview_answer"); s.commit()
    nxt=remaining[0] if remaining else None
    return {"evaluation":ev,"activity":act,"integrity":integ,
            "follow_up":(follow_q.question if follow_q else None),
            "follow_up_question":({"id":follow_q.id,"question":follow_q.question,"kind":"followup","skill":follow_q.skill,"why":follow_q.why} if follow_q else None),
            "next_question":({"id":nxt.id,"question":nxt.question,"kind":nxt.kind,"skill":nxt.skill,"why":nxt.why} if nxt else None),
            "answered":len(answered)+1,"total":len(q)+(1 if follow_q else 0)}
@app.post("/api/interviews/{sid}/complete")
def complete_interview(sid:int,u=Depends(require("candidate")),s:Session=Depends(db)):
    sess=s.get(M.InterviewSession,sid)
    if not sess or sess.candidate_id!=u.id: raise HTTPException(404,"Interview not found")
    answers=s.query(M.InterviewAnswer).filter_by(session_id=sid).all()
    avg=round(sum((a.evaluation or {}).get("score",0) for a in answers)/len(answers),1) if answers else 0
    job=s.get(M.Job,sess.job_id) if sess.job_id else None
    app_row=s.get(M.Application,sess.application_id) if sess.application_id else None
    items=[]
    for a in sorted(answers,key=lambda x:x.id):
        q=s.get(M.InterviewQuestion,a.question_id) if a.question_id else None
        rec=s.query(M.VideoRecording).filter_by(session_id=sid,question_id=a.question_id).first()
        items.append({"question":q.question if q else "","kind":q.kind if q else "","skill":q.skill if q else "",
          "answer":a.answer,"score":(a.evaluation or {}).get("score",0),"notes":(a.evaluation or {}).get("notes",[]),
          "activity":a.activity or {},"activity_score":(a.activity or {}).get("activity_score",0),
          "integrity":a.integrity or {},
          "duration_sec":a.duration_sec,"recording_ref":(rec.file_ref if rec else a.recording_ref or "")})
    report=interview_report(u.full_name or u.email, job.title if job else "", (app_row.match_detail if app_row else {}), items)
    integ_all=integrity_assessment({
        "tab_switches":sum((a.integrity or {}).get("signals",{}).get("tab_switches",0) for a in answers),
        "window_blurs":sum((a.integrity or {}).get("signals",{}).get("window_blurs",0) for a in answers),
        "multiple_faces_count":sum((a.integrity or {}).get("signals",{}).get("multiple_faces_count",0) for a in answers),
        "long_silence_sec":sum((a.integrity or {}).get("signals",{}).get("long_silence_sec",0) for a in answers),
        "long_silence_count":sum((a.integrity or {}).get("signals",{}).get("long_silence_count",0) for a in answers),
        "paste_events":sum((a.integrity or {}).get("signals",{}).get("paste_events",0) for a in answers),
        "paste_chars":sum((a.integrity or {}).get("signals",{}).get("paste_chars",0) for a in answers)})
    sess.integrity=integ_all; report={**report,"integrity":integ_all,"is_practice":bool(sess.is_practice),
        "attempt_number":sess.attempt_number or 1}
    sess.status="completed"; sess.evaluation={"average_score":avg,"answers":len(answers),"report":report,"integrity":integ_all,
        "method":"Answer-content rubric plus activity indicators only. No facial/emotion/personality scoring."}
    sess.summary=(f"AI {sess.mode} interview for {job.title if job else 'general'} completed by {u.full_name or u.email}: "
        f"{len(answers)} answers, answer quality {report['answer_quality_avg']}/100, activity {report['activity_avg']}/100, "
        f"resume match {report['match_score']}. Recruiter can watch each recorded answer and read the full report. Human review required.")
    if app_row and app_row.status=="interview": app_row.status="screening"
    refresh_risk_flags(s,u.id)
    if sess.is_practice:
        notify(s,u.id,"Practice interview complete",f"Practice feedback ready. Answer quality {report['answer_quality_avg']}/100, activity {report['activity_avg']}/100. Practice results are not sent to recruiters.")
    elif job: notify(s,job.recruiter_id,"AI interview report ready",f"{u.full_name or u.email} finished the AI video interview for {job.title}. Overall {report['overall']}/100.")
    else: notify_recruiters(s,"Interview completed",f"{u.full_name or u.email} completed a {sess.mode} interview. Average content score {avg}/100.")
    audit(s,u.id,"interview_complete"); s.commit(); update_career_twin(s,u.id,"interview"); s.commit()
    return {"session_id":sid,"status":"completed","evaluation":sess.evaluation,"summary":sess.summary,"report":report}
@app.post("/api/interviews/{sid}/recording")
async def upload_recording(sid:int,file:UploadFile=File(...),question_id:int|None=Form(None),duration_sec:float=Form(0),u=Depends(require("candidate")),s:Session=Depends(db)):
    sess=s.get(M.InterviewSession,sid)
    if not sess or sess.candidate_id!=u.id: raise HTTPException(404,"Interview not found")
    if not sess.consent: raise HTTPException(403,"Recording consent was not given")
    stored,content=await save_upload(file,{".webm",".mp4",".mp3",".wav",".ogg",".m4a"})
    if sess.mode=="video": rec=M.VideoRecording(session_id=sid,file_ref=stored,question_id=question_id,duration_sec=duration_sec)
    else: rec=M.VoiceRecording(session_id=sid,file_ref=stored,duration_sec=duration_sec)
    if question_id:
        ans=s.query(M.InterviewAnswer).filter_by(session_id=sid,question_id=question_id).first()
        if ans: ans.recording_ref=stored
    s.add(rec); audit(s,u.id,"recording_upload",file.filename); s.commit()
    return {"recording_id":rec.id,"file_ref":stored,"playback_url":f"/api/recordings/{stored}"}
@app.get("/api/recordings/{name}")
def get_recording(name:str,u=Depends(current_user),s:Session=Depends(db)):
    safe=Path(name).name; path=UPLOAD_DIR/safe
    if not path.exists(): raise HTTPException(404,"Recording not found")
    # candidates may only fetch recordings from their own sessions
    if u.role=="candidate":
        own=False
        for model in (M.VoiceRecording,M.VideoRecording):
            rec=s.query(model).filter_by(file_ref=safe).first()
            if rec:
                sess=s.get(M.InterviewSession,rec.session_id); own=bool(sess and sess.candidate_id==u.id)
        if not own: raise HTTPException(403,"Forbidden")
    return FileResponse(path)
@app.get("/api/interviews/{sid}/report")
def interview_report_view(sid:int,u=Depends(current_user),s:Session=Depends(db)):
    sess=s.get(M.InterviewSession,sid)
    if not sess: raise HTTPException(404,"Interview not found")
    if u.role=="candidate" and sess.candidate_id!=u.id: raise HTTPException(403,"Forbidden")
    cand=s.get(M.User,sess.candidate_id); job=s.get(M.Job,sess.job_id) if sess.job_id else None
    app_row=s.get(M.Application,sess.application_id) if sess.application_id else None
    items=[]
    for q in s.query(M.InterviewQuestion).filter_by(session_id=sid).order_by(M.InterviewQuestion.order_index).all():
        a=s.query(M.InterviewAnswer).filter_by(session_id=sid,question_id=q.id).first()
        rec=s.query(M.VideoRecording).filter_by(session_id=sid,question_id=q.id).first()
        items.append({"question_id":q.id,"question":q.question,"kind":q.kind,"skill":q.skill,"why":q.why or "",
          "parent_question_id":q.parent_question_id,"integrity":(a.integrity or {}) if a else {},
          "answer":a.answer if a else "","score":(a.evaluation or {}).get("score",0) if a else 0,
          "notes":(a.evaluation or {}).get("notes",[]) if a else [],
          "activity":(a.activity or {}) if a else {},"activity_score":(a.activity or {}).get("activity_score",0) if a else 0,
          "duration_sec":a.duration_sec if a else 0,
          "recording_ref":(rec.file_ref if rec else (a.recording_ref if a else ""))})
    report=(sess.evaluation or {}).get("report") or interview_report(
        cand.full_name if cand else "", job.title if job else "", (app_row.match_detail if app_row else {}), items)
    report={**report,"questions":items,"session_id":sid,"status":sess.status,"mode":sess.mode,
            "integrity":sess.integrity or (sess.evaluation or {}).get("integrity") or {},
            "is_practice":bool(sess.is_practice),"attempt_number":sess.attempt_number or 1,
            "weighted":weighted_score({"match":report.get("match_score") or 0,"interview":report.get("answer_quality_avg") or 0,
              "activity":report.get("activity_avg") or 0,
              "assessment":candidate_snapshot(s,sess.candidate_id)["assessment_avg"],
              "evidence":min(100,candidate_snapshot(s,sess.candidate_id)["evidence_verified"]*34)}),
            "candidate_email":cand.email if cand else "","summary":sess.summary}
    return report

@app.get("/api/interviews")
def list_interviews(u=Depends(current_user),s:Session=Depends(db)):
    q=s.query(M.InterviewSession)
    if u.role=="candidate": q=q.filter_by(candidate_id=u.id)
    out=[]
    for sess in q.order_by(M.InterviewSession.id.desc()).all():
        tr=s.query(M.InterviewTranscript).filter_by(session_id=sess.id).first()
        cand=s.get(M.User,sess.candidate_id)
        recs=[r.file_ref for r in s.query(M.VideoRecording).filter_by(session_id=sess.id).all()]+\
             [r.file_ref for r in s.query(M.VoiceRecording).filter_by(session_id=sess.id).all()]
        out.append({**row_out(sess),"candidate_name":cand.full_name if cand else "",
                    "transcript":tr.transcript if tr else "","recordings":recs})
    return out

@app.get("/api/career-twin")
def career_twin(u=Depends(require("candidate")),s:Session=Depends(db)):
    twin=update_career_twin(s,u.id,"view"); s.commit()
    recs=[row_out(r) for r in s.query(M.CareerRecommendation).filter_by(candidate_id=u.id).all()]
    return {"data":twin.data,"history":twin.history,"recommendations":recs}
@app.get("/api/risk-flags")
def risk_flags(u=Depends(current_user),s:Session=Depends(db)):
    q=s.query(M.RiskFlag)
    if u.role=="candidate": q=q.filter_by(candidate_id=u.id)
    return [row_out(f) for f in q.order_by(M.RiskFlag.id.desc()).all()]
@app.post("/api/risk-flags/{fid}/review")
def review_flag(fid:int,body:ReviewIn,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    f=s.get(M.RiskFlag,fid)
    if not f: raise HTTPException(404,"Flag not found")
    if body.decision not in ("reviewed","dismissed","confirmed","open"): raise HTTPException(400,"Invalid decision")
    f.status=body.decision; f.reviewer_note=body.note; audit(s,u.id,"risk_review",str(fid)); s.commit()
    return row_out(f)
@app.put("/api/profile/account")
def put_account(body:AccountIn,u=Depends(current_user),s:Session=Depends(db)):
    if body.full_name.strip(): u.full_name=body.full_name.strip()
    if body.new_password:
        if not verify_pw(body.current_password,u.password_hash):
            raise HTTPException(400,"Current password is incorrect")
        if len(body.new_password)<8: raise HTTPException(400,"New password must be at least 8 characters")
        u.password_hash=hash_pw(body.new_password)
    audit(s,u.id,"account_update"); s.commit(); return user_out(u)
@app.post("/api/notifications/read-all")
def read_all_notifications(u=Depends(current_user),s:Session=Depends(db)):
    n=s.query(M.Notification).filter_by(user_id=u.id,is_read=False).update({"is_read":True})
    s.commit(); return {"ok":True,"marked_read":n}
@app.get("/api/notifications")
def notifications(u=Depends(current_user),s:Session=Depends(db)):
    return [row_out(n) for n in s.query(M.Notification).filter_by(user_id=u.id).order_by(M.Notification.id.desc()).all()]
@app.post("/api/notifications/{nid}/read")
def read_notification(nid:int,u=Depends(current_user),s:Session=Depends(db)):
    n=s.get(M.Notification,nid)
    if not n or n.user_id!=u.id: raise HTTPException(404,"Notification not found")
    n.is_read=True; s.commit(); return {"ok":True}
@app.get("/api/dashboard")
def dashboard(u=Depends(current_user),s:Session=Depends(db)):
    if u.role=="candidate":
        prof=s.query(M.CandidateProfile).filter_by(user_id=u.id).first()
        checks=[bool(u.full_name),bool(prof and prof.headline),bool(prof and prof.summary),
                s.query(M.CandidateSkill).filter_by(candidate_id=u.id).count()>0,
                s.query(M.Resume).filter_by(candidate_id=u.id).count()>0,
                s.query(M.EvidenceRecord).filter_by(candidate_id=u.id).count()>0,
                s.query(M.InterviewSession).filter_by(candidate_id=u.id,status="completed").count()>0,
                s.query(M.AssessmentResult).filter_by(candidate_id=u.id).count()>0]
        recent=[{"job_title":(s.get(M.Job,a.job_id).title if s.get(M.Job,a.job_id) else ""),
                 "status":a.status,"match_score":a.match_score}
                for a in s.query(M.Application).filter_by(candidate_id=u.id).order_by(M.Application.id.desc()).limit(5).all()]
        return {"role":u.role,"profile_completeness":round(sum(checks)/len(checks)*100),
          "recent_applications":recent,
          "applications":s.query(M.Application).filter_by(candidate_id=u.id).count(),
          "evidence":s.query(M.EvidenceRecord).filter_by(candidate_id=u.id).count(),
          "evidence_verified":s.query(M.EvidenceRecord).filter_by(candidate_id=u.id,status="verified").count(),
          "interviews":s.query(M.InterviewSession).filter_by(candidate_id=u.id,status="completed").count(),
          "assessments":s.query(M.AssessmentResult).filter_by(candidate_id=u.id).count(),
          "skills":s.query(M.CandidateSkill).filter_by(candidate_id=u.id).count(),
          "open_risk_flags":s.query(M.RiskFlag).filter_by(candidate_id=u.id,status="open").count(),
          "unread_notifications":s.query(M.Notification).filter_by(user_id=u.id,is_read=False).count()}
    if u.role=="recruiter":
        job_ids=[j.id for j in s.query(M.Job).filter_by(recruiter_id=u.id).all()]
        pipe={}
        for a in s.query(M.Application).filter(M.Application.job_id.in_(job_ids or [-1])).all():
            pipe[a.status]=pipe.get(a.status,0)+1
        recent=[]
        for a in s.query(M.Application).filter(M.Application.job_id.in_(job_ids or [-1])).order_by(M.Application.id.desc()).limit(5).all():
            cand=s.get(M.User,a.candidate_id); j=s.get(M.Job,a.job_id)
            recent.append({"candidate_name":cand.full_name if cand else "","job_title":j.title if j else "",
                           "status":a.status,"match_score":a.match_score})
        return {"role":u.role,"pipeline":pipe,"recent_applications":recent,
          "jobs":len(job_ids),"candidates":s.query(M.User).filter_by(role="candidate").count(),
          "applications":s.query(M.Application).filter(M.Application.job_id.in_(job_ids or [-1])).count(),
          "evidence_pending":s.query(M.EvidenceRecord).filter_by(status="under_review").count(),
          "interviews_completed":s.query(M.InterviewSession).filter_by(status="completed").count(),
          "unread_notifications":s.query(M.Notification).filter_by(user_id=u.id,is_read=False).count()}
    return admin_stats(u,s)
@app.get("/api/admin/stats")
def admin_stats(u=Depends(require("admin")),s:Session=Depends(db)):
    return {"role":"admin","users":s.query(M.User).count(),
      "candidates":s.query(M.User).filter_by(role="candidate").count(),
      "recruiters":s.query(M.User).filter_by(role="recruiter").count(),
      "jobs":s.query(M.Job).count(),"applications":s.query(M.Application).count(),
      "evidence":s.query(M.EvidenceRecord).count(),"interviews":s.query(M.InterviewSession).count(),
      "assessments_taken":s.query(M.AssessmentResult).count(),"audit_events":s.query(M.AuditLog).count(),
      "ai":provider_status(),"health":"ok"}
@app.get("/api/admin/users")
def admin_users(u=Depends(require("admin")),s:Session=Depends(db)):
    return [user_out(x) for x in s.query(M.User).order_by(M.User.id).all()]
@app.post("/api/admin/users/{uid}/toggle")
def admin_toggle(uid:int,u=Depends(require("admin")),s:Session=Depends(db)):
    x=s.get(M.User,uid)
    if not x: raise HTTPException(404,"User not found")
    x.is_active=not x.is_active; audit(s,u.id,"user_toggle",x.email); s.commit(); return user_out(x)
@app.get("/api/admin/audit-logs")
def admin_audit(u=Depends(require("admin")),s:Session=Depends(db)):
    return [row_out(a) for a in s.query(M.AuditLog).order_by(M.AuditLog.id.desc()).limit(200).all()]
@app.get("/api/admin/settings")
def admin_settings(u=Depends(require("admin")),s:Session=Depends(db)):
    return {"settings":[row_out(x) for x in s.query(M.PlatformSetting).all()],"ai":provider_status()}
@app.put("/api/admin/settings")
def put_setting(body:SettingIn,u=Depends(require("admin")),s:Session=Depends(db)):
    row=s.query(M.PlatformSetting).filter_by(key=body.key).first() or M.PlatformSetting(key=body.key)
    row.value=body.value; s.add(row); audit(s,u.id,"setting_update",body.key); s.commit(); return row_out(row)
@app.get("/api/reports/pipeline")
def pipeline_report(u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    rows=s.query(M.Application.status,func.count(M.Application.id)).group_by(M.Application.status).all()
    return {"pipeline":{k:v for k,v in rows},"total_applications":s.query(M.Application).count(),
            "note":"Scores support human decisions; no automatic rejection."}


@app.get("/api/reports/overview")
def reports_overview(u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    pipe={k:v for k,v in s.query(M.Application.status,func.count(M.Application.id)).group_by(M.Application.status).all()}
    skill_demand={}
    for j in s.query(M.Job).filter_by(status="published").all():
        for sk in (j.required_skills or []): skill_demand[sk]=skill_demand.get(sk,0)+1
    skill_supply={}
    for row in s.query(M.CandidateSkill).all(): skill_supply[row.name]=skill_supply.get(row.name,0)+1
    assessment_avgs=[]
    for a in s.query(M.Assessment).all():
        subs=s.query(M.AssessmentSubmission).filter_by(assessment_id=a.id).all()
        results=[s.query(M.AssessmentResult).filter_by(submission_id=x.id).first() for x in subs]
        results=[r for r in results if r and r.max_score]
        assessment_avgs.append({"assessment":a.title,"submissions":len(subs),
            "average_percent":round(sum(r.score/r.max_score*100 for r in results)/len(results),1) if results else 0})
    evidence={k:v for k,v in s.query(M.EvidenceRecord.status,func.count(M.EvidenceRecord.id)).group_by(M.EvidenceRecord.status).all()}
    interviews={k:v for k,v in s.query(M.InterviewSession.status,func.count(M.InterviewSession.id)).group_by(M.InterviewSession.status).all()}
    per_job=[{"job":j.title,"applications":s.query(M.Application).filter_by(job_id=j.id).count()}
             for j in s.query(M.Job).filter_by(status="published").all()]
    return {"pipeline":pipe,"total_applications":s.query(M.Application).count(),
      "skill_demand":dict(sorted(skill_demand.items(),key=lambda x:-x[1])),
      "skill_supply":dict(sorted(skill_supply.items(),key=lambda x:-x[1])[:15]),
      "assessment_averages":assessment_avgs,"evidence_by_status":evidence,
      "interviews_by_status":interviews,"applications_per_job":per_job,
      "candidates":s.query(M.User).filter_by(role="candidate").count(),
      "open_risk_flags":s.query(M.RiskFlag).filter_by(status="open").count(),
      "note":"Scores support human decisions; no automatic rejection."}

@app.get("/api/reports/export.csv")
def reports_export(type:str="applications",u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    buf=io.StringIO(); w=csv.writer(buf)
    if type=="candidates":
        w.writerow(["id","name","email","headline","skills","verified_skills","evidence_verified","assessment_avg","interview_avg","open_risk_flags"])
        for cand in s.query(M.User).filter_by(role="candidate").all():
            snap=candidate_snapshot(s,cand.id)
            prof=s.query(M.CandidateProfile).filter_by(user_id=cand.id).first()
            w.writerow([cand.id,cand.full_name,cand.email,prof.headline if prof else "",
                        "; ".join(snap["skills"]),"; ".join(snap["verified_skills"]),
                        snap["evidence_verified"],round(snap["assessment_avg"],1),
                        round(snap["interview_avg"],1),
                        s.query(M.RiskFlag).filter_by(candidate_id=cand.id,status="open").count()])
        filename="intelliview-candidates.csv"
    elif type=="jobs":
        w.writerow(["id","title","company","location","level","required_skills","status","applications"])
        for j in s.query(M.Job).order_by(M.Job.id).all():
            comp=s.get(M.Company,j.company_id) if j.company_id else None
            w.writerow([j.id,j.title,comp.name if comp else "",j.location,j.experience_level,
                        "; ".join(j.required_skills or []),j.status,
                        s.query(M.Application).filter_by(job_id=j.id).count()])
        filename="intelliview-jobs.csv"
    else:
        w.writerow(["application_id","candidate_name","candidate_email","job_title","status","match_score","matched_skills","missing_skills","applied_at"])
        for a in s.query(M.Application).order_by(M.Application.id).all():
            cand=s.get(M.User,a.candidate_id); j=s.get(M.Job,a.job_id)
            w.writerow([a.id,cand.full_name if cand else "",cand.email if cand else "",
                        j.title if j else "",a.status,a.match_score,
                        "; ".join((a.match_detail or {}).get("skill_match",[])),
                        "; ".join((a.match_detail or {}).get("missing_requirements",[])),
                        a.created_at.isoformat() if a.created_at else ""])
        filename="intelliview-applications.csv"
    audit(s,u.id,"report_export",type); s.commit()
    return Response(content=buf.getvalue(),media_type="text/csv",
                    headers={"Content-Disposition":f'attachment; filename="{filename}"'})

# ================= v1.3: depth of core flow =================
BUILTIN_TEMPLATES=[
 ("Frontend React Developer","Engineering",["React","TypeScript","REST API","Testing"],"Mid"),
 ("Python Backend Developer","Engineering",["Python","FastAPI","PostgreSQL","Docker"],"Mid"),
 ("Data Analyst","Data",["SQL","Excel","Power BI","Data Analysis"],"Entry"),
 ("UI/UX Designer","Design",["Figma","UI/UX","HTML","CSS"],"Mid"),
 ("Quran Teacher (Online)","Education",["Quran","Tajweed","Arabic","Teaching"],"Mid"),
 ("Customer Support Representative","Operations",["Communication","English","Excel"],"Entry"),
 ("Digital Marketer","Marketing",["SEO","Content Writing","Marketing"],"Mid"),
 ("Accountant","Finance",["Accounting","Excel","Communication"],"Mid")]

def seed_v13(s):
    """Idempotent v1.3 demo enrichment: templates, extra candidates, a
    completed demo interview with report, schedule slots, hired example."""
    recruiter=s.query(M.User).filter_by(role="recruiter").first()
    if not recruiter: return
    comp=s.query(M.Company).first()
    for title,cat,skills,level in BUILTIN_TEMPLATES:
        if not s.query(M.JobTemplate).filter_by(name=title,is_builtin=True).first():
            gen=generate_job_description(title,skills,level,comp.name if comp else "")
            s.add(M.JobTemplate(name=title,category=cat,title=title,required_skills=skills,
                experience_level=level,is_builtin=True,**{k:gen[k] for k in
                ("description","responsibilities","qualifications","assessment_criteria")}))
    extra=[("zainab@intelliview.demo","Zainab Tariq","React Developer","Faisalabad, Pakistan",
            ["React","JavaScript","CSS","Git","Testing"]),
           ("hamza@intelliview.demo","Hamza Sheikh","Python Developer","Multan, Pakistan",
            ["Python","Django","SQL","REST API","Linux"]),
           ("maryam@intelliview.demo","Maryam Aslam","Online Quran Teacher","Remote",
            ["Quran","Tajweed","Arabic","Teaching","Communication"])]
    new_users=[]
    for email,name,headline,loc,skills in extra:
        if s.query(M.User).filter_by(email=email).first(): continue
        cu=M.User(email=email,password_hash=hash_pw("Demo@12345"),full_name=name,role="candidate")
        s.add(cu); s.flush(); new_users.append(cu)
        s.add(M.CandidateProfile(user_id=cu.id,headline=headline,location=loc,
            summary=f"Demo candidate: {headline}. Seeded sample data for local evaluation.",
            education=["BS, Demo University, 2022"],experience=[f"{headline}, Demo Company, 2022-2025"]))
        for sk in skills:
            s.add(M.CandidateSkill(candidate_id=cu.id,name=sk,proficiency=70,source="seed",verified=(sk==skills[0])))
        s.add(M.Project(candidate_id=cu.id,name=f"{headline} portfolio project",
            description="Seeded sample project with measurable outcome.",url="https://example.com"))
        s.add(M.EvidenceRecord(candidate_id=cu.id,claim=f"{skills[0]} skill evidence",evidence_type="portfolio",
            source_url="https://example.com",consent=True,status="verified",
            ai_analysis="Demo verified evidence.",observations=["Seeded demo record."],confidence=88,
            reviewer_decision="verified"))
    s.flush()
    jobs=s.query(M.Job).filter_by(status="published").order_by(M.Job.id).all()
    if jobs and new_users:
        for i,cu in enumerate(new_users):
            j=jobs[i % len(jobs)]
            if not s.query(M.Application).filter_by(job_id=j.id,candidate_id=cu.id).first():
                m=match_candidate(row_out(j),candidate_snapshot(s,cu.id))
                s.add(M.Application(job_id=j.id,candidate_id=cu.id,
                    status=["screening","interview","hired"][i],match_score=m["score"],match_detail=m,
                    cover_note="Seeded demo application (v1.3)."))
    s.flush()
    # Completed demo AI interview so recruiter report/graphs/ranking are alive.
    ayesha=s.query(M.User).filter_by(email="ayesha@intelliview.demo").first()
    if ayesha and jobs and not s.query(M.InterviewSession).filter_by(candidate_id=ayesha.id,status="completed").first():
        job=next((j for j in jobs if "Python" in j.title),jobs[0])
        app_row=s.query(M.Application).filter_by(candidate_id=ayesha.id,job_id=job.id).first()
        sess=M.InterviewSession(candidate_id=ayesha.id,job_id=job.id,
            application_id=app_row.id if app_row else None,mode="video",interview_type="apply",
            status="completed",consent=True,attempt_number=1)
        s.add(sess); s.flush()
        if app_row: app_row.interview_session_id=sess.id
        demo_qa=[
         ("Introduce yourself and why you applied for this job.",
          "I am Ayesha Khan, a Python backend developer from Karachi with four years of experience building FastAPI services. I applied because this role matches my PostgreSQL and Docker work and I want to grow into API design ownership.","introduction",""),
         ("Your resume claims Python. Describe a real task where you used Python.",
          "In 2024 I built a school management REST API with Python and FastAPI, personally wrote the authentication and fee modules, and reduced report generation time by 40 percent for 1200 users because I profiled the SQL queries and added indexes. Evidence is on my GitHub portfolio.","matched_skill","Python"),
         ("Follow-up: you mentioned FastAPI. Hardest problem you solved with it?",
          "The hardest problem was slow fee reports. I traced it to N+1 queries, rewrote them with joins in PostgreSQL, added Redis caching for static data, and verified with load tests that response time fell from 3 seconds to 400 milliseconds.","followup","FastAPI"),
         ("This job needs Docker. What do you know and how would you learn more?",
          "I have containerised FastAPI apps with Docker Compose for two projects, including environment variables and health checks. In the first month I would learn your deployment pipeline and document every step I set up.","skill_gap","Docker")]
        items=[]
        for i,(qtext,atext,kind,skill) in enumerate(demo_qa):
            q=M.InterviewQuestion(session_id=sess.id,question=qtext,order_index=i,kind=kind,skill=skill,
                why="Seeded demo interview question")
            s.add(q); s.flush()
            ev=evaluate_answer(qtext,atext,["Python","FastAPI","PostgreSQL","Docker"])
            act=activity_score({"face_present_percent":94,"looking_at_camera_percent":86,
                "speaking_percent":72,"long_pauses":0,"word_count":len(atext.split()),"duration_sec":52})
            integ=integrity_assessment({"tab_switches":0,"window_blurs":1 if i==0 else 0})
            ev={**ev,"activity":act,"integrity":integ}
            s.add(M.InterviewAnswer(session_id=sess.id,question_id=q.id,answer=atext,evaluation=ev,
                activity=act,integrity=integ,duration_sec=52))
            items.append({"question":qtext,"kind":kind,"skill":skill,"answer":atext,
                "score":ev["score"],"notes":ev["notes"],"activity":act,
                "activity_score":act["activity_score"],"integrity":integ,
                "duration_sec":52,"recording_ref":""})
        match=(app_row.match_detail if app_row else match_candidate(row_out(job),candidate_snapshot(s,ayesha.id)))
        report=interview_report(ayesha.full_name,job.title,match,items)
        integ_all=integrity_assessment({"window_blurs":1})
        report={**report,"integrity":integ_all,"is_practice":False,"attempt_number":1}
        sess.integrity=integ_all
        sess.evaluation={"average_score":report["answer_quality_avg"],"answers":len(items),
            "report":report,"integrity":integ_all,
            "method":"Answer-content rubric plus activity indicators only. No facial/emotion/personality scoring."}
        sess.summary=(f"AI video interview for {job.title} completed by {ayesha.full_name}: "
            f"{len(items)} answers, answer quality {report['answer_quality_avg']}/100, "
            f"activity {report['activity_avg']}/100, resume match {report['match_score']}. "
            "Seeded demo report. Human review required.")
        s.add(M.InterviewTranscript(session_id=sess.id,
            transcript="\n".join(f"Interviewer: {q}\nCandidate: {a}\n" for q,a,_,_ in demo_qa)))
    for cand in s.query(M.User).filter_by(role="candidate").all():
        if s.query(M.ExtractedResumeData).filter_by(candidate_id=cand.id).first(): continue
        prof=s.query(M.CandidateProfile).filter_by(user_id=cand.id).first()
        skills=[x.name for x in s.query(M.CandidateSkill).filter_by(candidate_id=cand.id).all()]
        if not skills: continue
        resume=M.Resume(candidate_id=cand.id,filename="demo-resume.txt",stored_path="",
            content_type="text/plain",raw_text=f"{cand.full_name}\n{cand.email}\nSkills\n{', '.join(skills)}\n")
        s.add(resume); s.flush()
        s.add(M.ExtractedResumeData(resume_id=resume.id,candidate_id=cand.id,data={
            "name":cand.full_name,"email":cand.email,"phone":"","skills":skills,
            "summary":prof.summary if prof else "","education":prof.education if prof else [],
            "experience":prof.experience if prof else [],
            "projects":[{"name":x.name,"description":x.description,"url":x.url}
                        for x in s.query(M.Project).filter_by(candidate_id=cand.id).all()],
            "certifications":[],"parser":"Seeded demo resume data"}))
    # Open schedule slots for the next days (demo)
    if not s.query(M.InterviewSchedule).first():
        base=datetime.now(timezone.utc)+timedelta(days=1)
        for i,(day,hour) in enumerate([(0,10),(0,14),(1,11),(2,15),(3,10)]):
            starts=(base+timedelta(days=day)).replace(hour=hour,minute=0,second=0,microsecond=0)
            s.add(M.InterviewSchedule(recruiter_id=recruiter.id,starts_at=starts.isoformat(),
                duration_min=30,timezone="Asia/Karachi",status="open",
                note="Human interview slot (demo)",meeting_note="Video call link shared after booking."))
    if not s.query(M.PlatformSetting).filter_by(key="interview_policy").first():
        s.add(M.PlatformSetting(key="interview_policy",
            value={"retake_limit_default":1,"question_preview_seconds_default":10,"followups_enabled":True}))
    s.commit()

class PolicyIn(BaseModel):
    retake_limit:int=1; question_preview_seconds:int=10; followups_enabled:bool=True
class ScheduleIn(BaseModel):
    starts_at:str; duration_min:int=30; timezone:str="Asia/Karachi"; note:str=""; meeting_note:str=""
    candidate_id:int|None=None; application_id:int|None=None; job_id:int|None=None
class RescheduleIn(BaseModel): starts_at:str
class TemplateIn(BaseModel):
    name:str; category:str="General"; title:str=""; description:str=""; required_skills:list=[]
    experience_level:str="Mid"; qualifications:str=""; responsibilities:str=""
    assessment_criteria:str=""; location:str="Remote"

def _session_questions(s,sid):
    answered={a.question_id:a for a in s.query(M.InterviewAnswer).filter_by(session_id=sid).all()}
    out=[]
    for q in s.query(M.InterviewQuestion).filter_by(session_id=sid).order_by(M.InterviewQuestion.order_index).all():
        out.append({"id":q.id,"question":q.question,"kind":q.kind,"skill":q.skill,"why":q.why or "",
                    "parent_question_id":q.parent_question_id,"answered":q.id in answered})
    return out

@app.get("/api/interviews/{sid}/state")
def interview_state(sid:int,u=Depends(current_user),s:Session=Depends(db)):
    """Reliable resume: candidate can reopen an interrupted interview and
    continue from the exact next unanswered question."""
    sess=s.get(M.InterviewSession,sid)
    if not sess: raise HTTPException(404,"Interview not found")
    if u.role=="candidate" and sess.candidate_id!=u.id: raise HTTPException(403,"Forbidden")
    qs=_session_questions(s,sid)
    nxt=next((q for q in qs if not q["answered"]),None)
    job=s.get(M.Job,sess.job_id) if sess.job_id else None
    attempts=s.query(M.InterviewSession).filter_by(candidate_id=sess.candidate_id,
        application_id=sess.application_id).count() if sess.application_id else (sess.attempt_number or 1)
    retake_limit=(job.retake_limit if job and job.retake_limit is not None else 1)
    return {"session_id":sid,"status":sess.status,"mode":sess.mode,"is_practice":bool(sess.is_practice),
      "consent":bool(sess.consent),"attempt_number":sess.attempt_number or 1,"attempts_used":attempts,
      "retake_limit":retake_limit,"retakes_remaining":max(0,retake_limit+1-attempts),
      "question_preview_seconds":(job.question_preview_seconds if job and job.question_preview_seconds is not None else 10),
      "questions":qs,"next_question":nxt,
      "answered":sum(1 for q in qs if q["answered"]),"total":len(qs)}

@app.post("/api/interviews/practice")
def practice_interview(u=Depends(require("candidate")),s:Session=Depends(db)):
    sess=M.InterviewSession(candidate_id=u.id,mode="video",interview_type="practice",
        status="awaiting_consent",consent=False,is_practice=True)
    s.add(sess); s.flush()
    extracted=get_extracted(s,u.id); skills=extracted.get("skills") or ["your main skill"]
    qs=[{"question":f"Practice: introduce yourself in 60 seconds for a role using {skills[0]}.","kind":"practice","skill":skills[0],"why":"Practice opening"},
        {"question":f"Practice: describe your strongest {skills[0]} project, your personal role, and one measurable result.","kind":"practice","skill":skills[0],"why":"Practice project question"},
        {"question":"Practice: tell me about a difficult problem you solved. How did you find the root cause?","kind":"practice","skill":"","why":"Practice problem solving"},
        {"question":"Practice: why should a recruiter shortlist you? Name your strongest evidence.","kind":"practice","skill":"","why":"Practice closing"}]
    qrows=[]
    for i,q in enumerate(qs):
        row=M.InterviewQuestion(session_id=sess.id,question=q["question"],order_index=i,
            kind=q["kind"],skill=q["skill"],why=q["why"]); s.add(row); s.flush(); qrows.append({**q,"id":row.id})
    s.add(M.InterviewTranscript(session_id=sess.id,transcript=""))
    audit(s,u.id,"practice_start"); s.commit()
    return {"session_id":sess.id,"mode":"video","status":sess.status,"is_practice":True,
      "question_preview_seconds":10,"questions":qrows,
      "note":"Practice mode: feedback is only for you. Nothing is sent to recruiters."}

@app.post("/api/interviews/{sid}/retake")
def retake_interview(sid:int,u=Depends(require("candidate")),s:Session=Depends(db)):
    old=s.get(M.InterviewSession,sid)
    if not old or old.candidate_id!=u.id: raise HTTPException(404,"Interview not found")
    if old.is_practice: raise HTTPException(400,"Practice interviews can be started again from Practice mode")
    job=s.get(M.Job,old.job_id) if old.job_id else None
    limit=(job.retake_limit if job and job.retake_limit is not None else 1)
    attempts=s.query(M.InterviewSession).filter_by(candidate_id=u.id,application_id=old.application_id).count()
    if attempts>limit:
        raise HTTPException(403,f"Retake policy: {limit} retake(s) allowed for this job and all have been used. Contact the recruiter if you need another attempt.")
    sess=M.InterviewSession(candidate_id=u.id,job_id=old.job_id,application_id=old.application_id,
        mode="video",interview_type=old.interview_type,status="awaiting_consent",consent=False,
        attempt_number=attempts+1,retake_of_id=old.id)
    s.add(sess); s.flush()
    qrows=[]
    originals=[q for q in s.query(M.InterviewQuestion).filter_by(session_id=sid)
               .order_by(M.InterviewQuestion.order_index).all() if q.kind!="followup"]
    for i,q in enumerate(originals):
        row=M.InterviewQuestion(session_id=sess.id,question=q.question,order_index=i,
            kind=q.kind,skill=q.skill,why=q.why or ""); s.add(row); s.flush()
        qrows.append({"id":row.id,"question":q.question,"kind":q.kind,"skill":q.skill,"why":q.why or ""})
    s.add(M.InterviewTranscript(session_id=sess.id,transcript=""))
    app_row=s.get(M.Application,old.application_id) if old.application_id else None
    if app_row: app_row.interview_session_id=sess.id; app_row.status="interview"
    audit(s,u.id,"interview_retake",str(sess.attempt_number)); s.commit()
    return {"session_id":sess.id,"attempt_number":sess.attempt_number,"retakes_remaining":max(0,limit+1-(attempts+1)),
      "question_preview_seconds":(job.question_preview_seconds if job and job.question_preview_seconds is not None else 10),
      "questions":qrows,"status":sess.status}

@app.put("/api/jobs/{jid}/interview-policy")
def job_policy(jid:int,body:PolicyIn,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    j=s.get(M.Job,jid)
    if not j: raise HTTPException(404,"Job not found")
    if u.role=="recruiter" and j.recruiter_id!=u.id: raise HTTPException(403,"Forbidden")
    j.retake_limit=max(0,min(5,body.retake_limit))
    j.question_preview_seconds=max(0,min(60,body.question_preview_seconds))
    j.followups_enabled=bool(body.followups_enabled)
    audit(s,u.id,"job_interview_policy",j.title); s.commit()
    return {"job_id":jid,"retake_limit":j.retake_limit,
            "question_preview_seconds":j.question_preview_seconds,"followups_enabled":bool(j.followups_enabled)}

@app.get("/api/ranking")
def ranking(job_id:int|None=None,stage:str="",skill:str="",q:str="",sort:str="weighted",
            u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    rows=[]
    apps=s.query(M.Application).all()
    if job_id: apps=[a for a in apps if a.job_id==job_id]
    if stage: apps=[a for a in apps if a.status==stage]
    for a in apps:
        cand=s.get(M.User,a.candidate_id); job=s.get(M.Job,a.job_id)
        if not cand: continue
        snap=candidate_snapshot(s,cand.id)
        if skill and skill.lower() not in [x.lower() for x in snap["skills"]]: continue
        if q and q.lower() not in ((cand.full_name or "")+" "+cand.email+" "+" ".join(snap["skills"])).lower(): continue
        sess=s.get(M.InterviewSession,a.interview_session_id) if a.interview_session_id else None
        report=(sess.evaluation or {}).get("report",{}) if sess else {}
        weighted=weighted_score({"match":a.match_score or 0,
            "interview":report.get("answer_quality_avg",snap["interview_avg"]),
            "assessment":snap["assessment_avg"],"evidence":min(100,snap["evidence_verified"]*34),
            "activity":report.get("activity_avg",0)})
        rows.append({"rank":0,"candidate_id":cand.id,"candidate_name":cand.full_name,"email":cand.email,
          "job_id":a.job_id,"job_title":job.title if job else "","application_id":a.id,"stage":a.status,
          "match_score":a.match_score,"interview_session_id":a.interview_session_id,
          "interview_status":sess.status if sess else "not_started",
          "integrity_level":(sess.integrity or {}).get("level","none") if sess else "none",
          "skills":snap["skills"],"verified_skills":snap["verified_skills"],
          "radar":{"Match":a.match_score or 0,"Interview":report.get("answer_quality_avg",snap["interview_avg"]),
                   "Assessment":round(snap["assessment_avg"],1),
                   "Evidence":min(100,snap["evidence_verified"]*34),
                   "Activity":report.get("activity_avg",0)},
          **weighted})
    key={"weighted":lambda x:-x["weighted_score"],"match":lambda x:-(x["match_score"] or 0),
         "interview":lambda x:-x["radar"]["Interview"],"name":lambda x:(x["candidate_name"] or "").lower()}
    rows=sorted(rows,key=key.get(sort,key["weighted"]))
    for i,r in enumerate(rows): r["rank"]=i+1
    return {"job_id":job_id,"count":len(rows),"ranking":rows,
      "formula":"Weighted: Match 35 + Interview quality 25 + Assessment 15 + Evidence 15 + Activity 10.",
      "note":"Ranking supports human shortlisting. No candidate is auto-rejected by rank or score."}

@app.get("/api/analytics")
def analytics(u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    stages=["applied","interview","screening","assessment","offer","hired","rejected","withdrawn"]
    counts={k:v for k,v in s.query(M.Application.status,func.count(M.Application.id)).group_by(M.Application.status).all()}
    total=s.query(M.Application).count()
    funnel=[]; prev=None
    for st in stages:
        c=counts.get(st,0)
        funnel.append({"stage":st,"count":c,
            "percent_of_total":round(c/total*100,1) if total else 0,
            "conversion_from_previous":(round(c/prev*100,1) if prev else None)})
        if st not in ("rejected","withdrawn"): prev=c if c else prev
    hired=[a for a in s.query(M.Application).filter(M.Application.status.in_(["hired","offer"])).all()
           if a.created_at and a.updated_at]
    tth=[max(0,(a.updated_at-a.created_at).total_seconds()/86400) for a in hired]
    demand={}; supply={}
    for j in s.query(M.Job).filter_by(status="published").all():
        for sk in (j.required_skills or []): demand[sk]=demand.get(sk,0)+1
    for row in s.query(M.CandidateSkill).all(): supply[row.name]=supply.get(row.name,0)+1
    skill_gap=sorted([{"skill":sk,"demand":d,"supply":supply.get(sk,0),"gap":d-supply.get(sk,0)}
                      for sk,d in demand.items()],key=lambda x:-x["gap"])
    sessions=s.query(M.InterviewSession).filter_by(is_practice=False).all()
    completed=[x for x in sessions if x.status=="completed"]
    practice=s.query(M.InterviewSession).filter_by(is_practice=True).count()
    by_day={}
    for a in s.query(M.Application).all():
        if a.created_at: by_day[a.created_at.date().isoformat()]=by_day.get(a.created_at.date().isoformat(),0)+1
    return {"funnel":funnel,"total_applications":total,
      "time_to_hire_days_estimate":round(sum(tth)/len(tth),1) if tth else None,
      "time_to_hire_note":f"Estimate from {len(tth)} offer/hired application(s): days from application to last stage update. Small samples are unreliable.",
      "skill_demand_vs_supply":skill_gap,
      "interview_completion":{"started":len(sessions),"completed":len(completed),
        "rate_percent":round(len(completed)/len(sessions)*100,1) if sessions else 0,
        "practice_sessions":practice},
      "applications_by_day":dict(sorted(by_day.items())[-14:]),
      "avg_match_score":round(sum(a.match_score or 0 for a in s.query(M.Application).all())/total,1) if total else 0,
      "note":"Analytics describe the pipeline; they never auto-reject a candidate."}

@app.get("/api/interviews/{sid}/report.html")
def interview_report_html(sid:int,u=Depends(current_user),s:Session=Depends(db)):
    report=interview_report_view(sid,u,s)
    import html as _h
    def esc(x): return _h.escape(str(x if x is not None else ""))
    bars=""
    for title,data in (("Skill match breakdown",(report.get("graphs") or {}).get("skill_match",{})),
                       ("Answer quality per question",(report.get("graphs") or {}).get("answer_quality_per_question",{})),
                       ("Activity per question",(report.get("graphs") or {}).get("activity_per_question",{}))):
        bars+=f"<h2>{esc(title)}</h2>"
        for k,v in (data or {}).items():
            bars+=(f"<div class='row'><span>{esc(k)}</span><div class='track'>"
                   f"<div class='fill' style='width:{max(0,min(100,float(v or 0)))}%'></div></div><b>{esc(v)}</b></div>")
    qa=""
    for i,q in enumerate(report.get("questions") or []):
        qa+=(f"<section><h3>Q{i+1}. {esc(q.get('question'))}</h3>"
             f"<p><b>Answer:</b> {esc(q.get('answer') or 'No answer recorded.')}</p>"
             f"<p>Answer quality {esc(q.get('score'))}/100 · Activity {esc(q.get('activity_score'))}/100 "
             f"({esc((q.get('activity') or {}).get('label',''))}) · {round(q.get('duration_sec') or 0)}s</p>"
             f"<p class='muted'>Why asked: {esc(q.get('why'))}</p></section>")
    integ=report.get("integrity") or {}
    flags="".join(f"<li>{esc(f)}</li>" for f in integ.get("flags",[])) or "<li>No integrity signals flagged.</li>"
    doc=f"""<!doctype html><html><head><meta charset="utf-8">
<title>IntelliView Interview Report - {esc(report.get('candidate_name'))}</title>
<style>body{{font-family:Arial,sans-serif;margin:40px;color:#0f172a;line-height:1.5}}
h1{{color:#3730a3}}.track{{background:#eef2f7;height:12px;border-radius:99px;flex:1}}
.fill{{background:linear-gradient(90deg,#6366f1,#8b5cf6);height:100%;border-radius:99px}}
.row{{display:flex;gap:12px;align-items:center;margin:6px 0}}.row span{{width:180px;text-transform:capitalize}}
section{{border-top:1px solid #e5e7eb;padding:12px 0}}.muted{{color:#64748b;font-size:13px}}
@media print{{button{{display:none}}}}</style></head><body>
<button onclick="window.print()">Print / Save as PDF</button>
<h1>IntelliView AI Interview Report</h1>
<p><b>Candidate:</b> {esc(report.get('candidate_name'))} ({esc(report.get('candidate_email'))})<br>
<b>Job:</b> {esc(report.get('job_title'))} · <b>Attempt:</b> {esc(report.get('attempt_number'))}<br>
<b>Resume match:</b> {esc(report.get('match_score'))}/100 · <b>Answer quality:</b> {esc(report.get('answer_quality_avg'))}/100 ·
<b>Activity:</b> {esc(report.get('activity_avg'))}/100 · <b>Overall:</b> {esc(report.get('overall'))}/100 ·
<b>Weighted:</b> {esc((report.get('weighted') or {}).get('weighted_score'))}/100</p>
<p>{esc(report.get('match_explanation'))}</p>
<p>Matched skills: {esc(', '.join(report.get('matched_skills') or []))} ·
Missing: {esc(', '.join(report.get('missing_requirements') or []))}</p>
{bars}<h2>Integrity signals (human review prompts, not proof)</h2>
<p>Level: {esc(integ.get('level','none'))}</p><ul>{flags}</ul>
<p class="muted">{esc(integ.get('note',''))}</p>
<h2>Questions and answers</h2>{qa}
<p class="muted">{esc(report.get('note'))}</p></body></html>"""
    audit(s,u.id,"report_download",str(sid)); s.commit()
    return Response(content=doc,media_type="text/html",
        headers={"Content-Disposition":f'attachment; filename="intelliview-report-{sid}.html"'})

@app.get("/api/outbox")
def outbox(u=Depends(current_user),s:Session=Depends(db)):
    q=s.query(M.EmailOutbox)
    if u.role!="admin": q=q.filter_by(user_id=u.id)
    return {"note":"Email-style notification log. No SMTP server is configured, so entries are logged, not sent. In-app notifications are delivered.",
            "entries":[row_out(x) for x in q.order_by(M.EmailOutbox.id.desc()).limit(200).all()]}

@app.get("/api/schedules")
def list_schedules(u=Depends(current_user),s:Session=Depends(db)):
    q=s.query(M.InterviewSchedule)
    if u.role=="candidate":
        q=q.filter((M.InterviewSchedule.status=="open")|(M.InterviewSchedule.candidate_id==u.id))
    elif u.role=="recruiter":
        q=q.filter_by(recruiter_id=u.id)
    out=[]
    for x in q.order_by(M.InterviewSchedule.starts_at).all():
        cand=s.get(M.User,x.candidate_id) if x.candidate_id else None
        job=s.get(M.Job,x.job_id) if x.job_id else None
        out.append({**row_out(x),"candidate_name":cand.full_name if cand else "",
                    "job_title":job.title if job else ""})
    return out
@app.post("/api/schedules")
def create_schedule(body:ScheduleIn,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    x=M.InterviewSchedule(recruiter_id=u.id,starts_at=body.starts_at,duration_min=body.duration_min,
        timezone=body.timezone,note=body.note,meeting_note=body.meeting_note,
        candidate_id=body.candidate_id,application_id=body.application_id,job_id=body.job_id,
        status="booked" if body.candidate_id else "open")
    s.add(x); s.flush()
    if body.candidate_id:
        notify(s,body.candidate_id,"Interview scheduled",
               f"Your human interview is scheduled at {body.starts_at} ({body.timezone}). {body.meeting_note}")
    audit(s,u.id,"schedule_create",body.starts_at); s.commit(); return row_out(x)
@app.post("/api/schedules/{xid}/book")
def book_schedule(xid:int,u=Depends(require("candidate")),s:Session=Depends(db)):
    x=s.get(M.InterviewSchedule,xid)
    if not x or x.status!="open": raise HTTPException(409,"This slot is no longer open")
    x.candidate_id=u.id; x.status="booked"
    app_row=s.query(M.Application).filter_by(candidate_id=u.id).order_by(M.Application.id.desc()).first()
    if app_row: x.application_id=app_row.id; x.job_id=app_row.job_id
    notify(s,x.recruiter_id,"Interview slot booked",f"{u.full_name or u.email} booked {x.starts_at} ({x.timezone}).")
    notify(s,u.id,"Interview booked",f"Your human interview is at {x.starts_at} ({x.timezone}). {x.meeting_note}")
    audit(s,u.id,"schedule_book",str(xid)); s.commit(); return row_out(x)
@app.post("/api/schedules/{xid}/reschedule")
def reschedule(xid:int,body:RescheduleIn,u=Depends(current_user),s:Session=Depends(db)):
    x=s.get(M.InterviewSchedule,xid)
    if not x: raise HTTPException(404,"Schedule not found")
    if u.role=="candidate" and x.candidate_id!=u.id: raise HTTPException(403,"Forbidden")
    if u.role=="recruiter" and x.recruiter_id!=u.id: raise HTTPException(403,"Forbidden")
    old=x.starts_at; x.starts_at=body.starts_at; x.status="booked" if x.candidate_id else "open"
    other=x.recruiter_id if u.role=="candidate" else x.candidate_id
    if other: notify(s,other,"Interview rescheduled",f"Interview moved from {old} to {body.starts_at} ({x.timezone}).")
    audit(s,u.id,"schedule_reschedule",str(xid)); s.commit(); return row_out(x)
@app.post("/api/schedules/{xid}/cancel")
def cancel_schedule(xid:int,u=Depends(current_user),s:Session=Depends(db)):
    x=s.get(M.InterviewSchedule,xid)
    if not x: raise HTTPException(404,"Schedule not found")
    if u.role=="candidate" and x.candidate_id!=u.id: raise HTTPException(403,"Forbidden")
    if u.role=="recruiter" and x.recruiter_id!=u.id: raise HTTPException(403,"Forbidden")
    x.status="cancelled"
    other=x.recruiter_id if u.role=="candidate" else x.candidate_id
    if other: notify(s,other,"Interview cancelled",f"The interview at {x.starts_at} ({x.timezone}) was cancelled.")
    audit(s,u.id,"schedule_cancel",str(xid)); s.commit(); return row_out(x)

@app.get("/api/job-templates")
def job_templates(u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    rows=s.query(M.JobTemplate).filter((M.JobTemplate.is_builtin==True)|(M.JobTemplate.owner_id==u.id)).all()
    return [row_out(x) for x in rows]
@app.post("/api/job-templates")
def save_template(body:TemplateIn,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    x=M.JobTemplate(owner_id=u.id,is_builtin=False,**body.model_dump()); s.add(x); s.flush()
    audit(s,u.id,"template_save",body.name); s.commit(); return row_out(x)
@app.post("/api/job-templates/{tid}/create-job")
def job_from_template(tid:int,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    tpl=s.get(M.JobTemplate,tid)
    if not tpl: raise HTTPException(404,"Template not found")
    comp=None
    if u.role=="recruiter":
        prof=s.query(M.RecruiterProfile).filter_by(user_id=u.id).first()
        comp=s.get(M.Company,prof.company_id) if prof and prof.company_id else None
    j=M.Job(recruiter_id=u.id,company_id=comp.id if comp else None,title=tpl.title or tpl.name,
        description=tpl.description,required_skills=tpl.required_skills or [],
        experience_level=tpl.experience_level,qualifications=tpl.qualifications,
        responsibilities=tpl.responsibilities,assessment_criteria=tpl.assessment_criteria,
        location=tpl.location,status="published")
    s.add(j); s.flush(); audit(s,u.id,"job_from_template",tpl.name); s.commit(); return job_out(s,j)

@app.post("/api/candidates/bulk-import")
async def bulk_import(files:list[UploadFile]=File(...),u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    if len(files)>20: raise HTTPException(400,"Import at most 20 resumes at a time")
    created=[]; skipped=[]; errors=[]
    for file in files:
        try:
            stored,content=await save_upload(file,{".pdf",".docx",".txt"})
            text=extract_text(file.filename or "resume.txt",content)
            data=parse_resume(text)
            email=(data.get("email") or "").lower()
            if not email or "@" not in email:
                email=f"import-{hashlib.md5(content).hexdigest()[:10]}@intelliview.local"
            if s.query(M.User).filter_by(email=email).first():
                skipped.append({"file":file.filename,"email":email,"reason":"Candidate already exists"}); continue
            cand=M.User(email=email,password_hash=hash_pw(secrets.token_hex(16)),
                full_name=data.get("name") or Path(file.filename or "Imported Candidate").stem,role="candidate")
            s.add(cand); s.flush(); s.add(M.CandidateProfile(user_id=cand.id))
            resume=M.Resume(candidate_id=cand.id,filename=file.filename,stored_path=stored,
                content_type=file.content_type or "",raw_text=text[:200000]); s.add(resume); s.flush()
            s.add(M.ExtractedResumeData(resume_id=resume.id,candidate_id=cand.id,data=data))
            sync_candidate_records(s,cand,data)
            s.add(M.EmailOutbox(user_id=cand.id,to_email=email,subject="Your profile was imported to IntelliView AI",
                body="A recruiter imported your resume. Ask the recruiter for account access; no email was sent by this local system.",
                event="bulk_import",status="logged_not_sent"))
            created.append({"file":file.filename,"candidate_id":cand.id,"name":cand.full_name,
                            "email":email,"skills":data.get("skills") or []})
            update_career_twin(s,cand.id,"bulk import")
        except HTTPException as e:
            errors.append({"file":file.filename,"error":e.detail})
        except Exception as e:
            errors.append({"file":file.filename,"error":str(e)[:200]})
    audit(s,u.id,"bulk_import",f"created={len(created)} skipped={len(skipped)} errors={len(errors)}")
    s.commit()
    return {"created":created,"skipped":skipped,"errors":errors,
            "note":"Imported candidates are searchable and rankable immediately. No emails were sent; entries are in the outbox log."}

class SkillIn(BaseModel): name:str
@app.get("/api/skills/dictionary")
def skill_dictionary(u=Depends(current_user),s:Session=Depends(db)):
    from .ai_engine import SKILL_LEXICON
    row=s.query(M.PlatformSetting).filter_by(key="skill_dictionary").first()
    learned=sorted((row.value or {}).values(),key=lambda x:-x.get("count",0)) if row else []
    return {"dictionary_skills":SKILL_LEXICON,"learned_custom_skills":learned,
            "note":"Unknown skills are never rejected: resume Skills sections, recruiter custom skills and JD terms are extracted dynamically with lower confidence, then learned here."}
@app.post("/api/skills/dictionary")
def add_dictionary_skill(body:SkillIn,u=Depends(require("recruiter","admin")),s:Session=Depends(db)):
    if not body.name.strip(): raise HTTPException(400,"Skill name required")
    learn_skills(s,[body.name.strip()],"recruiter_added"); s.commit()
    return {"added":body.name.strip(),"confidence":skill_confidence(body.name.strip(),"recruiter_custom")}

# v1.3 single-service hosting (Render free): backend also serves the built
# frontend when frontend/dist exists, so one service is the whole product.
from fastapi.staticfiles import StaticFiles
_FRONTEND_DIST = BASE/"frontend"/"dist"
if _FRONTEND_DIST.exists():
    if (_FRONTEND_DIST/"assets").exists():
        app.mount("/assets", StaticFiles(directory=_FRONTEND_DIST/"assets"), name="assets")
    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404,"Not found")
        candidate=_FRONTEND_DIST/full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_FRONTEND_DIST/"index.html")

