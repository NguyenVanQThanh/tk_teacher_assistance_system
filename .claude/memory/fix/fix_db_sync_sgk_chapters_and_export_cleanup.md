File Name: fix_db_sync_sgk_chapters_and_export_cleanup.md
Created At: 2026-12-15
Created By: Tam Khang
Updated At: 2026-12-15
Updated By: Tam Khang

### Summary
Removed deprecated gradebook/report export buttons from teacher UI, eliminated remaining hardcoded mock data across teacher and student analytics/dashboard views to synchronize directly with PostgreSQL, soft-deleted broken exercise records, upgraded SGK textbook chapter & lesson backfilling across all 41 textbooks (grades 10-12), and added the same SGK chapter/lesson selector with internal dialog scrolling to the teacher AI exercise creation modal.

### Feature Specifications
- **Teacher UI Export Cleanup**:
  - Removed `Export gradebook` from `TeacherClassDetailPage.jsx`.
  - Removed `Export CSV (all subjects)` from `StudentDetailModal.jsx` (retained `Xuất bảng điểm`).
  - Removed `Xuất CSV` and `Xuất PDF` from `TeacherGradingPage.jsx`.
- **Teacher Student Analytics DB Sync**:
  - Added RBAC-scoped `GET /api/v1/students/{student_id}/analytics` returning real classroom vs. personal AI self-practice assignments, attempt histories, per-subject averages, and 3-level cognitive scores (`NhanBiet`, `ThongHieu`, `VanDung`) computed from `detailed_results` and `questions.difficulty`.
  - Removed all mock data in `StudentDetailModal.jsx` and `TeacherHomeroomPage.jsx`.
- **Student Dashboard & Exercise Library DB Sync**:
  - Removed all hardcoded fallback metrics, radar scores, qualitative feedback, and weekly schedule in `student_dashboard.py` and `StudentDashboard.jsx`.
  - Split classroom vs. AI self-practice completion counts and radar competencies.
  - Stopped merging stale `localStorage` (`tk_student_ai_exercises`) items and ensured `StudentExercisesPage.jsx` and `StudentSubjectRadarDetailCard.jsx` always refresh from the backend on mount.
  - Soft-deleted (`status = 'DELETED'`) broken/stale exercise bank records in PostgreSQL.
- **SGK Textbook Chapters & Teacher AI Modal**:
  - Upgraded `backfill_sgk_chapters.py` to join multi-line chapter/lesson headings, extract canonical titles from TOC pages (`MỤC LỤC` / `CONTENTS`), strip TOC/body noise (`Pages ...`, `p. ...`, objectives), prevent lesson leakage across chapter boundaries, and populate both `chunks.chuong` and `chunks.bai`.
  - Updated `backend/docker/load_sgk.sh` to automatically invoke `backfill_sgk_chapters` after restoring `vectors.dump`.
  - Added `GET /api/v1/ai-exercises/teacher/chapters` (`EXE_EXERCISE_MANAGE`) and optional `chapters` RAG filtering in `AiExerciseGenerateRequest` / `RagContextService`.
  - Added the SGK chapter & lesson checklist (grades 10-12) to `CreateExerciseModal.jsx` and fixed modal overflow/scrolling in `CreateExerciseModal.css` with background scroll lock.

### Bug & Feature Context
- Teacher student analytics modal (`StudentDetailModal.jsx`) and homeroom table (`TeacherHomeroomPage.jsx`) displayed hardcoded mock radar scores, assignment counts (`42/48`, `36`, `18/20`, `14`), AI assignment rows, and subject gradebook rows instead of live DB records.
- Student dashboard and exercises pages displayed hardcoded mock data (`Thầy Long`, `Cô Trang`, fake radar scores) and stale `localStorage`/`sessionStorage` entries that failed to sync after DB changes.
- After restoring `vectors.dump`, `chunks.chuong` was mostly `NULL` (122/15,364 rows), causing the SGK chapter picker to appear empty; initial single-line backfill missed wrapped chapter titles and lesson titles (`chunks.bai`) and included TOC noise on some English/Geography/Tech books.
- Teacher AI creation modal lacked an SGK chapter selector matching the student modal and overflowed vertically without internal scrolling.

### Solution & Technical Details
- **Backend files modified**:
  - `backend/app/modules/exercise/schemas.py`
  - `backend/app/modules/exercise/services/attempt_service.py`
  - `backend/app/modules/exercise/routers/attempts.py`
  - `backend/app/modules/exercise/routers/student_dashboard.py`
  - `backend/app/modules/exercise/routers/ai_generation.py`
  - `backend/app/modules/exercise/services/ai_exercise_service.py`
  - `backend/app/modules/exercise/services/rag_context_service.py`
  - `backend/app/scripts/backfill_sgk_chapters.py`
  - `backend/docker/load_sgk.sh`
- **Frontend files modified**:
  - `frontend/src/services/api.js`
  - `frontend/src/pages/teacher/TeacherClassDetailPage.jsx`
  - `frontend/src/pages/teacher/TeacherGradingPage.jsx`
  - `frontend/src/pages/teacher/TeacherHomeroomPage.jsx`
  - `frontend/src/components/teacher/StudentDetailModal.jsx`
  - `frontend/src/pages/student/StudentDashboard.jsx`
  - `frontend/src/pages/student/StudentExercisesPage.jsx`
  - `frontend/src/components/student/StudentRadarCard.jsx`
  - `frontend/src/components/student/StudentScheduleDetailCard.jsx`
  - `frontend/src/components/student/StudentSubjectRadarDetailCard.jsx`
  - `frontend/src/components/exercises/CreateExerciseModal.jsx`
  - `frontend/src/components/exercises/CreateExerciseModal.css`
