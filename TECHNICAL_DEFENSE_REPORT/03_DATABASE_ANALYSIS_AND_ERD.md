# 03. PHÂN TÍCH CƠ SỞ DỮ LIỆU (DATABASE ANALYSIS & ERD)

> Dữ liệu trong báo cáo này được kiểm chứng trực tiếp từ `backend/models/models.py`, `backend/models/base.py`, `backend/app/core/database.py` và 28 tệp migration trong `backend/alembic/versions/`.

---

## 1. Cấu hình và Nguyên tắc thiết kế cơ sở dữ liệu

- **Hệ quản trị:** PostgreSQL 16 (`pgvector/pgvector:pg16`), cài sẵn 2 extension trong `postgres-init/01_extensions.sql`: `vector` (lưu/tìm kiếm vector) và `unaccent` (tìm kiếm tiếng Việt không dấu).
- **Khóa chính (Primary Key):** Phần lớn bảng dùng **UUID** (`UUID(as_uuid=True)`, sinh bằng `uuid.uuid4`), ngoại trừ các bảng quan hệ nhiều-nhiều dùng khóa chính tổ hợp (Composite PK) và 2 bảng SGK (`sgk_docs`, `chunks`) dùng khóa `Text`.
- **Chính sách Xóa mềm (Soft Delete Policy):** Hầu hết thực thể nghiệp vụ có cột `status` (mặc định `'ACTIVE'`, khi xóa chuyển sang `'DELETED'`) thay vì `DELETE FROM`. Ngoại lệ có chủ đích:
  - Bảng kỹ thuật `api_request_metrics` được xóa cứng định kỳ sau 7 ngày (`purge_old_metrics()`, `main.py:181-194`) để tránh phình ổ đĩa.
  - Bảng danh mục cố định `roles`, `permissions`, `role_permissions`, `user_permissions`, `chunks` (SGK chỉ đọc) và bảng con `answer_options` (đi theo trạng thái xóa mềm của `questions`).
- **Tối ưu hiệu năng & Đồng thời:** Migration `f4b8c2d6e9a1` và `a1c3e5f7b9d2` bổ sung nhiều chỉ mục phức hợp (Composite Index) như `ix_attempts_student_assignment_finished`, `ix_student_class_student_class_status`, cùng chỉ mục **HNSW** (`m=16, ef_construction=64`, `vector_cosine_ops`) và **GIN** (`tsvector`) cho RAG.

---

## 2. Danh mục đầy đủ 24 bảng trong cơ sở dữ liệu

### Nhóm A: Người dùng & Phân quyền (RBAC — 5 bảng)

| Bảng | Model (`models.py`) | Primary Key | Foreign Keys | Trường quan trọng & Ràng buộc | Soft Delete |
|---|---|---|---|---|---|
| `roles` | `Role` (:298) | `role_id` (UUID) | — | `name` (UNIQUE, NN: `Admin`, `Teacher`, `HomeroomTeacher`, `Student`), `description` | Không |
| `users` | `User` (:23) | `user_id` (UUID) | `role_id -> roles.role_id` (NN) | `phone` (UNIQUE, NN, index), `email` (UNIQUE), `password_hash` (NN), `full_name` (NN), `birthday` (Date). **Listener ORM `check_user_age_by_role`** (:335): Student $\ge 16$ tuổi, Teacher $\ge 22$ tuổi | `status` (`'ACTIVE'`) |
| `permissions` | `Permission` (:38) | `permission_id` (UUID) | — | `permission_code` (UNIQUE, NN), `name`, `module`, `http_method`, `url_pattern` | Không |
| `role_permissions` | `RolePermission` (:52) | `(role_id, permission_id)` | `role_id -> roles` (CASCADE), `permission_id -> permissions` (CASCADE) | Gán quyền mặc định cho từng vai trò | Không |
| `user_permissions` | `UserPermission` (:64) | `(user_id, permission_id)` | `user_id -> users` (CASCADE), `permission_id -> permissions` (CASCADE) | `effect` (`CheckConstraint`: `'allow'` hoặc `'deny'`) — ghi đè quyền riêng từng người | Không |

### Nhóm B: Tổ chức học thuật (Academic — 4 bảng)

| Bảng | Model (`models.py`) | Primary Key | Foreign Keys | Trường quan trọng & Ràng buộc | Soft Delete |
|---|---|---|---|---|---|
| `subjects` | `Subject` (:83) | `subject_id` (UUID) | `head_teacher_id -> users.user_id` (SET NULL) | `subject_name` (UNIQUE, NN), `description`. Tổ trưởng chuyên môn (`head_teacher_id`) chia sẻ tài nguyên trong tổ | `status` (`'ACTIVE'`) |
| `classes` | `Class` (:96) | `class_id` (UUID) | `homeroom_teacher_id -> users.user_id` (SET NULL) | `class_name` (UNIQUE, NN), `academic_year` (VD: `"2025-2026"`) | `status` (`'ACTIVE'`) |
| `student_class` | `StudentClass` (:108) | `(student_id, class_id)` | `student_id -> users` (CASCADE), `class_id -> classes` (CASCADE) | `student_code` (UNIQUE). Liên kết N-N học sinh vào lớp | `status` (`'ACTIVE'`) |
| `teacher_subjects` | `TeacherSubject` (:128) | `(teacher_id, class_id, subject_id)` | `teacher_id -> users`, `class_id -> classes`, `subject_id -> subjects` (đều CASCADE) | Phân công giáo viên bộ môn dạy lớp nào, môn nào | `status` (`'ACTIVE'`) |

### Nhóm C: Kho tài liệu & Cơ sở dữ liệu Vector RAG (4 bảng)

| Bảng | Model (`models.py`) | Primary Key | Foreign Keys | Trường quan trọng & Ràng buộc | Soft Delete |
|---|---|---|---|---|---|
| `documents` | `Document` (:145) | `document_id` (UUID) | `uploaded_by -> users` (CASCADE), `subject_id -> subjects` (SET NULL) | `title`, `file_url`, `file_type`, `file_size`, `file_hash` (SHA-256 index), `grade`, `document_type`, `ingest_status` (`PENDING`/`PROCESSING`/`DONE`/`FAILED`), `ingest_error` | `status` (`'Uploaded'` / `'DELETED'`) |
| `document_chunks` | `DocumentChunk` (:194) | `chunk_id` (UUID) | `document_id -> documents.document_id` (NN) | `page`, `modality` (`text`/`table`/`image`), `content`, `embedding` **`Vector(1024)`** (HNSW), `meta` (`JSONB`), `tsv` **`TSVECTOR`** (GIN) | `status` (`'ACTIVE'`) |
| `sgk_docs` | `SgkDoc` (:184) | `doc_id` (Text) | — | `grade` (10–12), `subject_key`, `title` (đã nạp sẵn 41 đầu SGK) | `status` (`'ACTIVE'`) |
| `chunks` | `SgkChunk` (:167) | `id` (Text) | Logic `doc_id` tới `sgk_docs` | `doc_id`, `page`, `chuong`, `bai`, `modality`, `content`, `embedding` **`Vector(1024)`** (HNSW), `meta` (`JSONB`), `tsv` **`TSVECTOR`** (GIN) | Không (chỉ đọc) |

### Nhóm D: Bài tập, Câu hỏi, Giao bài & Bài làm học sinh (5 bảng)

| Bảng | Model (`models.py`) | Primary Key | Foreign Keys | Trường quan trọng & Ràng buộc | Soft Delete |
|---|---|---|---|---|---|
| `exercises` | `Exercise` (:210) | `exercise_id` (UUID) | `subject_id -> subjects` (CASCADE), `created_by -> users` (CASCADE) | `title`, `total_questions`, `exercise_kind` (`PRACTICE`/`EXAM`), `ai_metadata` (`JSON` chứa nguồn RAG, `duration_minutes`, `max_attempts`, `source_file_hash`) | `status` (`'ACTIVE'`) |
| `questions` | `Question` (:234) | `question_id` (UUID) | `exercise_id -> exercises` (CASCADE), `document_id -> documents` (SET NULL) | `content`, `content_markdown`, `content_latex`, `segments` (`JSON`: ý Đúng/Sai a-d hoặc đoạn văn/ảnh/bảng), `question_type` (`MultipleChoice`/`TrueFalse`/`ShortAnswer`/`Other`), `difficulty` (`NhanBiet`/`ThongHieu`/`VanDung`/`VanDungCao`), `correct_answer`, `explanation`, `confidence_score`, `needs_review`, `image_url`, `is_ai_generated` | `status` (`'ACTIVE'`) |
| `answer_options` | `AnswerOption` (:262) | `option_id` (UUID) | `question_id -> questions` (CASCADE) | `content`, `is_correct` (Bool), `display_order` | Theo bảng cha `questions` |
| `class_assignments` | `ClassAssignment` (:274) | `assignment_id` (UUID) | `class_id -> classes`, `exercise_id -> exercises`, `assigned_by -> users` (CASCADE), `owner_student_id -> users` (SET NULL) | `assigned_at`, `due_at` (NN), `updated_at`, `answers_released_at` (thời điểm GV mở đáp án cho bài `EXAM`). `owner_student_id != NULL` biểu thị bài tập AI cá nhân của học sinh | `status` (`'ACTIVE'`) |
| `student_exercise_attempts` | `StudentExerciseAttempt` (:308) | `attempt_id` (UUID) | `student_id -> users`, `assignment_id -> class_assignments` (CASCADE) | `start_time`, `end_time`, `total_time_seconds`, `score` (`Numeric(5,2)`), `detailed_results` (`JSON`: `shuffle_seed`, kết quả từng câu, điểm chấm tay, `teacher_feedback`), `is_finished` (Bool) | `status` (`'ACTIVE'`) |

### Nhóm E: Vận hành, Quản trị, Thông báo & Giám sát (6 bảng)

| Bảng | Model (`models.py`) | Primary Key | Foreign Keys | Trường quan trọng & Ràng buộc | Soft Delete |
|---|---|---|---|---|---|
| `notifications` | `Notification` (:462) | `notification_id` (UUID) | `user_id -> users` (NN) | `type`, `title`, `body`, `link`, `is_read`, `read_at`. Check `status IN ('ACTIVE','DELETED')` | `status` (`'ACTIVE'`) |
| `schedule_notes` | `ScheduleNote` (:417) | `note_id` (UUID) | `user_id -> users` (CASCADE) | `content`, `note_date` (Date) — ghi chú lịch giảng dạy cá nhân | `status` (`'ACTIVE'`) |
| `approval_requests` | `ApprovalRequest` (:366) | `request_id` (UUID) | `reviewed_by -> users` (SET NULL) | `requester_name`, `type`, `status` (`pending`/`approved`/`rejected`/`processed`/`DELETED`), `review_note` | `status` |
| `support_tickets` | `SupportTicket` (:386) | `ticket_id` (UUID) | — | `phone`, `request_type` (`forgot_password`/`new_account`), `message` | `status` (`'PENDING'`/`'DELETED'`) |
| `audit_logs` | `AuditLog` (:404) | `log_id` (UUID) | — | `title`, `description`, `actor_name`, `ip_address`, `severity` | `status` (`'ACTIVE'`) |
| `api_request_metrics` | `ApiRequestMetric` (:431) | `metric_id` (UUID) | — | `request_id`, `method`, `route`, `status_code`, `duration_ms`, `user_ref`/`ip_ref` (SHA256-12), `is_error`, `created_at` | Không (tự xóa sau 7 ngày) |

---

## 3. Sơ đồ thực thể quan hệ (Database ERD — Mermaid)

```mermaid
erDiagram
    ROLES ||--o{ USERS : "has"
    ROLES ||--o{ ROLE_PERMISSIONS : "maps"
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : "assigned_to"
    USERS ||--o{ USER_PERMISSIONS : "overrides"
    PERMISSIONS ||--o{ USER_PERMISSIONS : "overridden_for"

    USERS ||--o{ SUBJECTS : "head_teacher_of"
    USERS ||--o{ CLASSES : "homeroom_of"
    USERS ||--o{ STUDENT_CLASS : "enrolls_in"
    CLASSES ||--o{ STUDENT_CLASS : "contains"
    USERS ||--o{ TEACHER_SUBJECTS : "teaches"
    CLASSES ||--o{ TEACHER_SUBJECTS : "assigned_to"
    SUBJECTS ||--o{ TEACHER_SUBJECTS : "taught_in"

    USERS ||--o{ DOCUMENTS : "uploads"
    SUBJECTS ||--o{ DOCUMENTS : "categorizes"
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : "chunked_into_vector"
    SGK_DOCS ||--o{ CHUNKS : "logical_doc_id"

    SUBJECTS ||--o{ EXERCISES : "belongs_to"
    USERS ||--o{ EXERCISES : "creates"
    EXERCISES ||--o{ QUESTIONS : "contains"
    DOCUMENTS ||--o{ QUESTIONS : "source_of"
    QUESTIONS ||--o{ ANSWER_OPTIONS : "has_options"

    CLASSES ||--o{ CLASS_ASSIGNMENTS : "receives"
    EXERCISES ||--o{ CLASS_ASSIGNMENTS : "assigned_as"
    USERS ||--o{ CLASS_ASSIGNMENTS : "assigned_by"
    USERS ||--o{ CLASS_ASSIGNMENTS : "owner_student_personal_ai"

    CLASS_ASSIGNMENTS ||--o{ STUDENT_EXERCISE_ATTEMPTS : "attempted_in"
    USERS ||--o{ STUDENT_EXERCISE_ATTEMPTS : "submitted_by"

    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ SCHEDULE_NOTES : "writes"
    USERS ||--o{ APPROVAL_REQUESTS : "reviews"

    USERS {
        uuid user_id PK
        uuid role_id FK
        string phone UK
        string email UK
        string password_hash
        string full_name
        string status
    }
    EXERCISES {
        uuid exercise_id PK
        uuid subject_id FK
        uuid created_by FK
        string title
        string exercise_kind
        json ai_metadata
        string status
    }
    QUESTIONS {
        uuid question_id PK
        uuid exercise_id FK
        string question_type
        string difficulty
        text content
        json segments
        text correct_answer
        bool is_ai_generated
        string status
    }
    CLASS_ASSIGNMENTS {
        uuid assignment_id PK
        uuid class_id FK
        uuid exercise_id FK
        uuid assigned_by FK
        uuid owner_student_id FK
        timestamptz due_at
        timestamptz answers_released_at
        string status
    }
    STUDENT_EXERCISE_ATTEMPTS {
        uuid attempt_id PK
        uuid student_id FK
        uuid assignment_id FK
        numeric score
        json detailed_results
        bool is_finished
        string status
    }
    DOCUMENT_CHUNKS {
        uuid chunk_id PK
        uuid document_id FK
        text content
        vector embedding_1024
        tsvector tsv
        string status
    }
```

---

## 4. Ví dụ thực tế: Dữ liệu được tạo và liên kết khi Giáo viên giao bài tập cho lớp

Giả sử **Cô Lan** (Giáo viên môn Toán) giao bài tập *"Đề ôn tập Hàm số 12"* cho lớp **12A1** (có 40 học sinh), thời lượng 45 phút, tối đa 2 lần làm, hạn nộp 22:00 ngày mai.

Khi Cô Lan bấm **Giao bài**, Frontend gọi `POST /api/v1/classes/{class_id}/assignments` (`assignments.py:54-69`) -> `AssignmentService.create_assignment()` (`assignment_service.py:156-264`). Trong **một giao dịch (Transaction) nguyên tử duy nhất**, hệ thống thực hiện:

1. **Kiểm tra hợp lệ (Đọc 4 bảng):**
   - Đọc `classes`: xác nhận lớp `12A1` tồn tại và `status != 'DELETED'`.
   - Đọc `exercises`: xác nhận bài tập tồn tại và Cô Lan có quyền truy cập (là tác giả hoặc được Tổ trưởng chuyên môn chia sẻ qua `subjects.head_teacher_id`).
   - Đọc `teacher_subjects` / `classes.homeroom_teacher_id`: xác nhận Cô Lan thực sự dạy môn Toán của lớp `12A1` (hoặc là GVCN lớp `12A1`).
   - Đọc `class_assignments`: kiểm tra lớp `12A1` chưa từng được giao chính bài tập này (`409 ERR-EXE-DUPLICATE_ASSIGNMENT`).
2. **Cập nhật bảng `exercises` (nếu có chỉnh thời lượng/số lần làm):**
   - Ghi đè `duration_minutes = 45` và `max_attempts = 2` vào cột JSON `exercises.ai_metadata` (`assignment_service.py:240-248`).
   - *(Điểm cần lưu ý khi phản biện: thiết kế này khiến nếu giao cùng bài tập cho lớp 12A2 với thời lượng 60 phút, giá trị trên `exercises.ai_metadata` sẽ bị ghi đè chung cho cả hai lớp).*
3. **Tạo 1 bản ghi trong bảng `class_assignments`:**
   - `assignment_id`: UUID mới.
   - `class_id`: UUID lớp `12A1`.
   - `exercise_id`: UUID bài *"Đề ôn tập Hàm số 12"*.
   - `assigned_by`: UUID Cô Lan.
   - `due_at`: 22:00 ngày mai.
   - `owner_student_id`: `NULL` (vì giao chung cả lớp, không phải bài AI cá nhân).
   - `answers_released_at`: `NULL` (nếu là bài `EXAM`, học sinh chưa xem được đáp án cho đến khi Cô Lan bấm mở đáp án).
   - `status`: `'ACTIVE'`.
4. **Tạo 40 bản ghi trong bảng `notifications` (trong `SAVEPOINT`):**
   - Truy vấn `student_class` lấy toàn bộ 40 `student_id` đang `ACTIVE` của lớp `12A1`.
   - Chèn 40 dòng vào `notifications` (`type='ASSIGNMENT_CREATED'`, `title='Bài tập mới'`, `link='/student/exercises'`, `is_read=False`).
5. **Commit nguyên tử (`db.commit()`):**
   - Toàn bộ 1 dòng `class_assignments`, cập nhật `exercises.ai_metadata` và 40 dòng `notifications` được lưu đồng thời.
   - **Lưu ý quan trọng:** Lúc giao bài, hệ thống **CHƯA tạo** bản ghi nào trong `student_exercise_attempts`. Bảng `student_exercise_attempts` chỉ được tạo lười (lazy creation) khi từng học sinh bấm nút **"Bắt đầu làm bài"** (`POST /api/v1/assignments/{assignment_id}/attempts`).
