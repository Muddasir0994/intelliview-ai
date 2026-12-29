# IntelliView AI

AI recruitment and talent intelligence platform: candidate verification agent,
evidence review, voice/video interviews, technical assessments, Career Twin,
explainable candidate matching, recruiter pipeline and admin console. All
modules share one persistent SQLite database. Human reviewers make every
final decision; scores never auto-reject a candidate. No facial, emotion,
personality or honesty scoring is performed anywhere.

## v1.2: Apply starts the AI video interview

When a candidate clicks **Apply & start AI video interview** on a job:
1. Resume is uploaded (or the saved resume is used) and parsed.
2. A visible processing step (about 10 seconds) matches the resume with
   that job description: matched skills, gaps, then questions generated
   from the resume and the job (local rule engine, no external API).
3. After consent, the camera opens and the AI asks each question on
   video. Every answer is recorded per question, transcribed by browser
   speech recognition (typed fallback included), and timed.
4. Activity indicators only are measured: face in frame, looking toward
   camera, speaking activity, answer length and pauses, shown as
   active/low activity. No emotion, honesty, intelligence, personality
   or competence inference.
5. The recruiter gets the full report: candidate name, job, resume
   match, every question and answer, watchable video per answer,
   answer-quality and activity scores, and graph charts.

## v1.3: deeper core, ranking, analytics, unknown skills

Core flow first, every feature wired end to end (no dummy buttons):

- **Dynamic follow-up after every video answer**, generated from answer
  quality and keywords (short/vague answer, mentioned tool, missing
  numbers, missing evidence, or a deeper trade-off question). Each
  question shows why it was asked. Follow-ups do not spawn follow-ups.
- **Integrity signals, labelled honestly**: tab switches, window blur,
  multiple faces (FaceDetector where supported), long silence and
  copy-paste in the typed fallback. Shown to the recruiter as attention
  level with flags. These are prompts for human review, never proof of
  cheating, and never emotion/honesty/personality inference.
- **Unknown skills and jobs are never rejected.** Resume Skills-section
  items are taken verbatim even outside the built-in dictionary.
  Recruiter custom required skills count fully. Tool-like terms are
  extracted from the job description (experience with X, knowledge of X,
  Capitalized Phrases, CamelCase, acronyms), matched dynamically at
  lower weight, questioned in the interview, and labelled lower
  confidence. Custom skills seen in jobs/resumes are learned into a
  growing dictionary (`GET/POST /api/skills/dictionary`).
- **Ranking leaderboard** with weighted score breakdown
  (Match 35 + Interview 25 + Assessment 15 + Evidence 15 + Activity 10),
  job/stage/skill/search/sort filters, radar comparison of top
  candidates, integrity level. No auto-rejection by rank.
- **Downloadable interview report**: printable HTML endpoint with
  print/save-as-PDF button, scores, weighted breakdown, bar graphs,
  integrity flags, every question/answer and why it was asked.
- **Analytics**: funnel conversion, time-to-hire estimate with
  small-sample caveat, skill demand vs supply gap, interview
  completion rate, applications by day.
- **Candidate experience**: practice interview (never sent to
  recruiters), question-preview countdown with skip, retake policy set
  per job by the recruiter (retake limit, preview seconds, follow-ups
  on/off), reliable resume of an interrupted interview.
- **Recruiter tools**: job templates library (8 built-in plus save your
  own, publish from template), bulk resume import (up to 20 PDF/DOCX/TXT,
  deduped by email), advanced candidate search/filter/sort, radar bars
  in candidate comparison.
- **Scheduling**: open slots, candidate booking, reschedule, cancel,
  with notifications to the other side.
- **Email-style outbox log**: every notification also writes an outbox
  entry honestly marked `logged_not_sent` (no mail server configured;
  nothing is claimed sent).
- **Accessibility/mobile**: skip link, focus-visible outlines, aria
  labels, 44px touch targets, horizontal mobile nav, responsive tables,
  reduced-motion and print styles.
- **Richer seed**: 8 demo candidates with resumes/skills/projects, a
  completed seeded AI video interview report with follow-up and graphs,
  8 job templates, 5 open schedule slots.

## Deploy free on Render (single service)

`render.yaml` is included. The backend serves the built frontend, so one
free web service is the whole product:

1. Push this folder to a GitHub repository.
2. Render dashboard: New, Blueprint, select the repository (or New Web
   Service with build `pip install -r backend/requirements.txt && cd
   frontend && npm install && npm run build` and start `uvicorn
   backend.app.main:app --host 0.0.0.0 --port $PORT`, plan Free).
3. `JWT_SECRET` is generated by Render. Demo data seeds automatically.
   Free instances sleep when idle and the SQLite database in /tmp resets
   on redeploy, so treat the live demo as evaluation only. For real
   hiring use PostgreSQL, object storage for recordings, HTTPS, a strong
   secret, changed demo passwords and a retention/deletion policy.

## Run locally

Linux:
```bash
./setup.sh
./start_all.sh
./stop_all.sh
```

Windows:
```bat
setup.bat
start_all.bat
stop_all.bat
```

- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- API docs: http://localhost:8000/docs

## Demo accounts (local evaluation only, change before any real deployment)

| Role | Email | Password |
|---|---|---|
| Candidate | candidate@intelliview.demo | Demo@12345 |
| Recruiter | recruiter@intelliview.demo | Demo@12345 |
| Admin | admin@intelliview.demo | Demo@12345 |

A demo company, 4 published jobs, 8 candidates with parsed demo resumes,
applications across pipeline stages, a completed seeded AI video
interview report, 8 job templates and 5 open schedule slots are seeded
on first start, so dashboards, ranking, analytics and reports are alive
immediately.

## Architecture

- Frontend: React + TypeScript + Vite + Tailwind CSS + React Router + Lucide icons (`frontend/src/App.tsx`, one lean app with a page per module).
- Backend: Python FastAPI + SQLAlchemy + JWT auth + PBKDF2 password hashing + role-based access + CORS + upload type/size validation + audit logging (`backend/app/main.py`).
- Database: SQLite by default (`intelliview.db`), PostgreSQL-compatible models. Tables include users, candidate/recruiter profiles, companies, jobs, applications, resumes, extracted resume data, candidate skills, projects, certifications, evidence records/reviews, AI conversations/messages, interview sessions/questions/answers/transcripts, voice/video recording metadata, assessments/questions/submissions/results, risk flags, career twins/recommendations, notifications, recruiter reviews, hiring decisions, audit logs and platform settings.
- AI: built-in local deterministic rule/template engine (`backend/app/ai_engine.py`), clearly labelled `local-rules` in API responses and the admin console. **No external AI API, no API keys and no model downloads are used or offered.** Resume parsing, agent questions/follow-ups, answer evaluation, job description generation, matching and risk flags all run locally.
- Resume parsing: PDF (pypdf), DOCX (python-docx) and TXT, extracting name, email, phone, summary, education, experience, skills, projects, certifications, achievements and dates. Candidates review and correct extracted data.
- Voice interview: browser Web Speech API (speech-to-text and text-to-speech) with typed fallback. Video interview: getUserMedia + MediaRecorder with explicit consent, recording upload and recruiter playback, transcript stored.
- Assessments: MCQ (exact), short answer (rubric), coding (static checks only; untrusted code is **never executed** on the server), behavioral/scenario questions, reviewer override.
- Evidence: consent required, statuses pending/submitted/under review/verified/partially verified/unverified/rejected, confidence and observations stored, a URL or file alone never counts as proof, recruiter approve/reject.
- Career Twin: auto-updated from resume, evidence, interviews, assessments and applications, with change history, skill gaps and recommendations.

## Tests

```bash
cd backend && .venv/bin/python -m pytest tests -q
```

9 tests cover health/seed, role blocking, registration, resume upload and
parsing (TXT, generated PDF and generated DOCX), agent conversation,
evidence consent and review, job generation/creation, application and
matching, assessment submission, voice interview flow, candidate comparison
and detail, job/candidate search filters, reports overview, CSV export,
notifications, account settings, admin stats/audit and database persistence.

## Honest limitations

- The AI engine is a local rule/template system, not a large language model.
  Questions, evaluations and matching are explainable and deterministic, but
  less fluent than an LLM. This is deliberate: the platform runs fully
  offline with no external AI API.
- Speech recognition depends on browser support (best in Chrome/Edge);
  unsupported browsers fall back to typed answers. Camera/microphone need
  user permission and a secure context (localhost counts).
- Coding answers are evaluated with static checks, not executed, for safety.
- Evidence is triaged locally; independent verification is the human
  reviewer's job. Risk flags are explainable prompts for review, not proof
  of fraud.
- SQLite and local upload storage suit local/small deployments. For
  production, set a strong `JWT_SECRET`, change demo passwords, use
  PostgreSQL via `DATABASE_URL`, object storage for recordings, HTTPS, and
  a recording retention/deletion job (retention days are stored per session).
- Email notifications are in-app only; no mail server is configured.

## Improvement pass (v1.1)

- Frontend: richer landing page with live stats, how-it-works and job search;
  sidebar + topbar shell with unread-notification badge; dashboard stat cards
  and CSS bar charts; loading skeletons and empty states; job search/filters
  (keyword, skill, location, level); candidate search and a full candidate
  profile detail page; recruiter pipeline board with stage movement;
  comparison table with score breakdown; reports page (pipeline, skill
  demand/supply, assessment averages, evidence/interview status) with CSV
  export for applications, candidates and jobs; notifications with mark-all
  read; account settings page (name and password change).
- Interview UI: consent explainer, question progress bar, elapsed timer,
  live transcript with per-answer scores, recording upload with authenticated
  playback in candidate and recruiter views.
- Backend: search/filter/pagination params on jobs and candidates, candidate
  detail endpoint, reports overview and CSV export endpoints, account update
  endpoint, notifications created on application, evidence submission/review,
  assessment completion, interview completion and pipeline moves, richer
  dashboards (profile completeness, pipeline counts, recent applications),
  and richer seed data.
- AI engine: varied resume-specific questions per skill/project/certification,
  follow-ups driven by answer length, vague wording, missing tools/results/
  evidence/dates, fuller job descriptions by seniority level, matching with a
  written explanation breakdown, and a Career Twin learning roadmap tied to
  target-job skill gaps.
