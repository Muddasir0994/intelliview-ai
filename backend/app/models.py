from sqlalchemy import Column, Integer, String, Text, Float, Boolean, ForeignKey, DateTime, JSON
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime, timezone

Base = declarative_base()
def now(): return datetime.now(timezone.utc)

class T:
    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)

class User(Base, T):
    __tablename__="users"
    email=Column(String,unique=True,index=True,nullable=False); password_hash=Column(String,nullable=False)
    full_name=Column(String,default=""); role=Column(String,index=True,nullable=False)  # candidate|recruiter|admin
    is_active=Column(Boolean,default=True)

class CandidateProfile(Base,T):
    __tablename__="candidate_profiles"
    user_id=Column(Integer,ForeignKey("users.id"),unique=True,index=True)
    headline=Column(String,default=""); phone=Column(String,default=""); location=Column(String,default="")
    summary=Column(Text,default=""); education=Column(JSON,default=list); experience=Column(JSON,default=list)

class Company(Base,T):
    __tablename__="companies"
    name=Column(String,default=""); website=Column(String,default=""); industry=Column(String,default=""); description=Column(Text,default="")

class RecruiterProfile(Base,T):
    __tablename__="recruiter_profiles"
    user_id=Column(Integer,ForeignKey("users.id"),unique=True,index=True)
    company_id=Column(Integer,ForeignKey("companies.id"),nullable=True); title=Column(String,default="")

class Job(Base,T):
    __tablename__="jobs"
    recruiter_id=Column(Integer,ForeignKey("users.id"),index=True); company_id=Column(Integer,ForeignKey("companies.id"),nullable=True)
    title=Column(String,nullable=False); description=Column(Text,default=""); required_skills=Column(JSON,default=list)
    experience_level=Column(String,default="Mid"); qualifications=Column(Text,default=""); responsibilities=Column(Text,default="")
    assessment_criteria=Column(Text,default=""); location=Column(String,default="Remote"); status=Column(String,default="published",index=True)
    retake_limit=Column(Integer,default=1); question_preview_seconds=Column(Integer,default=10); followups_enabled=Column(Boolean,default=True)

class Application(Base,T):
    __tablename__="applications"
    job_id=Column(Integer,ForeignKey("jobs.id"),index=True); candidate_id=Column(Integer,ForeignKey("users.id"),index=True)
    status=Column(String,default="applied",index=True); match_score=Column(Float,nullable=True); match_detail=Column(JSON,default=dict)
    cover_note=Column(Text,default=""); interview_session_id=Column(Integer,nullable=True)

class Resume(Base,T):
    __tablename__="resumes"
    candidate_id=Column(Integer,ForeignKey("users.id"),index=True); filename=Column(String); stored_path=Column(String)
    content_type=Column(String,default=""); raw_text=Column(Text,default="")

class ExtractedResumeData(Base,T):
    __tablename__="extracted_resume_data"
    resume_id=Column(Integer,ForeignKey("resumes.id"),unique=True,index=True); candidate_id=Column(Integer,ForeignKey("users.id"),index=True)
    data=Column(JSON,default=dict)

class CandidateSkill(Base,T):
    __tablename__="candidate_skills"
    candidate_id=Column(Integer,ForeignKey("users.id"),index=True); name=Column(String,index=True)
    proficiency=Column(Float,default=50); source=Column(String,default="resume"); verified=Column(Boolean,default=False)

class Project(Base,T):
    __tablename__="projects"
    candidate_id=Column(Integer,ForeignKey("users.id"),index=True); name=Column(String); description=Column(Text,default=""); url=Column(String,default=""); technologies=Column(JSON,default=list)

class Certification(Base,T):
    __tablename__="certifications"
    candidate_id=Column(Integer,ForeignKey("users.id"),index=True); name=Column(String); issuer=Column(String,default=""); year=Column(String,default="")

class EvidenceRecord(Base,T):
    __tablename__="evidence_records"
    candidate_id=Column(Integer,ForeignKey("users.id"),index=True); claim=Column(Text,nullable=False)
    evidence_type=Column(String,default="url"); source_url=Column(String,default=""); file_ref=Column(String,default="")
    consent=Column(Boolean,default=False); status=Column(String,default="submitted",index=True)
    ai_analysis=Column(Text,default=""); observations=Column(JSON,default=list); confidence=Column(Float,default=0)
    reviewer_decision=Column(String,default=""); verified_at=Column(DateTime,nullable=True)

class EvidenceReview(Base,T):
    __tablename__="evidence_reviews"
    evidence_id=Column(Integer,ForeignKey("evidence_records.id"),index=True); reviewer_id=Column(Integer,ForeignKey("users.id"))
    decision=Column(String); note=Column(Text,default="")

class AIConversation(Base,T):
    __tablename__="ai_conversations"
    candidate_id=Column(Integer,ForeignKey("users.id"),index=True); topic=Column(String,default="verification"); status=Column(String,default="active")
    context=Column(JSON,default=dict); analysis=Column(Text,default="")

class AIMessage(Base,T):
    __tablename__="ai_messages"
    conversation_id=Column(Integer,ForeignKey("ai_conversations.id"),index=True); sender=Column(String)  # ai|candidate
    content=Column(Text); meta=Column(JSON,default=dict)

class InterviewSession(Base,T):
    __tablename__="interview_sessions"
    candidate_id=Column(Integer,ForeignKey("users.id"),index=True); job_id=Column(Integer,ForeignKey("jobs.id"),nullable=True)
    application_id=Column(Integer,ForeignKey("applications.id"),nullable=True,index=True)
    mode=Column(String,default="voice")  # voice|video|text
    interview_type=Column(String,default="technical"); status=Column(String,default="in_progress",index=True)
    consent=Column(Boolean,default=False); summary=Column(Text,default=""); evaluation=Column(JSON,default=dict)
    retention_days=Column(Integer,default=90)
    is_practice=Column(Boolean,default=False,index=True); integrity=Column(JSON,default=dict)
    attempt_number=Column(Integer,default=1); retake_of_id=Column(Integer,nullable=True)

class InterviewQuestion(Base,T):
    __tablename__="interview_questions"
    session_id=Column(Integer,ForeignKey("interview_sessions.id"),index=True); question=Column(Text); order_index=Column(Integer,default=0); kind=Column(String,default=""); skill=Column(String,default="")
    parent_question_id=Column(Integer,nullable=True); why=Column(Text,default="")

class InterviewAnswer(Base,T):
    __tablename__="interview_answers"
    session_id=Column(Integer,ForeignKey("interview_sessions.id"),index=True); question_id=Column(Integer,ForeignKey("interview_questions.id"),nullable=True)
    answer=Column(Text,default=""); evaluation=Column(JSON,default=dict); activity=Column(JSON,default=dict); duration_sec=Column(Float,default=0); recording_ref=Column(String,default="")
    integrity=Column(JSON,default=dict)

class InterviewTranscript(Base,T):
    __tablename__="interview_transcripts"
    session_id=Column(Integer,ForeignKey("interview_sessions.id"),unique=True,index=True); transcript=Column(Text,default="")

class VoiceRecording(Base,T):
    __tablename__="voice_recordings"
    session_id=Column(Integer,ForeignKey("interview_sessions.id"),index=True); file_ref=Column(String); duration_sec=Column(Float,default=0)

class VideoRecording(Base,T):
    __tablename__="video_recordings"
    session_id=Column(Integer,ForeignKey("interview_sessions.id"),index=True); file_ref=Column(String); duration_sec=Column(Float,default=0)
    question_id=Column(Integer,ForeignKey("interview_questions.id"),nullable=True)

class Assessment(Base,T):
    __tablename__="assessments"
    creator_id=Column(Integer,ForeignKey("users.id"),nullable=True); title=Column(String); role_target=Column(String,default="")
    description=Column(Text,default=""); status=Column(String,default="published")

class AssessmentQuestion(Base,T):
    __tablename__="assessment_questions"
    assessment_id=Column(Integer,ForeignKey("assessments.id"),index=True); qtype=Column(String,default="mcq")  # mcq|short|coding|scenario|behavioral
    question=Column(Text); options=Column(JSON,default=list); correct_answer=Column(Text,default="")
    skill=Column(String,default=""); points=Column(Float,default=10)

class AssessmentSubmission(Base,T):
    __tablename__="assessment_submissions"
    assessment_id=Column(Integer,ForeignKey("assessments.id"),index=True); candidate_id=Column(Integer,ForeignKey("users.id"),index=True)
    answers=Column(JSON,default=dict); status=Column(String,default="submitted")

class AssessmentResult(Base,T):
    __tablename__="assessment_results"
    submission_id=Column(Integer,ForeignKey("assessment_submissions.id"),unique=True,index=True)
    candidate_id=Column(Integer,ForeignKey("users.id"),index=True); score=Column(Float,default=0); max_score=Column(Float,default=0)
    detail=Column(JSON,default=dict); reviewer_override=Column(Float,nullable=True); override_note=Column(Text,default="")

class RiskFlag(Base,T):
    __tablename__="risk_flags"
    candidate_id=Column(Integer,ForeignKey("users.id"),index=True); flag_type=Column(String); severity=Column(String,default="low")
    explanation=Column(Text); evidence=Column(JSON,default=list); status=Column(String,default="open",index=True)  # open|reviewed|dismissed|confirmed
    reviewer_note=Column(Text,default="")

class CareerTwin(Base,T):
    __tablename__="career_twins"
    candidate_id=Column(Integer,ForeignKey("users.id"),unique=True,index=True); data=Column(JSON,default=dict)
    history=Column(JSON,default=list)

class CareerRecommendation(Base,T):
    __tablename__="career_recommendations"
    candidate_id=Column(Integer,ForeignKey("users.id"),index=True); title=Column(String); detail=Column(Text,default=""); priority=Column(String,default="medium")

class Notification(Base,T):
    __tablename__="notifications"
    user_id=Column(Integer,ForeignKey("users.id"),index=True); title=Column(String); body=Column(Text,default=""); is_read=Column(Boolean,default=False)

class RecruiterReview(Base,T):
    __tablename__="recruiter_reviews"
    recruiter_id=Column(Integer,ForeignKey("users.id")); candidate_id=Column(Integer,ForeignKey("users.id"),index=True)
    application_id=Column(Integer,ForeignKey("applications.id"),nullable=True); rating=Column(Float,default=0); note=Column(Text,default="")

class HiringDecision(Base,T):
    __tablename__="hiring_decisions"
    application_id=Column(Integer,ForeignKey("applications.id"),index=True); decided_by=Column(Integer,ForeignKey("users.id"))
    decision=Column(String); note=Column(Text,default="")

class AuditLog(Base,T):
    __tablename__="audit_logs"
    user_id=Column(Integer,nullable=True,index=True); action=Column(String,index=True); detail=Column(Text,default="")

class PlatformSetting(Base,T):
    __tablename__="platform_settings"
    key=Column(String,unique=True,index=True); value=Column(JSON,default=dict)

class EmailOutbox(Base,T):
    """Email-style notification log. No SMTP is configured by default, so
    rows are honestly marked logged_not_sent until a mailer is wired in."""
    __tablename__="email_outbox"
    user_id=Column(Integer,ForeignKey("users.id"),nullable=True,index=True)
    to_email=Column(String,default=""); subject=Column(String,default=""); body=Column(Text,default="")
    event=Column(String,default="notification",index=True); status=Column(String,default="logged_not_sent",index=True)

class InterviewSchedule(Base,T):
    __tablename__="interview_schedules"
    recruiter_id=Column(Integer,ForeignKey("users.id"),index=True)
    candidate_id=Column(Integer,ForeignKey("users.id"),nullable=True,index=True)
    application_id=Column(Integer,ForeignKey("applications.id"),nullable=True,index=True)
    job_id=Column(Integer,ForeignKey("jobs.id"),nullable=True)
    starts_at=Column(String,nullable=False); duration_min=Column(Integer,default=30)
    timezone=Column(String,default="Asia/Karachi"); status=Column(String,default="open",index=True)  # open|booked|cancelled|completed
    note=Column(Text,default=""); meeting_note=Column(Text,default="")

class JobTemplate(Base,T):
    __tablename__="job_templates"
    owner_id=Column(Integer,nullable=True,index=True); name=Column(String,nullable=False)
    category=Column(String,default="General"); title=Column(String,default="")
    description=Column(Text,default=""); required_skills=Column(JSON,default=list)
    experience_level=Column(String,default="Mid"); qualifications=Column(Text,default="")
    responsibilities=Column(Text,default=""); assessment_criteria=Column(Text,default="")
    location=Column(String,default="Remote"); is_builtin=Column(Boolean,default=False)
