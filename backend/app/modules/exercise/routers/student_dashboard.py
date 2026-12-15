# File Name: student_dashboard.py
# Description: API Router for Student Dashboard aggregated metrics, competency radar, and upcoming assignments feed.
# Created At: 2026-10-07
# Created By: Tam Khang
# Updated At: 2026-12-15
# Updated By: Tam Khang

from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from app.core.database import get_db
from models.models import (
    User, Role, StudentClass, Class, ClassAssignment, Exercise,
    StudentExerciseAttempt, Subject
)
from app.modules.auth.dependencies import require_perm, get_current_user

router = APIRouter(prefix="/api/v1/student", tags=["student-dashboard"])


class StudyMetricsOut(BaseModel):
    completed_exercises_count: int = 0
    classroom_completed_count: int = 0
    ai_completed_count: int = 0
    accuracy_rate: float = 0.0
    study_time_minutes: int = 0


class RadarSubjectCompetencyOut(BaseModel):
    subject_id: Optional[UUID] = None
    subject_name: str
    score: float
    max_score: float = 10.0


class QualitativeFeedbackOut(BaseModel):
    title: str
    quote: str
    author_name: str
    author_initial: str = "T"
    feedback_type: str = "strengths"


class UpcomingAssignmentItemOut(BaseModel):
    assignment_id: UUID
    exercise_id: UUID
    title: str
    subject_name: str
    due_at: datetime
    duration_minutes: int = 45
    total_questions: int = 0
    is_overdue: bool = False
    is_completed: bool = False
    is_ai_generated: bool = False
    category: str = "class_exercise"


class ScheduleSessionOut(BaseModel):
    day_of_week: int
    period: int
    subject_name: str
    room: str
    teacher_name: str
    start_time: str
    end_time: str


class StudentDashboardDataOut(BaseModel):
    metrics: StudyMetricsOut
    radar_competency: List[RadarSubjectCompetencyOut]
    ai_radar_competency: List[RadarSubjectCompetencyOut] = Field(default_factory=list)
    qualitative_feedback: List[QualitativeFeedbackOut]
    upcoming_assignments: List[UpcomingAssignmentItemOut]
    weekly_schedule: List[ScheduleSessionOut]


@router.get(
    "/dashboard",
    response_model=StudentDashboardDataOut,
    dependencies=[Depends(require_perm("EXE_ASSIGNMENT_VIEW"))]
)
def get_student_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Retrieve aggregated dashboard data for the authenticated student.
    Includes core metrics, competency radar, qualitative feedback, urgent assignments, and schedule.
    """
    # 1. Fetch completed attempts on active assignments and exercises only
    attempts = db.query(StudentExerciseAttempt).join(
        ClassAssignment, StudentExerciseAttempt.assignment_id == ClassAssignment.assignment_id
    ).join(
        Exercise, ClassAssignment.exercise_id == Exercise.exercise_id
    ).filter(
        StudentExerciseAttempt.student_id == current_user.user_id,
        StudentExerciseAttempt.status != "DELETED",
        StudentExerciseAttempt.is_finished == True,
        ClassAssignment.status != "DELETED",
        Exercise.status != "DELETED",
    ).order_by(StudentExerciseAttempt.end_time.desc()).all()

    classroom_finished_ids = set()
    ai_finished_ids = set()
    classroom_scores_by_subject: Dict[UUID, List[float]] = {}
    ai_scores_by_subject: Dict[UUID, List[float]] = {}

    for att in attempts:
        assignment = att.assignment
        exercise = assignment.exercise if assignment else None
        is_personal_ai = bool(assignment and assignment.owner_student_id is not None)
        if is_personal_ai:
            ai_finished_ids.add(att.assignment_id)
        else:
            classroom_finished_ids.add(att.assignment_id)

        if att.score is not None and exercise and exercise.subject_id:
            score_val = float(att.score)
            if is_personal_ai:
                ai_scores_by_subject.setdefault(exercise.subject_id, []).append(score_val)
            else:
                classroom_scores_by_subject.setdefault(exercise.subject_id, []).append(score_val)

    completed_count = len(classroom_finished_ids) + len(ai_finished_ids)
    total_seconds = sum(att.total_time_seconds or 0 for att in attempts)
    valid_scores = [float(att.score) for att in attempts if att.score is not None]
    avg_score = (sum(valid_scores) / len(valid_scores)) if valid_scores else 0.0
    accuracy_pct = round(avg_score * 10, 1) if valid_scores else 0.0

    metrics = StudyMetricsOut(
        completed_exercises_count=completed_count,
        classroom_completed_count=len(classroom_finished_ids),
        ai_completed_count=len(ai_finished_ids),
        accuracy_rate=accuracy_pct,
        study_time_minutes=round(total_seconds / 60) if total_seconds > 0 else 0
    )

    # 2. Radar competency computed strictly from real DB attempts (0.0 when no scored attempts exist)
    subjects = db.query(Subject).filter(Subject.status != "DELETED").order_by(Subject.subject_name.asc()).all()
    subject_name_map = {s.subject_id: s.subject_name for s in subjects}

    radar_list: List[RadarSubjectCompetencyOut] = []
    ai_radar_list: List[RadarSubjectCompetencyOut] = []
    for s in subjects:
        c_vals = classroom_scores_by_subject.get(s.subject_id, [])
        c_avg = round(sum(c_vals) / len(c_vals), 1) if c_vals else 0.0
        radar_list.append(RadarSubjectCompetencyOut(
            subject_id=s.subject_id,
            subject_name=s.subject_name,
            score=c_avg
        ))

        a_vals = ai_scores_by_subject.get(s.subject_id, [])
        a_avg = round(sum(a_vals) / len(a_vals), 1) if a_vals else 0.0
        ai_radar_list.append(RadarSubjectCompetencyOut(
            subject_id=s.subject_id,
            subject_name=s.subject_name,
            score=a_avg
        ))

    # 3. Qualitative feedback extracted from real teacher grading feedback on attempts
    qualitative_feedback: List[QualitativeFeedbackOut] = []
    for att in attempts:
        details = att.detailed_results if isinstance(att.detailed_results, dict) else {}
        fb_text = (details.get("teacher_feedback") or details.get("feedback") or "").strip()
        if not fb_text:
            continue
        assigner = att.assignment.assigner if (att.assignment and att.assignment.assigner) else None
        author_name = assigner.full_name if assigner and assigner.full_name else "Giáo viên"
        author_initial = author_name.strip().split()[-1][0].upper() if author_name.strip() else "G"
        ex_title = att.assignment.exercise.title if (att.assignment and att.assignment.exercise) else "Nhận xét bài tập"
        qualitative_feedback.append(
            QualitativeFeedbackOut(
                title=ex_title,
                quote=fb_text,
                author_name=author_name,
                author_initial=author_initial,
                feedback_type="strengths" if len(qualitative_feedback) == 0 else "improvements"
            )
        )
        if len(qualitative_feedback) >= 2:
            break

    # 4. Upcoming assignments
    enrolled_classes = db.query(StudentClass.class_id).filter(
        StudentClass.student_id == current_user.user_id,
        StudentClass.status != "DELETED"
    ).all()
    class_ids = [c[0] for c in enrolled_classes]

    upcoming_list: List[UpcomingAssignmentItemOut] = []
    now = datetime.now(timezone.utc)
    # Personal (guest/AI) assignments are included even without any class.
    assignments = db.query(ClassAssignment).join(
        Exercise, ClassAssignment.exercise_id == Exercise.exercise_id
    ).filter(
        or_(ClassAssignment.class_id.in_(class_ids),
            ClassAssignment.owner_student_id == current_user.user_id),
        ClassAssignment.status != "DELETED",
        Exercise.status != "DELETED",
        # Hide other students' personal AI assignments
        or_(ClassAssignment.owner_student_id.is_(None),
            ClassAssignment.owner_student_id == current_user.user_id)
    ).order_by(ClassAssignment.due_at.asc()).all()

    finished_assignment_ids = classroom_finished_ids | ai_finished_ids

    for a in assignments:
        is_finished = a.assignment_id in finished_assignment_ids
        due_at = a.due_at if a.due_at.tzinfo else a.due_at.replace(tzinfo=timezone.utc)
        is_overdue = due_at < now and not is_finished
        is_ai = bool(a.owner_student_id is not None or (a.exercise.ai_metadata or {}).get("is_ai_generated"))
        s_name = subject_name_map.get(a.exercise.subject_id, "Bộ môn")
        upcoming_list.append(
            UpcomingAssignmentItemOut(
                assignment_id=a.assignment_id,
                exercise_id=a.exercise_id,
                title=a.exercise.title,
                subject_name=s_name,
                due_at=a.due_at,
                duration_minutes=int((a.exercise.ai_metadata or {}).get("duration_minutes") or 45),
                total_questions=a.exercise.total_questions or 0,
                is_overdue=is_overdue,
                is_completed=is_finished,
                is_ai_generated=is_ai,
                category="ai_generated" if is_ai else ("exam" if a.exercise.exercise_kind == "EXAM" else "class_exercise")
            )
        )

    # 5. Weekly Schedule (empty until a real timetable model is stored in DB)
    weekly_schedule: List[ScheduleSessionOut] = []

    return StudentDashboardDataOut(
        metrics=metrics,
        radar_competency=radar_list,
        ai_radar_competency=ai_radar_list,
        qualitative_feedback=qualitative_feedback,
        upcoming_assignments=upcoming_list,
        weekly_schedule=weekly_schedule
    )
