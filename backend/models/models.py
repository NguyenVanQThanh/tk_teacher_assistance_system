"""
File Name: models.py
Description: Database models definition for tables (User, Role, Permission, Exercise, Question, ScheduleNote, etc.).
Created At: 2026-07-04
Created By: Tam Khang
Updated At: 2026-11-15
Updated By: AI Agent
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, Date, ForeignKey, DateTime, CheckConstraint, PrimaryKeyConstraint, Boolean, JSON, Numeric, Float, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB, TSVECTOR
from pgvector.sqlalchemy import Vector
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from models.base import Base


# =====================================================================
# 1. ACCOUNT MANAGEMENT & AUTHORIZATION
# =====================================================================

class User(Base):
    __tablename__ = 'users'

    user_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    phone = Column(String(20), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(100), nullable=False)
    birthday = Column(Date, nullable=True)
    role_id = Column(UUID(as_uuid=True), ForeignKey('roles.role_id'), nullable=False) # Note: You need to define the roles table first if errors occur
    status = Column(String(20), default='ACTIVE')
    # Guest accounts: real users rows created without credentials (see POST /auth/guest).
    is_guest = Column(Boolean, nullable=False, default=False, server_default='false')
    guest_key_hash = Column(String(64), unique=True, nullable=True)
    guest_ip = Column(String(45), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Permission(Base):
    __tablename__ = 'permissions'

    permission_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    permission_code = Column(String(100), unique=True, nullable=False)
    name = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    module = Column(String(50), nullable=True)
    http_method = Column(String(10), nullable=True)
    url_pattern = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class RolePermission(Base):
    __tablename__ = 'role_permissions'

    role_id = Column(UUID(as_uuid=True), ForeignKey('roles.role_id', ondelete='CASCADE'), nullable=False)
    permission_id = Column(UUID(as_uuid=True), ForeignKey('permissions.permission_id', ondelete='CASCADE'), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        PrimaryKeyConstraint('role_id', 'permission_id'),
    )


class UserPermission(Base):
    __tablename__ = 'user_permissions'

    user_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False)
    permission_id = Column(UUID(as_uuid=True), ForeignKey('permissions.permission_id', ondelete='CASCADE'), nullable=False)
    effect = Column(String(5), nullable=False, default='allow')
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        PrimaryKeyConstraint('user_id', 'permission_id'),
        CheckConstraint("effect IN ('allow', 'deny')", name='chk_user_perm_effect'),
    )


# =====================================================================
# 2. ORGANIZATIONAL STRUCTURE
# =====================================================================

class Subject(Base):
    __tablename__ = 'subjects'

    subject_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    subject_name = Column(String(100), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(20), default='ACTIVE', nullable=False)
    # Head of the subject department; their published documents/exercises are shared with teachers of the subject.
    head_teacher_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='SET NULL'), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Class(Base):
    __tablename__ = 'classes'

    class_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    class_name = Column(String(50), unique=True, nullable=False)
    homeroom_teacher_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='SET NULL'), nullable=True)
    academic_year = Column(String(20), nullable=True)
    status = Column(String(20), default='ACTIVE', nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class StudentClass(Base):
    __tablename__ = 'student_class'

    student_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False)
    class_id = Column(UUID(as_uuid=True), ForeignKey('classes.class_id', ondelete='CASCADE'), nullable=False)
    student_code = Column(String(50), unique=True, nullable=True)
    status = Column(String(20), default='ACTIVE', nullable=False)

    __table_args__ = (
        PrimaryKeyConstraint('student_id', 'class_id'),
    )

    student = relationship("User", foreign_keys=[student_id])
    class_obj = relationship("Class", foreign_keys=[class_id])

    @property
    def student_name(self):
        return self.student.full_name if self.student else None


class TeacherSubject(Base):
    __tablename__ = 'teacher_subjects'

    teacher_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False)
    class_id = Column(UUID(as_uuid=True), ForeignKey('classes.class_id', ondelete='CASCADE'), nullable=False)
    subject_id = Column(UUID(as_uuid=True), ForeignKey('subjects.subject_id', ondelete='CASCADE'), nullable=False)
    status = Column(String(20), default='ACTIVE', nullable=False)

    __table_args__ = (
        PrimaryKeyConstraint('teacher_id', 'class_id', 'subject_id'),
    )


# =====================================================================
# 3. LEARNING MATERIALS & ASSIGNMENTS
# =====================================================================

class Document(Base):
    __tablename__ = 'documents'

    document_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    uploaded_by = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False)
    subject_id = Column(UUID(as_uuid=True), ForeignKey('subjects.subject_id', ondelete='SET NULL'), nullable=True)
    title = Column(String(255), nullable=False)
    file_url = Column(String(500), nullable=True)
    file_type = Column(String(20), nullable=True)
    file_size = Column(Integer, default=0, nullable=True)
    file_hash = Column(String(64), nullable=True, index=True)
    download_count = Column(Integer, default=0, nullable=False, server_default='0')
    grade = Column(String(20), nullable=True, default='12', server_default='12')
    document_type = Column(String(50), nullable=True, default='reference', server_default='reference')
    raw_content = Column(Text, nullable=True)
    status = Column(String(20), default='Uploaded')
    ingest_status = Column(Text, default='PENDING', server_default='PENDING')
    ingest_error = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class SgkChunk(Base):
    """Textbook (SGK) RAG chunk; data loaded by app/scripts/load_sgk_rag.py."""
    __tablename__ = 'chunks'

    id = Column(Text, primary_key=True)
    doc_id = Column(Text, nullable=False, index=True)
    page = Column(Integer, nullable=False)
    chuong = Column(Text, nullable=True)
    bai = Column(Text, nullable=True)
    modality = Column(Text, nullable=False)
    content = Column(Text, nullable=False)
    embedding = Column(Text().with_variant(Vector(1024), 'postgresql'), nullable=False)
    meta = Column(JSON().with_variant(JSONB(), 'postgresql'), nullable=True)
    tsv = Column(Text().with_variant(TSVECTOR(), 'postgresql'), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class SgkDoc(Base):
    __tablename__ = 'sgk_docs'

    doc_id = Column(Text, primary_key=True)
    grade = Column(Integer, nullable=False)
    subject_key = Column(Text, nullable=False)
    title = Column(Text, nullable=False)
    status = Column(Text, default='ACTIVE', server_default='ACTIVE')


class DocumentChunk(Base):
    """Chunk of a teacher-uploaded document (soft delete via status)."""
    __tablename__ = 'document_chunks'

    chunk_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey('documents.document_id'), nullable=False, index=True)
    page = Column(Integer, nullable=True)
    modality = Column(Text, nullable=False)
    content = Column(Text, nullable=False)
    embedding = Column(Text().with_variant(Vector(1024), 'postgresql'), nullable=False)
    meta = Column(JSON().with_variant(JSONB(), 'postgresql'), nullable=True)
    tsv = Column(Text().with_variant(TSVECTOR(), 'postgresql'), nullable=True)
    status = Column(Text, nullable=False, default='ACTIVE', server_default='ACTIVE')
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Exercise(Base):
    __tablename__ = 'exercises'

    exercise_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False)
    subject_id = Column(UUID(as_uuid=True), ForeignKey('subjects.subject_id', ondelete='CASCADE'), nullable=False)
    created_by = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False)
    total_questions = Column(Integer, default=0)
    ai_metadata = Column(JSON, nullable=True)
    # PRACTICE (default, answers always visible) or EXAM (answers hidden until the teacher releases them).
    exercise_kind = Column(String(20), default='PRACTICE', server_default='PRACTICE', nullable=False)
    status = Column(String(20), default='ACTIVE', nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    questions = relationship("Question", back_populates="exercise")

    @property
    def answers_released(self) -> bool:
        """True when the exercise has active assignments and all of them have released answers."""
        active = [a for a in (self.assignments or []) if a.status != 'DELETED']
        return bool(active) and all(a.answers_released_at is not None for a in active)


class Question(Base):
    __tablename__ = 'questions'

    question_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    exercise_id = Column(UUID(as_uuid=True), ForeignKey('exercises.exercise_id', ondelete='CASCADE'), nullable=False)
    document_id = Column(UUID(as_uuid=True), ForeignKey('documents.document_id', ondelete='SET NULL'), nullable=True)
    content = Column(Text, nullable=False)
    content_markdown = Column(Text, nullable=True)
    content_latex = Column(Text, nullable=True)
    segments = Column(JSON, nullable=True)
    confidence_score = Column(Numeric(5, 2), nullable=True)
    needs_review = Column(Boolean, default=False, nullable=False)
    question_type = Column(String(20), nullable=False, default='MultipleChoice')
    difficulty = Column(String(20), nullable=True)
    correct_answer = Column(Text, nullable=True)
    explanation = Column(Text, nullable=True)
    display_order = Column(Integer, default=0)
    image_url = Column(String(500), nullable=True)
    image_metadata = Column(JSON, nullable=True)
    is_ai_generated = Column(Boolean, default=False)
    status = Column(String(20), default='ACTIVE', nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    exercise = relationship("Exercise", back_populates="questions")
    answer_options = relationship(
        "AnswerOption",
        back_populates="question",
        primaryjoin="and_(Question.question_id == AnswerOption.question_id, AnswerOption.status != 'DELETED')",
    )


class AnswerOption(Base):
    __tablename__ = 'answer_options'

    option_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_id = Column(UUID(as_uuid=True), ForeignKey('questions.question_id', ondelete='CASCADE'), nullable=False)
    content = Column(Text, nullable=False)
    is_correct = Column(Boolean, default=False)
    display_order = Column(Integer, default=0)
    status = Column(String(20), default='ACTIVE', server_default='ACTIVE', nullable=False)

    question = relationship("Question", back_populates="answer_options")


class ClassAssignment(Base):
    __tablename__ = 'class_assignments'

    assignment_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # NULL only for personal assignments (owner_student_id set).
    class_id = Column(UUID(as_uuid=True), ForeignKey('classes.class_id', ondelete='CASCADE'), nullable=True)
    exercise_id = Column(UUID(as_uuid=True), ForeignKey('exercises.exercise_id', ondelete='CASCADE'), nullable=False)
    assigned_by = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False)
    assigned_at = Column(DateTime(timezone=True), server_default=func.now())
    due_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(20), default='ACTIVE', nullable=False)
    # Added 2026-11-12 so updates (incl. soft delete/restore) are visible to the data-version
    # sync endpoint; previously only assigned_at existed and cancellations were invisible.
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    # Set by the teacher to reveal per-question results/answers of an exam to students; NULL = hidden.
    answers_released_at = Column(DateTime(timezone=True), nullable=True)
    # Set for personal (student AI-generated) assignments; NULL means class-wide.
    owner_student_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='SET NULL'), nullable=True, index=True)

    class_obj = relationship("Class", backref="assignments")
    exercise = relationship("Exercise", backref="assignments")
    assigner = relationship("User", foreign_keys=[assigned_by], backref="created_assignments")

    __table_args__ = (
        CheckConstraint('class_id IS NOT NULL OR owner_student_id IS NOT NULL', name='chk_assignment_class_or_owner'),
    )



class Role(Base):
    __tablename__ = 'roles'
    
    role_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(50), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=func.now())
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())


class StudentExerciseAttempt(Base):
    __tablename__ = 'student_exercise_attempts'

    attempt_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False)
    assignment_id = Column(UUID(as_uuid=True), ForeignKey('class_assignments.assignment_id', ondelete='CASCADE'), nullable=False)
    start_time = Column(DateTime(timezone=True), server_default=func.now())
    end_time = Column(DateTime(timezone=True), nullable=True)
    total_time_seconds = Column(Integer, nullable=True)
    score = Column(Numeric(5, 2), nullable=True)
    detailed_results = Column(JSON, nullable=True)
    is_finished = Column(Boolean, default=False, nullable=False)
    status = Column(String(20), default='ACTIVE', nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    student = relationship("User", backref="exercise_attempts")
    assignment = relationship("ClassAssignment", backref="attempts")


# =====================================================================
# AGE VALIDATION TRIGGERS FOR USERS
# =====================================================================
from datetime import date
from sqlalchemy import event, select
from sqlalchemy.orm import Session

@event.listens_for(User, 'before_insert')
@event.listens_for(User, 'before_update')
def check_user_age_by_role(mapper, connection, target):
    """
    Validation trigger:
    - Student users must be at least 16 years old.
    - Teacher users must be at least 22 years old.
    """
    if target.birthday and target.role_id:
        role = None
        session = Session.object_session(target)
        if session:
            role = session.query(Role).filter(Role.role_id == target.role_id).first()
        if not role:
            res = connection.execute(
                select(Role.name).where(Role.role_id == target.role_id)
            ).fetchone()
            role_name = res[0] if res else None
        else:
            role_name = role.name

        if role_name:
            today = date.today()
            b_date = target.birthday if isinstance(target.birthday, date) else date.fromisoformat(str(target.birthday))
            age = today.year - b_date.year - ((today.month, today.day) < (b_date.month, b_date.day))
            if role_name.lower() == "student" and age < 16:
                raise ValueError(f"Student must be at least 16 years old. (Given birthday: {b_date}, age: {age})")
            elif role_name.lower() == "teacher" and age < 22:
                raise ValueError(f"Teacher must be at least 22 years old. (Given birthday: {b_date}, age: {age})")


class ApprovalRequest(Base):
    __tablename__ = 'approval_requests'

    request_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    requester_name = Column(String(100), nullable=False)
    requester_sub = Column(String(150), nullable=True)
    avatar_text = Column(String(10), nullable=True)
    avatar_bg = Column(String(30), nullable=True)
    is_system = Column(Boolean, default=False, nullable=False)
    type = Column(String(255), nullable=False)
    status = Column(String(20), default='pending', nullable=False)  # pending | approved | rejected | processed | DELETED
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='SET NULL'), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    review_note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    reviewer = relationship("User", foreign_keys=[reviewed_by], backref="reviewed_requests")


class SupportTicket(Base):
    __tablename__ = 'support_tickets'

    ticket_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    full_name = Column(String(100), nullable=True)
    phone = Column(String(20), nullable=False)
    request_type = Column(String(30), nullable=False)  # forgot_password | new_account
    message = Column(Text, nullable=True)
    status = Column(String(20), default='PENDING', nullable=False)  # PENDING | PROCESSED | DELETED (Strict Soft Delete)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        CheckConstraint("request_type IN ('forgot_password', 'new_account')", name='chk_support_ticket_request_type'),
        CheckConstraint("status IN ('PENDING', 'PROCESSED', 'DELETED')", name='chk_support_ticket_status'),
    )


class AuditLog(Base):
    __tablename__ = 'audit_logs'

    log_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    actor_name = Column(String(100), nullable=True)
    ip_address = Column(String(45), nullable=True)
    severity = Column(String(20), default='info', nullable=False)  # info | warning | danger
    status = Column(String(20), default='ACTIVE', nullable=False)  # ACTIVE | DELETED
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class ScheduleNote(Base):
    __tablename__ = 'schedule_notes'

    note_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id', ondelete='CASCADE'), nullable=False)
    content = Column(Text, nullable=False)
    note_date = Column(Date, nullable=True)
    status = Column(String(20), default='ACTIVE', nullable=False)  # ACTIVE | DELETED (Strict Soft Delete)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user = relationship("User", backref="schedule_notes")


class BusinessEvent(Base):
    """One AI generation / OCR outcome, kept forever for the admin all-time monitoring totals."""
    __tablename__ = 'business_events'

    event_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    kind = Column(String(32), nullable=False)
    ok = Column(Boolean, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (Index('ix_business_events_kind_created_at', 'kind', 'created_at'),)


class ApiRequestMetric(Base):
    """One recorded API request (in-memory collector -> periodic bulk insert).

    Deliberately uses portable column types (no JSONB/pgvector) so the table can also be
    created on the SQLite test database. user_ref/ip_ref are anonymized hashes, never raw
    user ids or IP addresses.
    """
    __tablename__ = 'api_request_metrics'

    metric_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_id = Column(String(64), nullable=False)
    method = Column(String(10), nullable=False)
    route = Column(String(255), nullable=False)
    path = Column(String(512), nullable=False)
    status_code = Column(Integer, nullable=False)
    duration_ms = Column(Float, nullable=False, default=0.0)
    request_bytes = Column(Integer, nullable=False, default=0)
    response_bytes = Column(Integer, nullable=False, default=0)
    user_ref = Column(String(64), nullable=False, default='anonymous')
    ip_ref = Column(String(64), nullable=False, default='anonymous')
    is_error = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        Index('ix_api_request_metrics_created_at', 'created_at'),
        Index('ix_api_request_metrics_route', 'route'),
        Index('ix_api_request_metrics_status_code', 'status_code'),
    )



class Notification(Base):
    """In-app notification addressed to exactly one user. Soft delete via status=DELETED."""
    __tablename__ = 'notifications'

    notification_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id'), nullable=False)
    type = Column(String(50), nullable=False)
    title = Column(String(255), nullable=False)
    body = Column(Text, nullable=True)
    link = Column(String(255), nullable=True)  # Frontend route to open on click
    is_read = Column(Boolean, nullable=False, default=False)
    read_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(20), nullable=False, default='ACTIVE')  # ACTIVE | DELETED (Strict Soft Delete)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE', 'DELETED')", name='chk_notification_status'),
        Index('ix_notifications_user_status_created', 'user_id', 'status', 'created_at'),
    )


class BackgroundJob(Base):
    """Queued unit of slow work (AI generation, question import) run by the in-process job worker.

    Rows are never deleted: finished jobs stay as history (Strict Soft Delete policy).
    """
    __tablename__ = 'background_jobs'

    job_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey('users.user_id'), nullable=False)
    kind = Column(String(50), nullable=False)
    status = Column(String(20), nullable=False, default='QUEUED')  # QUEUED | RUNNING | DONE | FAILED
    progress = Column(Integer, nullable=False, default=0)  # 0-100
    stage = Column(String(50), nullable=True)  # machine code, translated by the frontend
    attempts = Column(Integer, nullable=False, default=0)
    payload = Column(JSON().with_variant(JSONB(), 'postgresql'), nullable=False)
    result = Column(JSON().with_variant(JSONB(), 'postgresql'), nullable=True)
    error = Column(JSON().with_variant(JSONB(), 'postgresql'), nullable=True)  # {http_status, detail}
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("status IN ('QUEUED', 'RUNNING', 'DONE', 'FAILED')", name='chk_background_job_status'),
        Index('ix_background_jobs_status_created', 'status', 'created_at'),
        Index('ix_background_jobs_user_created', 'user_id', 'created_at'),
    )
