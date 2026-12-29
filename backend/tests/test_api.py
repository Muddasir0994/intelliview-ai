import os, io, sys
os.environ["DATABASE_URL"]="sqlite:///./test_intelliview.db"
if os.path.exists("./test_intelliview.db"): os.remove("./test_intelliview.db")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi.testclient import TestClient
from app.main import app

client=TestClient(app)
def auth(email,pw="Demo@12345"):
    r=client.post("/api/auth/login",json={"email":email,"password":pw}); assert r.status_code==200,r.text
    return {"Authorization":"Bearer "+r.json()["token"]}

def test_health_and_seed():
    with client:
        r=client.get("/api/health"); assert r.status_code==200 and r.json()["users"]>=3
        assert client.get("/api/jobs").json()

def test_roles_blocked():
    with client:
        h=auth("candidate@intelliview.demo")
        assert client.get("/api/admin/users",headers=h).status_code==403
        assert client.post("/api/jobs",headers=h,json={"title":"X"}).status_code==403
        assert client.get("/api/dashboard").status_code==401

def test_register_resume_agent_evidence():
    with client:
        r=client.post("/api/auth/register",json={"email":"newcand@test.io","password":"Password123","full_name":"Test Candidate","role":"candidate"})
        assert r.status_code==200,r.text; h={"Authorization":"Bearer "+r.json()["token"]}
        resume=b"Test Candidate\ntest@example.com\n+92 300 1234567\nSummary\nReact developer with Python experience.\nSkills\nReact, TypeScript, Python, SQL\nProjects\nPortfolio App built with React and REST API https://github.com/example/app\nEducation\nBS Computer Science 2022\nExperience\nFrontend Developer 2022-2025\nCertifications\nReact Certificate 2024\n"
        r=client.post("/api/resumes/upload",headers=h,files={"file":("resume.txt",io.BytesIO(resume),"text/plain")})
        assert r.status_code==200,r.text
        ex=r.json()["extracted"]; assert ex["email"]=="test@example.com" and "React" in ex["skills"]
        r=client.post("/api/agent/start",headers=h); assert r.status_code==200
        cid=r.json()["conversation_id"]; assert "Portfolio" in r.json()["messages"][0]["content"] or "React" in r.json()["messages"][0]["content"]
        r=client.post(f"/api/agent/{cid}/message",headers=h,json={"content":"I built the portfolio app in 2024 using React and TypeScript, personally wrote the components and API integration, and it improved load time by 30 percent for 500 users. Evidence: https://github.com/example/app"})
        assert r.status_code==200 and r.json()["reply"]
        # evidence requires consent, URL alone not verified
        assert client.post("/api/evidence",headers=h,json={"claim":"React skill","source_url":"https://github.com/example","consent":False}).status_code==400
        r=client.post("/api/evidence",headers=h,json={"claim":"React skill evidence","source_url":"https://github.com/example/app","consent":True})
        assert r.status_code==200 and r.json()["status"]=="under_review"; eid=r.json()["id"]
        hr=auth("recruiter@intelliview.demo")
        r=client.post(f"/api/evidence/{eid}/review",headers=hr,json={"decision":"verified","note":"Checked repo"})
        assert r.status_code==200 and r.json()["status"]=="verified"
        twin=client.get("/api/career-twin",headers=h).json()
        assert "React" in twin["data"]["skills"]

def test_job_apply_match_assessment_interview():
    with client:
        hr=auth("recruiter@intelliview.demo"); hc=auth("candidate@intelliview.demo")
        gen=client.post("/api/jobs/generate-description",headers=hr,json={"title":"Python Developer","required_skills":["Python","FastAPI"],"experience_level":"Mid"})
        assert gen.status_code==200 and "Python" in gen.json()["description"]
        job=client.post("/api/jobs",headers=hr,json={"title":"Python Developer","description":gen.json()["description"],"required_skills":["Python","React"]}).json()
        r=client.post(f"/api/jobs/{job['id']}/apply",headers=hc,json={"cover_note":"Interested"})
        assert r.status_code==200,r.text; assert r.json()["match"]["score"]>0
        assert client.post(f"/api/jobs/{job['id']}/apply",headers=hc,json={}).status_code==409
        assessments=client.get("/api/assessments",headers=hc).json(); a=assessments[0]
        answers={}
        for q in a["questions"]:
            if q["qtype"]=="mcq": answers[str(q["id"])]=q["options"][0] if "useEffect" in q["question"] else "POST"
            elif q["qtype"]=="coding": answers[str(q["id"])]="function sumEven(numbers){ return numbers.filter(n=>n%2===0).reduce((a,b)=>a+b,0); }"
            else: answers[str(q["id"])]="I would profile the page, check network requests and bundle size, measure rendering, then fix the slowest component and verify the improvement with repeatable tests because results matter."
        r=client.post(f"/api/assessments/{a['id']}/submit",headers=hc,json={"answers":answers})
        assert r.status_code==200 and r.json()["score"]>30
        # interview requires consent for voice
        assert client.post("/api/interviews/start",headers=hc,json={"mode":"voice","consent":False}).status_code==400
        r=client.post("/api/interviews/start",headers=hc,json={"mode":"voice","interview_type":"technical","consent":True})
        assert r.status_code==200; sid=r.json()["session_id"]
        for _ in range(len(r.json()["questions"])):
            rr=client.post(f"/api/interviews/{sid}/answer",headers=hc,json={"answer":"I used React and TypeScript in 2024 to build tested components, integrated REST APIs, measured performance and improved load time by 30 percent for real users because careful profiling solved the bottleneck."})
            assert rr.status_code==200,rr.text
        done=client.post(f"/api/interviews/{sid}/complete",headers=hc)
        assert done.status_code==200 and done.json()["evaluation"]["average_score"]>0
        compare=client.get(f"/api/candidates/compare?ids=1&job_id={job['id']}",headers=hr)
        assert compare.status_code==200 and compare.json()["candidates"]

def test_admin_and_persistence():
    with client:
        ha=auth("admin@intelliview.demo")
        assert client.get("/api/admin/stats",headers=ha).json()["users"]>=3
        assert client.get("/api/admin/audit-logs",headers=ha).json()
        # data persists in sqlite file across client sessions
        assert os.path.exists("./test_intelliview.db")
        jobs=client.get("/api/jobs").json(); assert len(jobs)>=2

def test_search_filters_and_candidate_detail():
    with client:
        hr=auth("recruiter@intelliview.demo")
        jobs=client.get("/api/jobs",params={"skill":"Python"}).json()
        assert jobs and all("Python" in j["required_skills"] for j in jobs)
        jobs=client.get("/api/jobs",params={"q":"data analyst"}).json()
        assert len(jobs)==1 and jobs[0]["title"]=="Data Analyst"
        assert client.get("/api/jobs",params={"level":"Entry"}).json()
        cands=client.get("/api/candidates",headers=hr,params={"skill":"Figma"}).json()
        assert len(cands)==1 and cands[0]["name"]=="Fatima Noor"
        detail=client.get(f"/api/candidates/{cands[0]['id']}",headers=hr)
        assert detail.status_code==200
        d=detail.json(); assert d["projects"] and "Figma" in d["skills"] and "applications" in d
        # compare route still works alongside detail route
        cmp=client.get("/api/candidates/compare?ids=1",headers=hr)
        assert cmp.status_code==200 and cmp.json()["candidates"]

def test_reports_and_csv_export():
    with client:
        hr=auth("recruiter@intelliview.demo"); hc=auth("candidate@intelliview.demo")
        r=client.get("/api/reports/overview",headers=hr); assert r.status_code==200
        d=r.json()
        assert d["total_applications"]>=6 and d["skill_demand"] and d["assessment_averages"]
        assert client.get("/api/reports/overview",headers=hc).status_code==403
        for t in ("applications","candidates","jobs"):
            r=client.get("/api/reports/export.csv",headers=hr,params={"type":t})
            assert r.status_code==200 and "text/csv" in r.headers["content-type"]
            assert r.text.splitlines()[0] and len(r.text.splitlines())>=2
        assert "candidate_name" in client.get("/api/reports/export.csv",headers=hr).text.splitlines()[0]

def test_notifications_and_account_settings():
    with client:
        hc=auth("candidate@intelliview.demo")
        notes=client.get("/api/notifications",headers=hc).json(); assert notes
        r=client.post("/api/notifications/read-all",headers=hc); assert r.status_code==200
        assert all(n["is_read"] for n in client.get("/api/notifications",headers=hc).json())
        # wrong current password rejected, name update works
        assert client.put("/api/profile/account",headers=hc,
            json={"current_password":"wrong","new_password":"NewPassword123"}).status_code==400
        r=client.put("/api/profile/account",headers=hc,json={"full_name":"Demo Candidate"})
        assert r.status_code==200 and r.json()["full_name"]=="Demo Candidate"
        dash=client.get("/api/dashboard",headers=hc).json()
        assert "profile_completeness" in dash and "recent_applications" in dash
        hr=auth("recruiter@intelliview.demo")
        rdash=client.get("/api/dashboard",headers=hr).json()
        assert rdash["pipeline"] and rdash["recent_applications"]

def _minimal_pdf(lines):
    text=" ".join(f"({l}) Tj 0 -16 Td" for l in lines)
    stream=f"BT /F1 12 Tf 50 750 Td {text} ET".encode()
    objs=[b"<< /Type /Catalog /Pages 2 0 R >>",
          b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
          b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
          b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
          b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out=b"%PDF-1.4\n"; offsets=[]
    for i,o in enumerate(objs,1):
        offsets.append(len(out)); out+=b"%d 0 obj\n%s\nendobj\n" % (i,o)
    xref=len(out)
    out+=b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs)+1)
    for off in offsets: out+=b"%010d 00000 n \n" % off
    out+=b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objs)+1, xref)
    return out

def test_pdf_and_docx_resume_parsing():
    with client:
        r=client.post("/api/auth/register",json={"email":"pdfcand@test.io","password":"Password123","full_name":"Pdf Candidate","role":"candidate"})
        assert r.status_code==200,r.text; h={"Authorization":"Bearer "+r.json()["token"]}
        pdf=_minimal_pdf(["Pdf Candidate","pdf@example.com","Skills","Python, FastAPI, SQL",
                          "Projects","Billing API built with FastAPI","Education","BS Computer Science 2020",
                          "Experience","Backend Developer 2020-2025"])
        r=client.post("/api/resumes/upload",headers=h,files={"file":("resume.pdf",io.BytesIO(pdf),"application/pdf")})
        assert r.status_code==200,r.text
        ex=r.json()["extracted"]; assert ex["email"]=="pdf@example.com" and "Python" in ex["skills"]
        import docx
        doc=docx.Document()
        for line in ["Docx Candidate","docx@example.com","Skills","React, TypeScript, Testing",
                     "Projects","Shop UI built with React","Education","BS Software Engineering 2021",
                     "Experience","Frontend Developer 2021-2025","Certifications","React Certificate 2024"]:
            doc.add_paragraph(line)
        buf=io.BytesIO(); doc.save(buf)
        r=client.post("/api/resumes/upload",headers=h,files={"file":("resume.docx",io.BytesIO(buf.getvalue()),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
        assert r.status_code==200,r.text
        ex=r.json()["extracted"]; assert ex["email"]=="docx@example.com" and "React" in ex["skills"]
        # agent asks about certification too
        r=client.post("/api/agent/start",headers=h); assert r.status_code==200

def test_apply_triggers_ai_video_interview_and_report():
    with client:
        hr=auth("recruiter@intelliview.demo")
        r=client.post("/api/auth/register",json={"email":"applycand@test.io","password":"Password123","full_name":"Apply Candidate","role":"candidate"})
        assert r.status_code==200,r.text; hc={"Authorization":"Bearer "+r.json()["token"]}
        resume=b"Apply Candidate\napply@example.com\nSkills\nReact, TypeScript, Python, SQL\nProjects\nShop App built with React https://github.com/example/shop\nEducation\nBS Computer Science 2022\nExperience\nFrontend Developer 2022-2025\n"
        assert client.post("/api/resumes/upload",headers=hc,files={"file":("resume.txt",io.BytesIO(resume),"text/plain")}).status_code==200
        job=client.post("/api/jobs",headers=hr,json={"title":"React Developer","description":"Build React apps.","responsibilities":"Build and test React features","required_skills":["React","Docker"]}).json()
        r=client.post(f"/api/jobs/{job['id']}/apply",headers=hc,json={})
        assert r.status_code==200,r.text; data=r.json()
        assert data["status"]=="interview" and data["processing_steps"]
        iv=data["interview"]; assert iv["mode"]=="video" and iv["status"]=="awaiting_consent"
        qs=iv["questions"]; assert len(qs)>=4
        assert any(q["kind"]=="matched_skill" and q["skill"]=="React" for q in qs)
        assert any(q["kind"]=="skill_gap" and q["skill"]=="Docker" for q in qs)
        sid=iv["session_id"]
        # cannot answer before consent
        assert client.post(f"/api/interviews/{sid}/answer",headers=hc,json={"answer":"hello"}).status_code==403
        assert client.post(f"/api/interviews/{sid}/consent",headers=hc,json={"consent":True}).status_code==200
        for q in qs:
            rr=client.post(f"/api/interviews/{sid}/answer",headers=hc,json={
              "answer":"I built React features in 2024 with TypeScript and REST APIs, personally wrote components and tests, and improved load time by 30 percent for 500 users because I profiled and fixed the bottleneck. Evidence https://github.com/example/shop",
              "activity":{"face_present_percent":92,"looking_at_camera_percent":85,"speaking_percent":70,"long_pauses":0},
              "duration_sec":45})
            assert rr.status_code==200,rr.text
            assert rr.json()["activity"]["active"] is True
            # per-question video upload
            up=client.post(f"/api/interviews/{sid}/recording",headers=hc,
                files={"file":("answer.webm",io.BytesIO(b"fake-webm-bytes"),"video/webm")},
                data={"question_id":str(q["id"]),"duration_sec":"45"})
            assert up.status_code==200,up.text
        done=client.post(f"/api/interviews/{sid}/complete",headers=hc)
        assert done.status_code==200,done.text
        report=done.json()["report"]
        assert report["candidate_name"]=="Apply Candidate" and report["job_title"]=="React Developer"
        assert report["graphs"]["answer_quality_per_question"] and report["graphs"]["activity_per_question"]
        assert report["questions"][0]["recording_ref"]
        # recruiter reads full report and can fetch a recording
        rep=client.get(f"/api/interviews/{sid}/report",headers=hr)
        assert rep.status_code==200 and rep.json()["questions"][0]["answer"]
        assert "No facial emotion" in rep.json()["note"]
        rec_name=rep.json()["questions"][0]["recording_ref"]
        assert client.get(f"/api/recordings/{rec_name}",headers=hr).status_code==200
        # another candidate cannot read this report
        other=auth("candidate@intelliview.demo")
        assert client.get(f"/api/interviews/{sid}/report",headers=other).status_code==403
        # application moved to screening after interview
        apps=client.get("/api/applications",headers=hc).json()
        assert any(a["id"]==data["application_id"] and a["status"]=="screening" for a in apps)

def test_v13_followup_integrity_state_retake_policy():
    with client:
        hr=auth("recruiter@intelliview.demo")
        r=client.post("/api/auth/register",json={"email":"v13cand@test.io","password":"Password123","full_name":"V13 Candidate","role":"candidate"})
        hc={"Authorization":"Bearer "+r.json()["token"]}
        resume=b"V13 Candidate\nv13@example.com\nSkills\nReact, TypeScript, SQL\nProjects\nShop App with React https://github.com/example/shop\nEducation\nBS CS 2022\nExperience\nFrontend Developer 2022-2025\n"
        assert client.post("/api/resumes/upload",headers=hc,files={"file":("r.txt",io.BytesIO(resume),"text/plain")}).status_code==200
        job=client.post("/api/jobs",headers=hr,json={"title":"V13 React Role","description":"React work","responsibilities":"Build React features","required_skills":["React","Docker"]}).json()
        pol=client.put(f"/api/jobs/{job['id']}/interview-policy",headers=hr,
                       json={"retake_limit":1,"question_preview_seconds":7,"followups_enabled":True})
        assert pol.status_code==200 and pol.json()["question_preview_seconds"]==7
        data=client.post(f"/api/jobs/{job['id']}/apply",headers=hc,json={}).json()
        assert data["interview"]["question_preview_seconds"]==7 and data["interview"]["retake_limit"]==1
        sid=data["interview"]["session_id"]
        assert client.post(f"/api/interviews/{sid}/consent",headers=hc,json={"consent":True}).status_code==200
        # short answer triggers a concrete-example follow-up as the next question
        rr=client.post(f"/api/interviews/{sid}/answer",headers=hc,json={
            "answer":"I am good at React stuff.",
            "activity":{"face_present_percent":90,"looking_at_camera_percent":80,"speaking_percent":40,"long_pauses":2},
            "integrity":{"tab_switches":2,"window_blurs":1,"multiple_faces_count":1,"paste_events":1,"paste_chars":120,"long_silence_sec":20,"long_silence_count":1},
            "duration_sec":20})
        assert rr.status_code==200,rr.text
        body=rr.json(); assert body["follow_up_question"]["kind"]=="followup"
        assert "concrete example" in body["follow_up_question"]["question"]
        assert body["next_question"]["id"]==body["follow_up_question"]["id"]
        assert body["integrity"]["level"] in ("medium","high") and body["integrity"]["flags"]
        assert "never proof of cheating" in body["integrity"]["note"]
        # reliable resume state points at the follow-up
        state=client.get(f"/api/interviews/{sid}/state",headers=hc).json()
        assert state["answered"]==1 and state["next_question"]["kind"]=="followup"
        assert state["retakes_remaining"]==1
        # answer everything remaining (follow-ups included) then complete
        for _ in range(30):
            st=client.get(f"/api/interviews/{sid}/state",headers=hc).json()
            if not st["next_question"]: break
            rr=client.post(f"/api/interviews/{sid}/answer",headers=hc,json={
                "answer":"I built React and TypeScript features in 2024, personally wrote components and tests, integrated REST APIs and improved load time by 30 percent for 500 users because profiling found the bottleneck. Evidence https://github.com/example/shop",
                "activity":{"face_present_percent":95,"looking_at_camera_percent":88,"speaking_percent":75,"long_pauses":0},
                "integrity":{},"duration_sec":45})
            assert rr.status_code==200,rr.text
        done=client.post(f"/api/interviews/{sid}/complete",headers=hc)
        assert done.status_code==200 and done.json()["report"]["integrity"]["flags"]
        # downloadable printable report
        html=client.get(f"/api/interviews/{sid}/report.html",headers=hr)
        assert html.status_code==200 and "V13 Candidate" in html.text and "Integrity signals" in html.text
        assert "attachment" in html.headers["content-disposition"]
        # one retake allowed, second blocked by policy
        rt=client.post(f"/api/interviews/{sid}/retake",headers=hc)
        assert rt.status_code==200 and rt.json()["attempt_number"]==2 and rt.json()["questions"]
        assert all(q["kind"]!="followup" for q in rt.json()["questions"])
        assert client.post(f"/api/interviews/{rt.json()['session_id']}/retake",headers=hc).status_code==403

def test_v13_practice_ranking_analytics():
    with client:
        hc=auth("candidate@intelliview.demo"); hr=auth("recruiter@intelliview.demo")
        before=len(client.get("/api/notifications",headers=hr).json())
        pr=client.post("/api/interviews/practice",headers=hc)
        assert pr.status_code==200 and pr.json()["is_practice"] is True
        sid=pr.json()["session_id"]
        assert client.post(f"/api/interviews/{sid}/consent",headers=hc,json={"consent":True}).status_code==200
        for _ in range(20):
            st=client.get(f"/api/interviews/{sid}/state",headers=hc).json()
            if not st["next_question"]: break
            assert client.post(f"/api/interviews/{sid}/answer",headers=hc,json={
                "answer":"I built React features in 2024 with TypeScript, personally wrote tested components and improved speed by 25 percent for 300 users because I measured first.",
                "activity":{"face_present_percent":92,"speaking_percent":70},"duration_sec":40}).status_code==200
        done=client.post(f"/api/interviews/{sid}/complete",headers=hc)
        assert done.status_code==200 and done.json()["report"]["is_practice"] is True
        assert len(client.get("/api/notifications",headers=hr).json())==before  # practice not sent to recruiter
        rank=client.get("/api/ranking",headers=hr)
        assert rank.status_code==200 and rank.json()["ranking"]
        top=rank.json()["ranking"][0]
        assert top["rank"]==1 and "weighted_score" in top and top["breakdown"]["match"]["weight"]==35
        assert client.get("/api/ranking",headers=hc).status_code==403
        an=client.get("/api/analytics",headers=hr)
        assert an.status_code==200
        d=an.json(); assert d["funnel"] and d["skill_demand_vs_supply"]
        assert "rate_percent" in d["interview_completion"] and d["interview_completion"]["practice_sessions"]>=1
        # advanced candidate search/filter/sort
        cands=client.get("/api/candidates",headers=hr,params={"skill":"Python","sort":"weighted","min_score":1}).json()
        assert cands and all("weighted_score" in c and "stages" in c for c in cands)
        assert cands==sorted(cands,key=lambda x:-x["weighted_score"])

def test_v13_templates_bulk_schedules_outbox():
    with client:
        hr=auth("recruiter@intelliview.demo"); hc=auth("candidate@intelliview.demo")
        templates=client.get("/api/job-templates",headers=hr).json()
        assert len(templates)>=8
        job=client.post(f"/api/job-templates/{templates[0]['id']}/create-job",headers=hr)
        assert job.status_code==200 and job.json()["title"]
        saved=client.post("/api/job-templates",headers=hr,json={"name":"My Template","title":"Support Lead","required_skills":["Communication"]})
        assert saved.status_code==200
        files=[("files",("a.txt",io.BytesIO(b"Bulk One\nbulkone@example.com\nSkills\nPython, SQL, Docker\nProjects\nAPI project\nEducation\nBS 2021\nExperience\nDeveloper 2021-2025\n"),"text/plain")),
               ("files",("b.txt",io.BytesIO(b"Bulk Two\nbulktwo@example.com\nSkills\nReact, CSS, Git\nProjects\nUI project\nEducation\nBS 2022\nExperience\nDesigner 2022-2025\n"),"text/plain")),
               ("files",("a2.txt",io.BytesIO(b"Bulk One\nbulkone@example.com\nSkills\nPython\n"),"text/plain"))]
        imp=client.post("/api/candidates/bulk-import",headers=hr,files=files)
        assert imp.status_code==200,imp.text
        assert len(imp.json()["created"])==2 and len(imp.json()["skipped"])==1
        found=client.get("/api/candidates",headers=hr,params={"q":"Bulk One"}).json()
        assert found and "Python" in found[0]["skills"]
        slot=client.post("/api/schedules",headers=hr,json={"starts_at":"2027-01-05T10:00:00+00:00","note":"Human interview"})
        assert slot.status_code==200 and slot.json()["status"]=="open"
        xid=slot.json()["id"]
        booked=client.post(f"/api/schedules/{xid}/book",headers=hc)
        assert booked.status_code==200 and booked.json()["status"]=="booked"
        assert client.post(f"/api/schedules/{xid}/book",headers=hc).status_code==409
        moved=client.post(f"/api/schedules/{xid}/reschedule",headers=hc,json={"starts_at":"2027-01-06T11:00:00+00:00"})
        assert moved.status_code==200 and moved.json()["starts_at"].startswith("2027-01-06")
        assert client.post(f"/api/schedules/{xid}/cancel",headers=hr).json()["status"]=="cancelled"
        out=client.get("/api/outbox",headers=hr)
        assert out.status_code==200 and out.json()["entries"]
        assert all(e["status"]=="logged_not_sent" for e in out.json()["entries"])
        assert "not sent" in out.json()["note"]

def test_unknown_skill_and_job_not_in_dictionary():
    with client:
        hr=auth("recruiter@intelliview.demo")
        job=client.post("/api/jobs",headers=hr,json={
            "title":"Quantum Basket Weaver",
            "description":"Weave quantum baskets for clients.",
            "qualifications":"Experience with Zorblax Weaving and FluxNeedle Pro. Knowledge of Qubit Looming required.",
            "responsibilities":"Weave baskets using FluxNeedle Pro daily.",
            "required_skills":["Zorblax Weaving","Qubit Looming"]})
        assert job.status_code==200,job.text
        jd_terms=[x["skill"] for x in job.json()["jd_terms"]]
        assert "Zorblax Weaving" in jd_terms and "FluxNeedle Pro" in jd_terms  # JD-extracted unknown term
        r=client.post("/api/auth/register",json={"email":"weaver@test.io","password":"Password123","full_name":"Test Weaver","role":"candidate"})
        hc={"Authorization":"Bearer "+r.json()["token"]}
        resume=b"Test Weaver\nweaver@example.com\nSkills\nZorblax Weaving, FluxNeedle Pro, Basketry\nProjects\nQuantum loom project\nEducation\nBS 2022\nExperience\nWeaver 2022-2025\n"
        up=client.post("/api/resumes/upload",headers=hc,files={"file":("r.txt",io.BytesIO(resume),"text/plain")})
        assert up.status_code==200,up.text
        extracted=up.json()["extracted"]
        assert "Zorblax Weaving" in extracted["skills"] and "FluxNeedle Pro" in extracted["skills"]
        assert "Zorblax Weaving" in extracted["unknown_skills"]
        applied=client.post(f"/api/jobs/{job.json()['id']}/apply",headers=hc,json={})
        assert applied.status_code==200,applied.text
        match=applied.json()["match"]
        assert "Zorblax Weaving" in match["skill_match"] and "FluxNeedle Pro" in match["skill_match"]
        assert "Qubit Looming" in match["missing_requirements"]
        assert "lower" in match["match_confidence"] and "Zorblax Weaving" in match["unknown_terms"]
        questions=[q["question"] for q in applied.json()["interview"]["questions"]]
        assert any("Zorblax Weaving" in q for q in questions)
        assert any("Qubit Looming" in q for q in questions)
        whys=[q.get("why","") for q in applied.json()["interview"]["questions"]]
        assert any("lower confidence" in w for w in whys)
        # dictionary grew from job + resume; recruiter can add custom skill
        d=client.get("/api/skills/dictionary",headers=hr).json()
        learned=[x["name"] for x in d["learned_custom_skills"]]
        assert "Zorblax Weaving" in learned and "FluxNeedle Pro" in learned
        add=client.post("/api/skills/dictionary",headers=hr,json={"name":"Nebula Knitting"})
        assert add.status_code==200 and add.json()["confidence"]["label"]=="medium"
        d2=client.get("/api/skills/dictionary",headers=hr).json()
        assert "Nebula Knitting" in [x["name"] for x in d2["learned_custom_skills"]]
