# File Name: exercises.py
# Description: API Router for Exercise endpoints (F-EXE-01).
# Created At: 2026-07-31
# Created By: Tam Khang
# Updated At: 2026-11-17
# Updated By: AI Agent

import json
import hashlib
import logging
import re
from uuid import UUID
from typing import List, Optional, Tuple
from fastapi import APIRouter, Depends, Query, UploadFile, File, Form, HTTPException, Response, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core import config as app_config
from app.core.background_jobs import enqueue, get_job, to_public
from app.modules.exercise.jobs import KIND_IMPORT, KIND_TEACHER_AI, encode_upload
from app.core.database import get_db
from app.modules.academic.scoping import get_user_role_name
from app.modules.auth import access_policy
from models.models import BackgroundJob, User, Exercise
from app.modules.auth.dependencies import require_perm, get_current_user
from app.modules.exercise.schemas import (
    AnswerReleaseRequest, ExerciseCreate, ExerciseUpdate, ExerciseOut,
    PaginatedExerciseOut, CursorPaginatedExerciseOut,
    QuestionCreate, QuestionOut, AnswerOptionCreate, QuestionTypeEnum,
    AiExerciseGenerateRequest, AiExerciseGenerateOut
)
from app.modules.exercise.services.exercise_service import ExerciseService
from app.modules.exercise.services.ai_exercise_service import AiExerciseService
from app.modules.exercise.services.question_service import QuestionService
from app.modules.exercise.services.import_parser_service import ImportParserService
from app.modules.exercise.services.answer_solver_service import AnswerSolverService
from app.modules.exercise.services.pdf_export_service import PdfExportService
from app.modules.exercise.services.question_order import question_sort_key
from app.core.resource_limits import (
    IMPORT_SEMAPHORE,
    PDF_EXPORT_ACQUIRE_TIMEOUT_SECONDS,
    PDF_EXPORT_SEMAPHORE,
)


logger = logging.getLogger("smartlms.exercise.router")
router = APIRouter(prefix="/api/v1/exercises", tags=["exercise-bank"])


def _pdf_page_count(filename: str, data: bytes) -> int:
    """Page count of a PDF upload (0 for non-PDF or unreadable files; the parser reports those itself)."""
    if not (filename or "").lower().endswith(".pdf"):
        return 0
    try:
        import fitz  # PyMuPDF
        with fitz.open(stream=data, filetype="pdf") as doc:
            return doc.page_count
    except Exception:  # noqa: BLE001 - corrupt file is reported by the parser
        return 0


def _enforce_import_page_cap(filename: str, data: bytes) -> None:
    """Reject PDFs above IMPORT_MAX_PDF_PAGES before any OCR cost is spent."""
    if _pdf_page_count(filename, data) > app_config.IMPORT_MAX_PDF_PAGES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={"code": "ERR-EXE-IMPORT_TOO_MANY_PAGES",
                    "message": f"PDF has too many pages (max {app_config.IMPORT_MAX_PDF_PAGES}). Please split the file."})


def _enforce_guest_import_limit(db: Session, user: User) -> None:
    """Cap OCR import jobs per guest; every queued job counts so retries cannot bypass the cap."""
    if not user.is_guest:
        return
    used = db.query(BackgroundJob).filter(
        BackgroundJob.user_id == user.user_id, BackgroundJob.kind == KIND_IMPORT).count()
    if used >= app_config.GUEST_IMPORT_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "ERR-EXE-GUEST_IMPORT_LIMIT",
                    "message": "Guest accounts have reached the question import limit."})



def get_exercise_service(db: Session = Depends(get_db)) -> ExerciseService:
    """Dependency provider for ExerciseService."""
    return ExerciseService(db)


def get_question_service(db: Session = Depends(get_db)) -> QuestionService:
    """Dependency provider for QuestionService."""
    return QuestionService(db)


@router.post(
    "",
    response_model=ExerciseOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_perm("EXE_EXERCISE_MANAGE"))]
)
def create_exercise(
    payload: ExerciseCreate,
    service: ExerciseService = Depends(get_exercise_service),
    current_user: User = Depends(get_current_user)
):
    """
    Create a new exercise. Requires EXE_EXERCISE_MANAGE permission.
    """
    return service.create_exercise(current_user, payload)


from app.modules.auth.services.permission_service import PermissionService


def require_any_perm(*permission_codes: str):
    def dependency(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> None:
        effective_perms = PermissionService.get_effective_permissions(db, user.user_id, user.role_id)
        if not any(code in effective_perms for code in permission_codes):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "ERR-AUTH-FORBIDDEN",
                    "message": "You do not have permission to access this resource."
                }
            )
    return dependency


@router.post(
    "/ai-generate",
    response_model=AiExerciseGenerateOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_any_perm("EXE_ATTEMPT_SUBMIT", "EXE_EXERCISE_VIEW", "EXE_EXERCISE_MANAGE"))]
)
def generate_ai_exercise(
    payload: AiExerciseGenerateRequest,
    service: ExerciseService = Depends(get_exercise_service),
    current_user: User = Depends(get_current_user)
):
    """
    Teacher-only AI exercise generation. Students use POST /api/v1/ai-exercises/student.
    """
    role_name = get_user_role_name(service.db, current_user)
    if not access_policy.is_teacher(role_name) and role_name != "Admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "ERR-EXE-AI_TEACHER_ONLY", "message": "Only teachers can generate exercises here."}
        )
    if payload.document_ids:
        visible = access_policy.visible_document_ids(service.db, current_user, payload.document_ids)
        if any(d not in visible for d in payload.document_ids):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "ERR-DOC-NOT_FOUND", "message": "Document not found."}
            )
    return service.generate_ai_exercise(current_user, payload)


@router.post(
    "/ai-generate/jobs",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_any_perm("EXE_ATTEMPT_SUBMIT", "EXE_EXERCISE_VIEW", "EXE_EXERCISE_MANAGE"))]
)
def start_ai_generate_job(
    payload: AiExerciseGenerateRequest,
    service: ExerciseService = Depends(get_exercise_service),
    current_user: User = Depends(get_current_user)
):
    """Same checks as POST /ai-generate, but runs in the background; poll GET /ai-generate/jobs/{job_id}."""
    role_name = get_user_role_name(service.db, current_user)
    if not access_policy.is_teacher(role_name) and role_name != "Admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "ERR-EXE-AI_TEACHER_ONLY", "message": "Only teachers can generate exercises here."}
        )
    if payload.document_ids:
        visible = access_policy.visible_document_ids(service.db, current_user, payload.document_ids)
        if any(d not in visible for d in payload.document_ids):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "ERR-DOC-NOT_FOUND", "message": "Document not found."}
            )
    AiExerciseService(service.db)._enforce_guest_ai_limit(current_user)  # fail fast instead of a failed job
    job = enqueue(service.db, current_user.user_id, KIND_TEACHER_AI, json.loads(payload.model_dump_json()))
    return to_public(service.db, job)

@router.get(
    "/ai-generate/jobs/{job_id}",
    dependencies=[Depends(require_any_perm("EXE_ATTEMPT_SUBMIT", "EXE_EXERCISE_VIEW", "EXE_EXERCISE_MANAGE"))]
)
def get_ai_generate_job(job_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Job state: running | done (with result) | error (with http_status and detail)."""
    job = get_job(db, job_id, current_user.user_id, kind=KIND_TEACHER_AI)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ERR-EXE-AI_JOB_NOT_FOUND", "message": "Job not found."}
        )
    return job

@router.get(
    "",
    response_model=CursorPaginatedExerciseOut,
    dependencies=[Depends(require_perm("EXE_EXERCISE_VIEW"))]
)
def list_exercises(
    subject_id: Optional[UUID] = Query(None, description="Filter by subject ID"),
    search: Optional[str] = Query(None, description="Search exercises by title"),
    cursor: Optional[str] = Query(None, description="Keyset pagination cursor token"),
    direction: str = Query("next", description="Pagination direction: next or prev"),
    page_size: int = Query(6, ge=1, le=100, description="Page size (default 6)"),
    service: ExerciseService = Depends(get_exercise_service),
    current_user: User = Depends(get_current_user)
):
    """
    List exercises within the user's teaching scope with Keyset / Cursor-based pagination (zero OFFSET).
    Requires EXE_EXERCISE_VIEW permission.
    """
    return service.list_exercises(
        current_user,
        subject_id=subject_id,
        search=search,
        cursor=cursor,
        direction=direction,
        page_size=page_size
    )


@router.get(
    "/{exercise_id}",
    response_model=ExerciseOut,
    dependencies=[Depends(require_perm("EXE_EXERCISE_VIEW"))]
)
def get_exercise_detail(
    exercise_id: UUID,
    service: ExerciseService = Depends(get_exercise_service),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieve details of an exercise including its questions and options. Requires EXE_EXERCISE_VIEW permission.
    """
    exercise = service.get_exercise_detail(current_user, exercise_id)
    # Hide soft-deleted questions (e.g. ones replaced by a re-import) so filters
    # and detail views never show stale duplicates.
    exercise.questions = sorted(
        (q for q in (exercise.questions or []) if q.status != "DELETED"), key=question_sort_key
    )
    return exercise


@router.put(
    "/{exercise_id}",
    response_model=ExerciseOut,
    dependencies=[Depends(require_perm("EXE_EXERCISE_MANAGE"))]
)
def update_exercise(
    exercise_id: UUID,
    payload: ExerciseUpdate,
    service: ExerciseService = Depends(get_exercise_service),
    current_user: User = Depends(get_current_user)
):
    """
    Update exercise title or AI metadata. Requires EXE_EXERCISE_MANAGE permission.
    """
    return service.update_exercise(current_user, exercise_id, payload)


@router.put(
    "/{exercise_id}/answer-release",
    response_model=ExerciseOut,
    dependencies=[Depends(require_perm("EXE_EXERCISE_MANAGE"))]
)
def set_exercise_answer_release(
    exercise_id: UUID,
    payload: AnswerReleaseRequest,
    service: ExerciseService = Depends(get_exercise_service),
    current_user: User = Depends(get_current_user)
):
    """
    Reveal (released=true) or hide answers of an EXAM exercise for students of all classes it was
    assigned to. Requires EXE_EXERCISE_MANAGE permission.
    """
    return service.set_answers_released(current_user, exercise_id, payload.released)

@router.delete(
    "/{exercise_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_perm("EXE_EXERCISE_MANAGE"))]
)
def delete_exercise(
    exercise_id: UUID,
    service: ExerciseService = Depends(get_exercise_service),
    current_user: User = Depends(get_current_user)
):
    """
    Soft-delete an exercise (sets status to DELETED). Requires EXE_EXERCISE_MANAGE permission.
    """
    service.delete_exercise(current_user, exercise_id)


@router.post(
    "/{exercise_id}/restore",
    response_model=ExerciseOut,
    dependencies=[Depends(require_perm("EXE_EXERCISE_MANAGE"))]
)
def restore_exercise(
    exercise_id: UUID,
    service: ExerciseService = Depends(get_exercise_service),
    current_user: User = Depends(get_current_user)
):
    """
    Restore a soft-deleted exercise back to ACTIVE status. Requires EXE_EXERCISE_MANAGE permission.
    """
    return service.restore_exercise(current_user, exercise_id)


@router.post(
    "/{exercise_id}/questions",
    response_model=QuestionOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_perm("EXE_EXERCISE_MANAGE"))]
)
def add_question(
    exercise_id: UUID,
    payload: QuestionCreate,
    service: QuestionService = Depends(get_question_service),
    current_user: User = Depends(get_current_user)
):
    """
    Add a question (with answer options) to an exercise. Requires EXE_EXERCISE_MANAGE permission.
    """
    return service.add_question(current_user, exercise_id, payload)


@router.post(
    "/{exercise_id}/questions/import",
    response_model=List[QuestionOut],
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_perm("EXE_QUESTION_IMPORT"))]
)
def import_questions(
    exercise_id: UUID,
    question_file: UploadFile = File(..., description="Docx or PDF question file"),
    answer_file: Optional[UploadFile] = File(None, description="Optional separate answer key file"),
    test_code: Optional[str] = Form(None, description="Optional target test code (e.g. 0121)"),
    exercise_service: ExerciseService = Depends(get_exercise_service),
    question_service: QuestionService = Depends(get_question_service),
    current_user: User = Depends(get_current_user),
    response: Response = None,  # injected by FastAPI (declared with default to keep signature stable)
):
    """
    Bulk import questions from docx/pdf files with optional answer key file and test code.
    When some questions fail validation they are skipped; their count is exposed via
    the X-Import-Skipped-Count response header.
    Requires EXE_QUESTION_IMPORT permission.

    This is a plain ``def`` endpoint on purpose: document parsing, AI answer
    solving and the per-question DB commits are synchronous and CPU/IO heavy.
    FastAPI runs sync endpoints in its threadpool, so they never block the event
    loop (the old ``async def`` handler did, which is why one import could stall
    every other user). IMPORT_SEMAPHORE bounds how many imports run at once.
    """
    _enforce_guest_import_limit(exercise_service.db, current_user)
    guest_job = None
    if getattr(current_user, "is_guest", False):
        # Record a BackgroundJob row so guest sync imports count toward GUEST_IMPORT_LIMIT.
        from models.models import BackgroundJob
        import uuid as _uuid
        guest_job = BackgroundJob(
            job_id=_uuid.uuid4(),
            user_id=current_user.user_id,
            kind=KIND_IMPORT,
            status="RUNNING",
            stage="SYNC_IMPORT",
            progress=0,
        )
        exercise_service.db.add(guest_job)
        exercise_service.db.commit()
    try:
        with IMPORT_SEMAPHORE:
            result = _import_questions_impl(
                exercise_id=exercise_id,
                question_file=question_file,
                answer_file=answer_file,
                test_code=test_code,
                exercise_service=exercise_service,
                question_service=question_service,
                current_user=current_user,
                response=response,
            )
        if guest_job is not None:
            guest_job.status = "SUCCEEDED"
            guest_job.progress = 100
            exercise_service.db.commit()
        return result
    except Exception:
        if guest_job is not None:
            try:
                guest_job.status = "FAILED"
                exercise_service.db.commit()
            except Exception:
                exercise_service.db.rollback()
        raise


def _import_questions_impl(
    exercise_id: UUID,
    question_file: UploadFile,
    answer_file: Optional[UploadFile],
    test_code: Optional[str],
    exercise_service: ExerciseService,
    question_service: QuestionService,
    current_user: User,
    response: Optional[Response],
):
    """Heavy import body; the public endpoint holds IMPORT_SEMAPHORE while calling it."""
    # 1. Verify write access to exercise (404 invisible, 403 not owner)
    exercise_service.get_exercise_for_write(current_user, exercise_id)

    # 2. Validate question file
    q_filename = question_file.filename or ""
    if not (q_filename.lower().endswith(".docx") or q_filename.lower().endswith(".pdf")):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={
                "code": "ERR-EXE-IMPORT_FILE_TYPE_UNSUPPORTED",
                "message": "Only .docx and .pdf files are supported for import."
            }
        )

    q_bytes = question_file.file.read()
    # 15MB cap keeps the vision OCR provider stable (page rendering + token budget per chunk)
    if len(q_bytes) > 15 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={
                "code": "ERR-EXE-IMPORT_FILE_TOO_LARGE",
                "message": "Question file size exceeds 15MB limit. Please compress or split the file."
            }
        )

    _enforce_import_page_cap(q_filename, q_bytes)

    # Reject a question file this user already imported into another of their exercises (SHA-256 of the raw bytes).
    # Scoped per owner: different accounts may import the same file.
    q_hash = hashlib.sha256(q_bytes).hexdigest()
    # ponytail: Python-side scan of ai_metadata; add an indexed column when exercises exceed ~10k rows
    for other_id, other_meta in (
        exercise_service.db.query(Exercise.exercise_id, Exercise.ai_metadata)
        .filter(Exercise.status != "DELETED", Exercise.exercise_id != exercise_id,
                Exercise.created_by == current_user.user_id)
        .all()
    ):
        if isinstance(other_meta, dict) and other_meta.get("source_file_hash") == q_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "ERR-EXE-IMPORT_DUPLICATE_FILE",
                    "message": "This file has already been imported into another exercise.",
                },
            )

    ans_bytes = None
    ans_filename = None
    if answer_file:
        ans_filename = answer_file.filename or ""
        if not (ans_filename.lower().endswith(".docx") or ans_filename.lower().endswith(".pdf")):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail={
                    "code": "ERR-EXE-IMPORT_FILE_TYPE_UNSUPPORTED",
                    "message": "Answer file must be .docx or .pdf."
                }
            )
        ans_bytes = answer_file.file.read()
        if len(ans_bytes) > 15 * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail={
                    "code": "ERR-EXE-IMPORT_FILE_TOO_LARGE",
                    "message": "Answer file size exceeds 15MB limit."
                }
            )

    # 3. Call ImportParserService
    parse_result = ImportParserService.parse_document(
        file_bytes=q_bytes,
        filename=q_filename,
        answer_file_bytes=ans_bytes,
        answer_filename=ans_filename,
        test_code=test_code
    )
    from app.modules.monitoring import business as _monitor
    _monitor.record("ocr", bool(parse_result.questions))

    if parse_result.errors and not parse_result.questions:
        err_details = [
            {"question_number": err.question_number, "message": err.message}
            for err in parse_result.errors
        ]
        first_msgs = " | ".join(err["message"] for err in err_details[:3])
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "ERR-EXE-IMPORT_INVALID_QUESTION",
                "message": f"Import failed due to validation errors. {first_msgs}",
                "errors": err_details
            }
        )

    for err in parse_result.errors:
        logger.warning("Import parser warning: question=%s message=%s", err.question_number, err.message)

    # 3b. Solve unkeyed MC/TF questions with AI (never fails the import)
    try:
        AnswerSolverService.solve_questions(parse_result.questions)
    except Exception:
        logger.warning("Answer solver failed; questions left unanswered", exc_info=True)

    # 4. Group parsed questions by exam label: one file may contain multiple đề,
    #    each đề becomes its own exercise record.
    groups: List[Tuple[Optional[str], List]] = []
    for parsed_q in parse_result.questions:
        label = getattr(parsed_q, "exam_label", None)
        for g_label, g_list in groups:
            if g_label == label:
                g_list.append(parsed_q)
                break
        else:
            groups.append((label, [parsed_q]))

    # Lock the job row only now: holding it through OCR/solving blocks heartbeat updates.
    from app.core.background_jobs import hold_ownership
    hold_ownership(exercise_service.db)
    base_exercise = exercise_service.get_exercise_for_write(current_user, exercise_id)
    if base_exercise is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ERR-EXE-EXERCISE_NOT_FOUND", "message": "Exercise not found."},
        )
    base_exercise.ai_metadata = {**(base_exercise.ai_metadata or {}), "source_file_hash": q_hash}
    exercise_service.db.commit()
    multiple_exams = len(groups) > 1
    # Strip a previously appended exam suffix so re-importing does not stack
    # suffixes ("X - ĐỀ SỐ 1 - ĐỀ SỐ 1")
    base_title = re.sub(
        r"\s*-\s*(?:ĐỀ\s*SỐ|MÃ\s*ĐỀ|ĐỀ)\s*[\w]+\s*$",
        "",
        base_exercise.title or "",
        flags=re.IGNORECASE,
    )

    created_questions = []
    import_warnings: List[dict] = []
    for g_idx, (label, group_questions) in enumerate(groups):
        # 4a. Resolve the target exercise record for this exam (đề)
        target_exercise_id = exercise_id
        if multiple_exams:
            suffix = label or f"Đề {g_idx + 1}"
            new_title = f"{base_title} - {suffix}"
            if g_idx == 0:
                exercise_service.update_exercise(current_user, exercise_id, ExerciseUpdate(title=new_title))
            else:
                # Reuse only siblings created by an earlier import of this same base
                # exercise; a same-titled unrelated exercise must never be overwritten.
                existing_ex = next(
                    (
                        ex for ex in exercise_service.db.query(Exercise).filter(
                            Exercise.created_by == current_user.user_id,
                            Exercise.title == new_title,
                            Exercise.status != "DELETED",
                        )
                        if (ex.ai_metadata or {}).get("import_source_exercise_id") == str(exercise_id)
                    ),
                    None,
                )
                if existing_ex is not None:
                    target_exercise_id = existing_ex.exercise_id
                else:
                    new_ex = exercise_service.create_exercise(
                        current_user,
                        ExerciseCreate(
                            title=new_title,
                            subject_id=base_exercise.subject_id,
                            ai_metadata={k: v for k, v in (base_exercise.ai_metadata or {}).items() if k != "source_file_hash"}
                            | {"import_source_exercise_id": str(exercise_id)},
                        ),
                    )
                    target_exercise_id = new_ex.exercise_id

        # 4b. Clear old questions of the target exercise before re-importing
        existing_exercise = exercise_service.get_exercise_for_write(current_user, target_exercise_id)
        if existing_exercise and existing_exercise.questions:
            for old_q in existing_exercise.questions:
                old_q.status = "DELETED"
            question_service.db.commit()

        # 4c. Sort questions strictly by Part and question_number before inserting into database
        # Layout-resolved groups already are in document order; others fall back to part sort.
        if all(getattr(q, "doc_ordered", False) for q in group_questions):
            sorted_questions = list(group_questions)
        else:
            sorted_questions = sorted(
                group_questions,
                key=lambda q: (
                    1 if q.part == "Part1" else 2 if q.part == "Part2" else 3 if q.part == "Part3" else 4,
                    q.question_number or 0
                )
            )

        for idx, parsed_q in enumerate(sorted_questions, start=1):
            options_create = [
                AnswerOptionCreate(
                    content=opt.content,
                    is_correct=opt.is_correct,
                    display_order=opt.display_order
                )
                for opt in parsed_q.answer_options
            ]
            # OCR/answer-key parsing can mark more than one option as correct for a
            # MultipleChoice question. QuestionCreate requires exactly 1, otherwise it
            # raises ValidationError -> unhandled 500. Normalize here: keep the first
            # correct option (by display order) and flag the question for review.
            if parsed_q.question_type == QuestionTypeEnum.MultipleChoice and options_create:
                correct_idx = [i for i, o in enumerate(options_create) if o.is_correct]
                if len(correct_idx) > 1:
                    keep = min(correct_idx, key=lambda i: (options_create[i].display_order, i))
                    for i in correct_idx:
                        if i != keep:
                            options_create[i].is_correct = False
                    parsed_q.needs_review = True
            # No answer key in the source: keep the question but flag it for teacher review.
            if (parsed_q.question_type == QuestionTypeEnum.MultipleChoice and options_create
                    and not any(o.is_correct for o in options_create)):
                parsed_q.needs_review = True
            try:
                payload = QuestionCreate.model_validate(dict(
                    content=parsed_q.content,
                    content_markdown=parsed_q.content_markdown,
                    content_latex=parsed_q.content_latex,
                    segments=parsed_q.segments,
                    confidence_score=parsed_q.confidence_score,
                    needs_review=parsed_q.needs_review,
                    question_type=parsed_q.question_type,
                    difficulty=parsed_q.difficulty,
                    correct_answer=parsed_q.correct_answer,
                    display_order=idx,
                    image_url=parsed_q.image_url,
                    image_metadata=parsed_q.image_metadata,
                    answer_options=options_create if options_create else None
                ), context={"allow_no_correct": True})
            except ValidationError as exc:
                # Skip only this question instead of failing the whole import; the
                # remaining valid questions are still created.
                warn_msg = exc.errors()[0].get("msg", "invalid question data") if exc.errors() else "invalid question data"
                logger.warning(
                    "Import skipped question number=%s part=%s type=%s options=%d reason=%s",
                    parsed_q.question_number, parsed_q.part, parsed_q.question_type,
                    len(options_create), warn_msg,
                )
                import_warnings.append({
                    "question_number": parsed_q.question_number,
                    "message": warn_msg,
                })
                continue
            created_q = question_service.add_question(current_user, target_exercise_id, payload)
            created_questions.append(created_q)

    if not created_questions and import_warnings:
        err_details = [
            {"question_number": w["question_number"], "message": w["message"]}
            for w in import_warnings
        ]
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "ERR-EXE-IMPORT_INVALID_QUESTION",
                "message": f"Import failed due to validation errors. {import_warnings[0]['message']}",
                "errors": err_details,
            },
        )

    # Surface parser-level failures (e.g. OCR chunks that failed) alongside skipped questions
    import_warnings += [
        {"question_number": err.question_number, "message": err.message}
        for err in parse_result.errors
    ]
    if response is not None and import_warnings:
        response.headers["X-Import-Skipped-Count"] = str(len(import_warnings))
        # Starlette encodes HTTP headers as latin-1; ensure_ascii=True prevents UnicodeEncodeError on Vietnamese text.
        response.headers["X-Import-Skipped"] = json.dumps(import_warnings, ensure_ascii=True)

    return created_questions


@router.post(
    "/{exercise_id}/questions/import/jobs",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_perm("EXE_QUESTION_IMPORT"))]
)
def start_import_questions_job(
    exercise_id: UUID,
    question_file: UploadFile = File(..., description="Docx or PDF question file"),
    answer_file: Optional[UploadFile] = File(None, description="Optional separate answer key file"),
    test_code: Optional[str] = Form(None, description="Optional target test code (e.g. 0121)"),
    exercise_service: ExerciseService = Depends(get_exercise_service),
    current_user: User = Depends(get_current_user),
):
    """
    Background variant of the import (OCR + AI solving can exceed the proxy timeout).
    Poll GET /questions/import/jobs/{job_id}; result is {questions, skipped_count, skipped}.
    """
    exercise_service.get_exercise_for_write(current_user, exercise_id)  # fail fast: 404 / 403

    q_bytes_len = question_file.file.seek(0, 2)
    question_file.file.seek(0)
    if q_bytes_len > 15 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={"code": "ERR-EXE-IMPORT_FILE_TOO_LARGE",
                    "message": "Question file size exceeds 15MB limit. Please compress or split the file."})
    if answer_file is not None:
        a_len = answer_file.file.seek(0, 2)
        answer_file.file.seek(0)
        if a_len > 15 * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail={"code": "ERR-EXE-IMPORT_FILE_TOO_LARGE",
                        "message": "Answer file size exceeds 15MB limit. Please compress or split the file."})
    _enforce_guest_import_limit(exercise_service.db, current_user)
    _enforce_import_page_cap(question_file.filename, question_file.file.read())
    question_file.file.seek(0)
    if answer_file is not None:
        _enforce_import_page_cap(answer_file.filename, answer_file.file.read())
        answer_file.file.seek(0)
    job = enqueue(exercise_service.db, current_user.user_id, KIND_IMPORT, {
        "exercise_id": str(exercise_id), "test_code": test_code,
        "question_file": encode_upload(question_file), "answer_file": encode_upload(answer_file)})
    return to_public(exercise_service.db, job)

@router.get(
    "/{exercise_id}/questions/import/jobs/{job_id}",
    dependencies=[Depends(require_perm("EXE_QUESTION_IMPORT"))]
)
def get_import_questions_job(exercise_id: UUID, job_id: str, db: Session = Depends(get_db),
                             current_user: User = Depends(get_current_user)):
    """Job state: running | done (with result) | error (with http_status and detail)."""
    job = get_job(db, job_id, current_user.user_id, kind=KIND_IMPORT,
                  payload_match={"exercise_id": str(exercise_id)})
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "ERR-EXE-AI_JOB_NOT_FOUND", "message": "Job not found."}
        )
    return job

@router.get(
    "/{exercise_id}/export/pdf",
    dependencies=[Depends(require_perm("EXE_EXERCISE_VIEW"))]
)
def export_exercise_pdf(
    exercise_id: UUID,
    exercise_service: ExerciseService = Depends(get_exercise_service),
    current_user: User = Depends(get_current_user)
):
    """
    Export an exercise and its questions to formatted PDF document.
    Requires EXE_EXERCISE_VIEW permission.
    """
    exercise = exercise_service.get_exercise_detail(current_user, exercise_id)

    # PDF generation is CPU/memory heavy (reportlab + embedded images). Cap the
    # number of concurrent exports per process; wait up to 30s for a slot, then
    # fail fast with a stable error code instead of queueing forever / OOMing.
    acquired = PDF_EXPORT_SEMAPHORE.acquire(timeout=PDF_EXPORT_ACQUIRE_TIMEOUT_SECONDS)
    if not acquired:
        logger.warning(
            "PDF export busy: exercise=%s user=%s (waited %ss)",
            exercise_id, current_user.user_id, PDF_EXPORT_ACQUIRE_TIMEOUT_SECONDS,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "ERR-EXE-PDF_BUSY",
                "message": "PDF export is busy. Please retry in a few seconds.",
            },
        )
    try:
        pdf_bytes = PdfExportService.generate_exercise_pdf(exercise)
    finally:
        PDF_EXPORT_SEMAPHORE.release()
    filename = f"exercise_{exercise_id}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

