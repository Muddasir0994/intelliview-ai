"""Built-in local AI engine.

Deterministic rule/template engine, clearly labelled in API responses as
provider="local-rules". No external AI API, no API keys, no model downloads:
everything runs inside this application.
"""
import re, json, hashlib

SKILL_LEXICON = ["python","javascript","typescript","react","node","fastapi","django","flask","sql","postgresql","mysql","sqlite","mongodb","docker","kubernetes","aws","azure","gcp","git","html","css","tailwind","vue","angular","java","c++","c#","php","laravel","machine learning","data analysis","pandas","tensorflow","pytorch","rest api","graphql","redis","linux","figma","ui/ux","testing","pytest","selenium","flutter","react native","kotlin","swift","go","rust","excel","power bi","tableau","seo","content writing","project management","communication","leadership","sales","marketing","accounting","teaching","tajweed","quran","arabic","urdu","english"]

def provider_status():
    return {"provider":"local-rules","configured":True,"note":"Built-in local engine. No external AI API is used."}

def find_skills(text: str):
    low = " " + text.lower() + " "
    return [s.title() if len(s)>3 else s.upper() for s in SKILL_LEXICON if re.search(r"(?<![a-z0-9])"+re.escape(s)+r"(?![a-z0-9])", low)]


# --- Unknown / custom skill handling (v1.3) ---------------------------------
# The dictionary is a starting point, never a gate. Skills written in a
# resume Skills section, custom skills a recruiter types into a job, and
# tool-like terms in a job description are extracted dynamically, matched,
# and questioned, with honestly lower confidence than dictionary skills.
_GENERIC_TERMS = {"team","work","working","experience","knowledge","skills","skill","ability",
 "strong","good","excellent","years","year","role","job","candidate","candidates","required",
 "requirements","responsibilities","qualifications","description","about","with","and","the",
 "our","you","your","will","must","should","have","has","using","use","used","including",
 "related","field","degree","bachelor","master","communication","problem","solving","detail",
 "oriented","fast","paced","environment","opportunity","company","organisation","organization",
 "apply","application","interview","assessment","evidence","human","review","first","weeks",
 "month","day","days","time","management","project","projects","support","business","data",
 "systems","system","tools","tool","technologies","technology","methods","method","process",
 "quality","results","result","users","clients","customers","services","service","solutions"}
def normalize_skill_key(s: str) -> str:
    return re.sub(r"[^a-z0-9+#]+"," ",str(s).lower()).strip()
def is_dictionary_skill(s: str) -> bool:
    return normalize_skill_key(s) in {normalize_skill_key(x) for x in SKILL_LEXICON}
def skill_confidence(s: str, source: str = "") -> dict:
    if is_dictionary_skill(s):
        return {"skill":s,"confidence":0.95,"label":"high","source":source or "dictionary",
                "note":"Known dictionary skill."}
    if source in ("recruiter_custom","resume_skills_section"):
        return {"skill":s,"confidence":0.75,"label":"medium","source":source,
                "note":"Custom skill outside the built-in dictionary, taken from explicit text. Verify with evidence."}
    return {"skill":s,"confidence":0.55,"label":"lower","source":source or "extracted_term",
            "note":"Term extracted from job/resume text, not in dictionary. Lower confidence, human review advised."}
def _clean_term(term: str) -> str:
    term = re.sub(r"\s+"," ",str(term)).strip(" .,:;()[]{}'\"\u2013-")
    term = re.sub(r"^(a|an|the|strong|good|excellent|proven|solid|basic|advanced)\s+","",term,flags=re.I)
    return term.strip()
def _term_ok(term: str) -> bool:
    words=term.split()
    if not term or len(term)<2 or len(term)>45 or len(words)>4: return False
    low=[w.lower().strip(".,") for w in words]
    if all(w in _GENERIC_TERMS for w in low): return False
    if any(w in {"experience","knowledge","required","responsibilities","qualifications"} for w in low): return False
    if re.fullmatch(r"[\d\s./-]+",term): return False
    return True
def extract_dynamic_terms(text: str, limit: int = 14) -> list[str]:
    """Tool-like / requirement terms even when absent from the dictionary:
    'experience with X', 'knowledge of X', Capitalized Phrases, CamelCase,
    acronyms and versioned tool names."""
    text = text or ""; found=[]; seen=set()
    def add(term):
        term=_clean_term(term)
        key=normalize_skill_key(term)
        if key and key not in seen and _term_ok(term):
            seen.add(key); found.append(term)
    patterns=[r"(?:experience|expertise|proficiency|skilled|proficient|familiar|knowledge|hands-on experience)\s+(?:with|in|of|using)\s+([^.;\n]+)",
              r"(?:must have|required|requirements?|skills?|tools?|technologies)\s*:\s*([^.;\n]+)",
              r"(?:using|with)\s+([A-Z][A-Za-z0-9+#.]*(?:\s+[A-Z][A-Za-z0-9+#.]*){0,2})"]
    for pat in patterns:
        for m in re.finditer(pat,text):
            chunk=m.group(1)
            for part in re.split(r",|/|\band\b|\bor\b|\|",chunk):
                add(part)
    for m in re.finditer(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2}\b",text):
        add(m.group(0))
    for m in re.finditer(r"\b(?:[A-Z][a-z]+[A-Z][A-Za-z]*|[A-Z]{2,6}|[A-Za-z]+[+#.]\d*|[A-Z][a-z]+\d+)\b",text):
        add(m.group(0))
    return found[:limit]
def extract_jd_terms(job: dict, limit: int = 12) -> list[dict]:
    """Required skills first (recruiter custom skills count fully), then
    dynamic terms from qualifications/responsibilities/description."""
    job=job or {}; out=[]; seen=set()
    for s in job.get("required_skills") or []:
        s=_clean_term(str(s)); key=normalize_skill_key(s)
        if key and key not in seen:
            seen.add(key)
            src="dictionary" if is_dictionary_skill(s) else "recruiter_custom"
            out.append({**skill_confidence(s,src),"weight":1.0})
    jd_text="\n".join(str(job.get(k) or "") for k in ("qualifications","responsibilities","description","assessment_criteria"))
    for term in extract_dynamic_terms(jd_text,limit=20):
        key=normalize_skill_key(term)
        if key in seen: continue
        if any(key in k or k in key for k in seen): continue  # FluxNeedle vs FluxNeedle Pro
        seen.add(key)
        out.append({**skill_confidence(term,"jd_extracted"),"weight":0.6})
        if len(out)>=limit: break
    return out[:limit]

def _pick(seed: str, options: list[str]) -> str:
    """Deterministic variety: same claim always gets the same phrasing,
    different claims get different phrasings."""
    idx = int(hashlib.md5(seed.lower().encode()).hexdigest(), 16) % len(options)
    return options[idx]

SKILL_QUESTIONS = [
    "Your resume claims {s}. Describe a real task where you used {s}: what was the problem, what exactly did you do, and what was the result?",
    "How long have you used {s}, and what is the most difficult thing you have built or solved with it? Please share evidence if you have it.",
    "If a recruiter tested your {s} skill tomorrow, which topics would you be confident in and which are you still learning? Give one concrete example of your {s} work.",
    "Walk me through a {s} project from start to finish: your personal contribution, the tools around {s}, and one measurable outcome.",
]
PROJECT_QUESTIONS = [
    "You listed the project '{p}'. What did you personally build in it, which technologies did you use, and can you share a GitHub, portfolio or live link as evidence?",
    "About '{p}': who was it for, how long did it take, what was your exact role, and where can a reviewer see it?",
    "In '{p}', what was the hardest technical decision you made and why? Please add a link or file that shows the work.",
]
CERT_QUESTIONS = [
    "You listed the certification '{c}'. Which organisation issued it, in which year, and can you submit the certificate or a verification link as evidence?",
    "How has '{c}' changed the way you work? Give one example, and share the certificate for verification.",
]
EXP_QUESTIONS = [
    "About '{e}': what were your exact start and end dates, your main responsibilities, and one measurable result?",
    "In '{e}', what did a typical week look like, who did you report to, and what are you most proud of from that period?",
]

def agent_questions(extracted: dict, asked: list[str]) -> list[dict]:
    """Resume-specific verification questions (not generic)."""
    qs = []
    skills = extracted.get("skills") or []
    projects = extracted.get("projects") or []
    certs = extracted.get("certifications") or []
    exp = extracted.get("experience") or []
    for p in projects[:3]:
        name = p if isinstance(p,str) else p.get("name","your project")
        qs.append({"question":_pick(name,PROJECT_QUESTIONS).format(p=name),"kind":"project","evidence_request":True})
    for s in skills[:5]:
        qs.append({"question":_pick(str(s),SKILL_QUESTIONS).format(s=s),"kind":"skill","evidence_request":True})
    for c in certs[:2]:
        name = c if isinstance(c,str) else c.get("name","your certification")
        qs.append({"question":_pick(name,CERT_QUESTIONS).format(c=name),"kind":"certification","evidence_request":True})
    for e in exp[:2]:
        label = e if isinstance(e,str) else (e.get("title") or e.get("company") or "your role")
        qs.append({"question":_pick(str(label),EXP_QUESTIONS).format(e=label),"kind":"experience","evidence_request":False})
    if not extracted.get("education"):
        qs.append({"question":"Your resume does not clearly show your education. What is your highest qualification, institution and graduation year?","kind":"missing","evidence_request":True})
    if not projects:
        qs.append({"question":"Your resume lists no projects. Describe your strongest piece of work and share a link or file that shows it.","kind":"missing","evidence_request":True})
    if not skills:
        qs.append({"question":"Your resume does not clearly list skills. Which skills should a recruiter test you on first, and what evidence supports them?","kind":"missing","evidence_request":True})
    qs.append({"question":"Is there anything in your resume that is outdated, estimated or needs correction before a recruiter reviews it?","kind":"consistency","evidence_request":False})
    asked_set = set(asked)
    return [q for q in qs if q["question"] not in asked_set]

VAGUE = ["many things","various","etc","stuff","good at","expert","basically","somehow","a lot","everything"]
TOOLS = ["github","react","python","javascript","typescript","sql","docker","figma","excel","api","framework","library","database","tool"]
RESULT_WORDS = ["result","improved","reduced","increased","delivered","launched","users","clients","percent","%","saved","faster"]

def agent_followup(answer: str, extracted: dict) -> dict:
    a = answer.strip(); low = a.lower(); words = len(a.split())
    if words < 12:
        return {"question":"That answer is quite short. Please add specifics: what exactly did you do, which tools did you use, and what was the result?","kind":"followup","evidence_request":False}
    vague = [v for v in VAGUE if v in low]
    if vague and words < 45:
        return {"question":f"Your answer uses general words like '{vague[0]}'. Can you replace that with one concrete example: the task, your personal steps, and the outcome?","kind":"followup","evidence_request":False}
    if not any(t in low for t in TOOLS):
        return {"question":"Which specific tools, technologies or methods did you use in that work? Naming them helps a reviewer verify the claim.","kind":"followup","evidence_request":False}
    if not any(r in low for r in RESULT_WORDS):
        return {"question":"What was the measurable result of that work? Numbers help: users, time saved, marks, sales, speed, or any before-and-after figure.","kind":"followup","evidence_request":False}
    if not re.search(r"https?://|github|linkedin|portfolio", low):
        return {"question":"Thank you. To verify this claim, please submit supporting evidence (GitHub, LinkedIn, portfolio, certificate or work sample) in the Evidence Center, and tell me here which claim it supports.","kind":"evidence","evidence_request":True}
    years = re.findall(r"\b(19|20)\d{2}\b", a)
    if not years:
        return {"question":"Which year or period was this work done in? Exact dates help us check consistency with your resume.","kind":"followup","evidence_request":False}
    return {"question":"Good detail. What was the hardest technical or professional challenge in that work, and how did you solve it?","kind":"followup","evidence_request":False}

def evaluate_answer(question: str, answer: str, skills: list[str]) -> dict:
    a = answer.strip(); words = len(a.split())
    score = 0; notes=[]
    if words >= 40: score += 40; notes.append("Detailed answer")
    elif words >= 20: score += 28; notes.append("Moderate detail")
    elif words >= 8: score += 15; notes.append("Brief answer")
    else: notes.append("Very short answer")
    mentioned = [s for s in skills if s.lower() in a.lower()]
    if mentioned: score += min(30, 10*len(mentioned)); notes.append("Mentions relevant skills: "+", ".join(mentioned[:5]))
    if re.search(r"\d+%|\d+\s*(users|clients|projects|months|years|people)", a.lower()):
        score += 15; notes.append("Includes measurable detail")
    if re.search(r"because|so that|result|improved|reduced|increased|solved", a.lower()):
        score += 15; notes.append("Explains reasoning or outcome")
    return {"score":min(score,100),"notes":notes,"word_count":words,"method":"local-rules rubric (detail, relevance, measurable evidence, reasoning). Human review required."}

def interview_questions(interview_type: str, extracted: dict, job_title: str="") -> list[str]:
    skills = (extracted or {}).get("skills") or []
    projects = (extracted or {}).get("projects") or []
    s1 = skills[0] if skills else "your main skill"
    s2 = skills[1] if len(skills)>1 else "problem solving"
    s3 = skills[2] if len(skills)>2 else s1
    proj = ""
    if projects:
        p = projects[0]; proj = p if isinstance(p,str) else p.get("name","")
    role = job_title or "this role"
    if interview_type == "behavioral":
        return [f"Tell me about yourself and why you are interested in {role}.",
                "Describe a difficult situation at work or study and how you handled it.",
                "Tell me about a time you disagreed with a teammate. What happened?",
                "How do you prioritise when several urgent tasks arrive together?",
                "Where do you want your career to be in two years, and what are you doing to get there?"]
    if interview_type == "experience":
        qs = [f"Walk me through your most relevant experience for {role}.",
              f"Your profile mentions {s1}. What is the strongest work you have done with it?"]
        if proj: qs.append(f"In your project '{proj}', what was your personal contribution and what evidence shows it?")
        else: qs.append("Which project are you most proud of, and what was your personal contribution?")
        qs += ["What evidence can you share for the claims in your resume?",
               "What would your previous manager or teacher say is your biggest strength and weakness?"]
        return qs
    return [f"Explain how you would approach a typical {role} task using {s1}.",
            f"What are the most important concepts in {s2} that a beginner often misunderstands?",
            f"How do {s1} and {s3} work together in a real project you have done?",
            "Describe a bug or problem you debugged. How did you find the root cause?",
            "How do you test and verify your work before delivering it?",
            "If you had to learn a new tool in one week for a project, how would you do it?"]

LEVEL_GUIDE = {
    "Entry": ("0-1 years of experience or strong project evidence",
              "Learn the codebase with mentorship, complete well-defined tasks, ask questions early, and document what you learn."),
    "Mid": ("2-4 years of professional experience",
            "Own features end to end, review peers' work, estimate tasks realistically, and flag risks before they become delays."),
    "Senior": ("5+ years of professional experience",
               "Lead technical decisions, mentor junior colleagues, own quality and architecture in your area, and communicate trade-offs clearly."),
    "Lead": ("7+ years including team leadership",
             "Set technical direction, plan delivery with stakeholders, grow the team, and remain accountable for outcomes."),
}

def generate_job_description(title: str, skills: list[str], level: str, company: str="") -> dict:
    sk = ", ".join(skills) if skills else "relevant professional skills"
    exp, level_line = LEVEL_GUIDE.get(level, LEVEL_GUIDE["Mid"])
    org = company or "Our organisation"
    desc = (f"{org} is hiring a {level}-level {title}.\n\n"
        f"About the role: You will work with {sk} to deliver real outcomes for our users and team. "
        f"{level_line}\n\n"
        f"What success looks like in the first 90 days: understand our product and users, ship your first meaningful "
        f"piece of {title} work with tests and documentation, and build trust through clear, honest communication.\n\n"
        f"How we hire: shortlisted candidates complete a structured assessment and a human-reviewed interview. "
        f"We value verified evidence of skills over polished claims. Final decisions are always made by human reviewers; "
        f"no candidate is auto-rejected by a score.")
    responsibilities = "\n".join([
        f"Deliver {title} work end to end, from understanding the problem to verified results.",
        f"Apply {sk} to a professional standard, with tests and documentation.",
        "Collaborate with the team, review others' work constructively, and report progress clearly.",
        "Maintain quality: verify your own work before delivery and fix root causes, not symptoms.",
        "Keep learning: document decisions and share knowledge with the team."])
    qualifications = "\n".join([
        f"{level}-level {title}: {exp}.",
        f"Demonstrable, evidence-backed skill in {sk}.",
        "Portfolio, GitHub, certificates or work samples that a reviewer can check.",
        "Clear written and spoken communication; honest about what you know and do not know yet."])
    criteria = (f"Structured assessment covering {sk}; evidence review of projects/certificates; "
        f"human-reviewed interview focused on real examples and measurable results. "
        f"Scoring is explainable (skills, evidence, assessment, interview) and never used for automatic rejection.")
    return {"description":desc,"responsibilities":responsibilities,"qualifications":qualifications,
            "assessment_criteria":criteria,"provider":provider_status()["provider"]}

def match_candidate(job: dict, candidate: dict) -> dict:
    terms = extract_jd_terms(job)
    have = {normalize_skill_key(s): s for s in candidate.get("skills") or []}
    verified = {normalize_skill_key(s) for s in candidate.get("verified_skills") or []}
    matched=[]; missing=[]; unknown_matched=[]; unknown_missing=[]
    got=0.0; possible=0.0
    for term in terms:
        key=normalize_skill_key(term["skill"]); w=term.get("weight",1.0); possible+=w
        if key in have:
            got+=w; matched.append(have[key])
            if term["confidence"]<0.95: unknown_matched.append(have[key])
        else:
            missing.append(term["skill"])
            if term["confidence"]<0.95: unknown_missing.append(term["skill"])
    skill_score = (got/possible*50) if possible else 25
    evidence_score = min(20, len(verified)*5 + candidate.get("evidence_verified",0)*5)
    assessment_score = min(20, (candidate.get("assessment_avg") or 0)/100*20)
    interview_score = min(10, (candidate.get("interview_avg") or 0)/100*10)
    total = round(skill_score+evidence_score+assessment_score+interview_score,1)
    strength = "strong" if evidence_score>=15 else "moderate" if evidence_score>=5 else "weak"
    unknown_terms=[x["skill"] for x in terms if x["confidence"]<0.95]
    confidence_label = "lower (custom/extracted terms involved)" if unknown_terms else "high (dictionary skills)"
    parts=[]
    parts.append(f"Skills {round(skill_score,1)}/50: matched {len(matched)} of {len(terms)} job terms"
                 + (f" ({', '.join(matched)})" if matched else "")
                 + (f"; missing {', '.join(missing)}" if missing else "; nothing missing") + ".")
    if unknown_terms:
        parts.append("Custom/unknown terms handled dynamically: "+", ".join(unknown_terms)
                     +". These are outside the built-in dictionary, so confidence is lower and evidence should be checked by a human.")
    parts.append(f"Evidence {round(evidence_score,1)}/20: {len(verified)} verified skill(s), "
                 f"{candidate.get('evidence_verified',0)} verified evidence record(s), strength {strength}.")
    parts.append(f"Assessment {round(assessment_score,1)}/20 from average {round(candidate.get('assessment_avg') or 0)}%.")
    parts.append(f"Interview {round(interview_score,1)}/10 from average {round(candidate.get('interview_avg') or 0)}%.")
    return {"score":total,"skill_match":matched,"missing_requirements":missing,
            "jd_terms":terms,"unknown_terms":unknown_terms,
            "unknown_matched":unknown_matched,"unknown_missing":unknown_missing,
            "match_confidence":confidence_label,
            "breakdown":{"skills":round(skill_score,1),"evidence":round(evidence_score,1),
                         "assessment":round(assessment_score,1),"interview":round(interview_score,1)},
            "evidence_strength":strength,"explanation":" ".join(parts),
            "human_review":"Required. This explainable score must not be used to auto-reject a candidate."}

def career_roadmap(gaps: list[str], target_jobs: list[str]) -> list[dict]:
    """Step-by-step learning roadmap tied to the candidate's target jobs."""
    steps = []
    for i, g in enumerate(gaps[:5]):
        steps.append({"step":i+1,"skill":g,
            "why":f"{g} is required by {', '.join(target_jobs[:2]) if target_jobs else 'jobs you applied to'} but is not yet in your verified profile.",
            "action":f"Learn the fundamentals of {g}, build one small real project with it, then submit the project link or certificate as evidence.",
            "evidence_to_submit":f"GitHub/portfolio link or certificate showing {g} work."})
    return steps

def risk_checks(extracted: dict, answers_text: str="") -> list[dict]:
    flags=[]
    exp = extracted.get("experience") or []
    years=[]
    for e in exp:
        text = e if isinstance(e,str) else json.dumps(e)
        years += [int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", text)]
    if years and max(years) > 2027:
        flags.append({"flag_type":"future_date","severity":"medium","explanation":"Resume contains a future employment year. Verify dates with the candidate.","evidence":[str(max(years))]})
    skills = extracted.get("skills") or []
    if len(skills) >= 15 and not (extracted.get("projects") or []):
        flags.append({"flag_type":"unsupported_skills","severity":"low","explanation":"Many skills claimed with no projects listed. Request evidence per skill.","evidence":skills[:10]})
    if answers_text and skills:
        mentioned = [s for s in skills if s.lower() in answers_text.lower()]
        if len(mentioned)==0 and len(answers_text.split())>80:
            flags.append({"flag_type":"resume_interview_mismatch","severity":"low","explanation":"Interview answers do not mention any resume skill. Human reviewer should compare.","evidence":[]})
    dup=[]
    descs=[(p if isinstance(p,str) else p.get("description","")) for p in (extracted.get("projects") or [])]
    for d in descs:
        if d and descs.count(d)>1 and d not in dup: dup.append(d)
    if dup:
        flags.append({"flag_type":"duplicate_project_description","severity":"medium","explanation":"Identical project descriptions appear more than once.","evidence":dup[:2]})
    return flags

def apply_interview_questions(extracted: dict, job: dict, match: dict, candidate_name: str = "") -> list[dict]:
    """Questions generated at apply time from resume + job description.
    Local rule engine only. Each question is tagged with why it was asked."""
    extracted = extracted or {}; job = job or {}; match = match or {}
    skills = extracted.get("skills") or []
    projects = extracted.get("projects") or []
    matched = match.get("skill_match") or [s for s in skills if s.lower() in {r.lower() for r in (job.get("required_skills") or [])}]
    missing = match.get("missing_requirements") or []
    title = job.get("title") or "this role"
    name = (candidate_name or extracted.get("name") or "").strip()
    qs = [{"question": f"Assalam o alaikum{(' ' + name.split()[0]) if name else ''}. You applied for {title}. Please introduce yourself: your name, your background, and why you applied for this job.",
           "kind": "introduction", "skill": "", "why": "Opening question for every applicant"}]
    unknown_matched = match.get("unknown_matched") or []
    ordered_matched = unknown_matched + [s for s in matched if s not in unknown_matched]
    for s in ordered_matched[:2]:
        why = (f"Custom/unknown skill {s} extracted from resume and job text (outside dictionary, lower confidence), so evidence is requested"
               if s in unknown_matched else f"Resume skill {s} matches the job description")
        qs.append({"question": _pick(str(s) + title, SKILL_QUESTIONS).format(s=s) + f" This job needs {s}, so please connect your example to {title} work.",
                   "kind": "matched_skill", "skill": s, "why": why})
    if projects:
        p = projects[0]; pname = p if isinstance(p, str) else p.get("name", "your project")
        qs.append({"question": f"Your resume lists the project '{pname}'. What did you personally build, which technologies did you use, and how would that experience help you in the {title} role?",
                   "kind": "project", "skill": "", "why": "Project claimed in resume"})
    unknown_missing = match.get("unknown_missing") or []
    for s in (unknown_missing + [x for x in missing if x not in unknown_missing])[:1]:
        why = (f"Job term {s} extracted from the job description (outside dictionary, lower confidence) is missing or unclear in resume"
               if s in unknown_missing else f"Job requirement {s} is missing or unclear in resume")
        qs.append({"question": f"This job requires {s}, which is not clearly shown in your resume. What do you know about {s} so far, and how would you learn it in your first month?",
                   "kind": "skill_gap", "skill": s, "why": why})
    resp = (job.get("responsibilities") or job.get("description") or "").strip().split("\n")[0][:180]
    if resp:
        qs.append({"question": f"One responsibility in this job is: \"{resp}\" How would you approach this in your first weeks? Give a real example if you have done similar work.",
                   "kind": "job_scenario", "skill": "", "why": "Taken from the job description"})
    qs.append({"question": f"Why should the recruiter shortlist you for {title}? Mention your strongest evidence: a project, certificate, result or link that proves your skills.",
               "kind": "closing", "skill": "", "why": "Evidence-based closing"})
    return qs[:6]

def activity_score(signals: dict | None) -> dict:
    """Activity/engagement indicators ONLY: face present in frame, looking
    toward camera, speaking activity, answer length, pauses.
    Never infers honesty, intelligence, personality, emotion or competence."""
    s = signals or {}
    parts = {}; notes = []
    def pct(key):
        v = s.get(key)
        return None if v is None else max(0.0, min(100.0, float(v)))
    face = pct("face_present_percent"); gaze = pct("looking_at_camera_percent"); speak = pct("speaking_percent")
    words = int(s.get("word_count") or 0); pauses = int(s.get("long_pauses") or 0); dur = float(s.get("duration_sec") or 0)
    if face is not None: parts["face_present"] = round(face); notes.append(f"Face in frame {round(face)}% of sampled time")
    else: notes.append("Face presence not measured in this browser")
    if gaze is not None: parts["looking_at_camera"] = round(gaze); notes.append(f"Looking toward camera about {round(gaze)}% (face centred in frame)")
    if speak is not None: parts["speaking"] = round(speak); notes.append(f"Speaking activity {round(speak)}% of answer time")
    length_score = 100 if words >= 60 else 75 if words >= 35 else 50 if words >= 18 else 25 if words >= 8 else 10
    parts["answer_length"] = length_score; notes.append(f"{words} words in {round(dur)} seconds")
    pause_score = max(0, 100 - pauses * 20); parts["pauses"] = pause_score
    if pauses: notes.append(f"{pauses} long pause(s) detected")
    score = round(sum(parts.values()) / len(parts)) if parts else 0
    active = score >= 55
    return {"activity_score": score, "parts": parts, "active": active,
            "label": "Active / engaged" if active else "Low activity detected",
            "notes": notes,
            "method": "Activity indicators only (face in frame, looking toward camera, speaking, answer length, pauses). No honesty, intelligence, personality, emotion or competence inference. Human review required."}

def interview_report(candidate_name: str, job_title: str, match: dict, items: list[dict]) -> dict:
    """Recruiter report: name, every question and answer, graph-ready scores."""
    def avg(key):
        vals = [i[key] for i in items if isinstance(i.get(key), (int, float))]
        return round(sum(vals) / len(vals), 1) if vals else 0
    breakdown = (match or {}).get("breakdown") or {}
    graphs = {
        "skill_match": {"skills": breakdown.get("skills", 0), "evidence": breakdown.get("evidence", 0),
                        "assessment": breakdown.get("assessment", 0), "interview": breakdown.get("interview", 0)},
        "answer_quality_per_question": {f"Q{idx+1}": it.get("score", 0) for idx, it in enumerate(items)},
        "activity_per_question": {f"Q{idx+1}": it.get("activity_score", 0) for idx, it in enumerate(items)},
    }
    overall = round((avg("score") + avg("activity_score") + float((match or {}).get("score") or 0)) / 3, 1) if items else float((match or {}).get("score") or 0)
    return {"candidate_name": candidate_name, "job_title": job_title,
            "match_score": (match or {}).get("score"), "match_explanation": (match or {}).get("explanation", ""),
            "matched_skills": (match or {}).get("skill_match", []), "missing_requirements": (match or {}).get("missing_requirements", []),
            "answer_quality_avg": avg("score"), "activity_avg": avg("activity_score"), "overall": overall,
            "graphs": graphs, "questions": items,
            "note": "Activity = face in frame, looking toward camera, speaking, answer length, pauses only. No facial emotion, honesty, intelligence or personality scoring. Final decision is human."}

def dynamic_followup(question: str, answer: str, skill: str = "") -> dict:
    """One follow-up generated from the answer just given: quality + keywords.
    Local rules only; explains why it was asked."""
    a = (answer or "").strip(); low = a.lower(); words = len(a.split())
    mentioned = find_skills(a) or extract_dynamic_terms(a, limit=3)
    has_numbers = bool(re.search(r"\d+%|\d+\s*(users|clients|projects|months|years|people|seconds|hours)", low))
    vague = [v for v in VAGUE if v in low]
    if words < 15:
        return {"question": "That was brief. Please give one concrete example: what was the task, what did you personally do step by step, and what happened at the end?",
                "kind": "followup", "skill": skill, "why": "Previous answer was very short, so a concrete example was requested"}
    if vague and words < 50:
        return {"question": f"You used general words like '{vague[0]}'. Can you replace that with a specific example, with names of tools, dates or numbers?",
                "kind": "followup", "skill": skill, "why": "Previous answer contained vague wording"}
    if mentioned:
        s = mentioned[0]
        return {"question": f"You mentioned {s}. What is the hardest problem you solved with {s}, how did you find the root cause, and how did you verify the fix?",
                "kind": "followup", "skill": s, "why": f"Follow-up on keyword {s} from the previous answer"}
    if not has_numbers:
        return {"question": "What measurable result came from that work? Please share a number: users, time saved, speed, marks, sales, or a before-and-after figure.",
                "kind": "followup", "skill": skill, "why": "Previous answer had no measurable result"}
    if not re.search(r"https?://|github|linkedin|portfolio|certificate", low):
        return {"question": "How can a recruiter verify that? Please name the evidence you can submit: a link, certificate, work sample or reference.",
                "kind": "followup", "skill": skill, "why": "Previous answer gave no verifiable evidence"}
    return {"question": "Strong answer. What trade-off or limitation did you face in that work, and what would you do differently next time?",
            "kind": "followup", "skill": skill, "why": "Previous answer was detailed, so a deeper trade-off question was asked"}

def integrity_assessment(signals: dict | None) -> dict:
    """Interview integrity signals, labelled honestly. These are attention
    prompts for a human reviewer, never proof of cheating."""
    s = signals or {}
    def num(k):
        try: return max(0, float(s.get(k) or 0))
        except Exception: return 0
    tab = int(num("tab_switches")); blur = int(num("window_blurs"))
    multi = int(num("multiple_faces_count")); multi_pct = num("multiple_faces_percent")
    silence = num("long_silence_sec"); silence_count = int(num("long_silence_count"))
    pastes = int(num("paste_events")); paste_chars = int(num("paste_chars"))
    flags = []; points = 0
    if tab: flags.append(f"Tab/window hidden {tab} time(s) during the answer"); points += min(30, tab * 10)
    if blur: flags.append(f"Window lost focus {blur} time(s)"); points += min(20, blur * 5)
    if multi or multi_pct >= 10:
        flags.append(f"More than one face detected in frame ({multi} sample(s){', ' + str(round(multi_pct)) + '% of samples' if multi_pct else ''})")
        points += 25
    if silence >= 15 or silence_count:
        flags.append(f"Long silence detected ({round(silence)}s total, {silence_count} long pause(s))"); points += min(15, 5 + silence_count * 5)
    if pastes:
        flags.append(f"Text pasted into typed fallback {pastes} time(s), about {paste_chars} characters"); points += min(20, 5 + pastes * 5)
    level = "high" if points >= 50 else "medium" if points >= 25 else "low" if points > 0 else "none"
    return {"attention_points": min(points, 100), "level": level, "flags": flags,
            "signals": {"tab_switches": tab, "window_blurs": blur, "multiple_faces_count": multi,
                        "multiple_faces_percent": round(multi_pct, 1), "long_silence_sec": round(silence, 1),
                        "long_silence_count": silence_count, "paste_events": pastes, "paste_chars": paste_chars},
            "note": "Integrity signals are prompts for human review only. Tab switches, silence, paste or a second face can have innocent explanations and are never proof of cheating. No emotion, honesty or personality inference."}

def weighted_score(parts: dict) -> dict:
    """Transparent weighted ranking. Missing components score 0 and are shown."""
    weights = {"match": 35, "interview": 25, "assessment": 15, "evidence": 15, "activity": 10}
    breakdown = {}; total = 0.0
    for k, w in weights.items():
        v = max(0.0, min(100.0, float(parts.get(k) or 0)))
        pts = round(v / 100 * w, 1); breakdown[k] = {"score": round(v, 1), "weight": w, "points": pts}
        total += pts
    return {"weighted_score": round(total, 1), "breakdown": breakdown,
            "formula": "Match 35 + Interview quality 25 + Assessment 15 + Evidence 15 + Activity 10. Human review required; never auto-reject."}
