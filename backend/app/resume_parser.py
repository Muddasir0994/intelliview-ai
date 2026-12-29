import io, re
from .ai_engine import find_skills, skill_confidence, is_dictionary_skill, extract_dynamic_terms

def extract_text(filename: str, content: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(content))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    if name.endswith(".docx"):
        import docx
        d = docx.Document(io.BytesIO(content))
        parts = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        return "\n".join(parts)
    return content.decode("utf-8", errors="ignore")

SECTION_KEYS = {
 "education":["education","qualification","academic"],
 "experience":["experience","employment","work history","career"],
 "projects":["projects","portfolio"],
 "certifications":["certification","certificates","courses"],
 "summary":["summary","objective","profile","about"],
 "skills":["skills","technical skills","competencies"],
}
def parse_resume(text: str) -> dict:
    lines=[l.strip() for l in text.splitlines() if l.strip()]
    email = (re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text) or [None])[0] if re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text) else ""
    m=re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text); email=m.group(0) if m else ""
    m=re.search(r"(\+?\d[\d\s\-()]{8,}\d)", text); phone=m.group(1).strip() if m else ""
    name=""
    for l in lines[:6]:
        if "@" not in l and not re.search(r"\d{4,}",l) and 2<=len(l.split())<=5 and len(l)<60:
            name=l.title() if l.isupper() else l; break
    sections={k:[] for k in SECTION_KEYS}; current=None
    for l in lines:
        low=l.lower().strip(" :")
        hit=None
        for k,keys in SECTION_KEYS.items():
            if any(low==key or low.startswith(key+" ") or low.startswith(key+":") for key in keys) and len(l)<45:
                hit=k; break
        if hit: current=hit; continue
        if current: sections[current].append(l)
    dates=sorted(set(re.findall(r"\b(?:19|20)\d{2}\b", text)))
    skills=find_skills(text)
    # Skills section items are taken verbatim (original casing preserved),
    # even when the skill is not in the built-in dictionary.
    skill_lines=list(sections["skills"])
    for l in lines:
        m=re.match(r"(?i)^(technical skills|skills|tools|technologies|competencies)\s*:\s*(.+)$",l)
        if m: skill_lines.append(m.group(2))
    for l in skill_lines:
        for item in re.split(r"[,;|•·]", l):
            item=re.sub(r"\([^)]*\)","",item).strip(" -\u2013")
            if 1<len(item)<=45 and len(item.split())<=4 and item.lower() not in [s.lower() for s in skills]:
                skills.append(item)
    # Tool-like terms from experience/project lines only, lower confidence.
    # (Whole-text extraction would invent skills from names and headings.)
    scoped="\n".join(sections["experience"]+sections["projects"])
    for term in extract_dynamic_terms(scoped, limit=8):
        if term.lower() not in [s.lower() for s in skills] and term.lower() not in name.lower() and len(skills)<40:
            skills.append(term)
    achievements=[l for l in lines if re.search(r"award|achievement|won|first position|scholarship|honou?r", l, re.I)][:10]
    return {"name":name,"email":email,"phone":phone,
      "summary":" ".join(sections["summary"])[:800] or (lines[1] if len(lines)>1 else ""),
      "education":sections["education"][:12],"experience":sections["experience"][:20],
      "projects":[{"name":p[:120],"description":p,"url":(re.search(r"https?://\S+",p).group(0) if re.search(r"https?://\S+",p) else "")} for p in sections["projects"][:12]],
      "certifications":[{"name":c[:160]} for c in sections["certifications"][:12]],
      "achievements":achievements,"skills":skills[:40],
      "unknown_skills":[s for s in skills[:40] if not is_dictionary_skill(s)],
      "skill_confidence":[skill_confidence(s,"resume_skills_section") for s in skills[:40]],"dates":dates,
      "parser":"local structured parser (PDF/DOCX/TXT); candidate must review and correct"}
