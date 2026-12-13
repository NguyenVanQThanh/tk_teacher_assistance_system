# 07. BẢO MẬT, KIỂM THỬ, ĐÁNH GIÁ CHẤT LƯỢNG & HẠN CHẾ

---

## 1. Kiểm toán Bảo mật (Security Audit)

### 1.1 Các cơ chế bảo mật đã triển khai tốt
- **Xác thực (Authentication — `backend/app/core/security.py`):**
  - Sử dụng **JWT (`HS256`)** qua `python-jose` (thời hạn 60 phút).
  - Tách biệt hoàn toàn **SSE Stream Ticket** (thời hạn 30 giây, claim `typ="sse"`) để không bao giờ truyền Access Token chính qua query string URL; log Uvicorn có bộ lọc `_MaskTokenQueryFilter` (`main.py:41-55`) che `?token=` và `?ticket=`.
- **Băm mật khẩu (Password Hashing):** Dùng `passlib` + `bcrypt` (có bảo vệ cắt >72 byte tương thích `bcrypt>=4.0`). Không lưu mật khẩu dạng văn bản rõ.
- **Chống dò mật khẩu (Brute-force Protection):** `rate_limit.py` khóa tài khoản theo số điện thoại 5 phút sau 5 lần đăng nhập sai trong vòng 5 phút (`429 Too Many Requests`).
- **Phân quyền (Authorization & RBAC):**
  - 3 lớp bảo vệ: (1) `require_roles(...)` theo vai trò (`Admin`, `Teacher`, `HomeroomTeacher`, `Student`); (2) `require_perm(code)` tính quyền hiệu lực `(RolePermissions | UserAllow) - UserDeny`; (3) **Row-level Data Scoping** (`academic/scoping.py`, `auth/access_policy.py`) đảm bảo giáo viên chỉ thao tác trên lớp mình dạy/chủ nhiệm, học sinh chỉ xem bài của lớp mình học hoặc bài AI cá nhân (`owner_student_id`).
- **Kiểm tra đầu vào (Input Validation) & Chống Path Traversal:**
  - Pydantic v2 kiểm tra toàn bộ schema request (VD: SĐT `^0\d{9}$`, mật khẩu 8–128 ký tự).
  - `LocalStorage._clean_key()` kiểm tra `relative_to` ngăn đọc/ghi tệp ngoài thư mục `uploads/`.
  - `sanitize_untrusted()` lọc thẻ XML/HTML giảm rủi ro Prompt Injection.
- **Bảo vệ dữ liệu bài thi (`EXAM`):** `get_assignment_taking()` xóa sạch đáp án trước khi trả về trình duyệt và xáo trộn câu hỏi/đáp án MCQ theo `shuffle_seed`; `redact_for_owner()` ẩn kết quả chi tiết cho đến khi giáo viên mở đáp án (`answers_released_at`).

### 1.2 Các lỗ hổng & điểm yếu bảo mật phát hiện trong mã nguồn

| Mức độ | Vấn đề phát hiện | Vị trí trong code | Rủi ro thực tế |
|---|---|---|---|
| **Cao** | **CORS quá rộng kết hợp `allow_credentials=True`** | `backend/app/main.py:250-257` | `allow_origins` chứa `"*"` cùng `allow_credentials=True` — cần giới hạn đúng tên miền production. |
| **Cao** | **Bỏ sót kiểm tra `status == "DELETED"` khi xác thực** | `auth/dependencies.py:83-98`, `auth_service.py:97-114` | `ensure_active_user` chỉ chặn `"Blocked"` và `"Inactive"`, chưa chặn `"DELETED"`, nên tài khoản đã xóa mềm vẫn có thể dùng JWT còn hạn. |
| **Trung bình** | **Tự động thử lại mật khẩu viết hoa chữ cái đầu** | `auth/services/auth_service.py:82-84` | Thử `password_plain.capitalize()` ("for demo convenience") làm mỗi tài khoản chấp nhận 2 mật khẩu khác nhau. |
| **Trung bình** | **Không có Refresh Token & không thu hồi JWT khi Logout** | `auth/routers/auth.py` | `POST /logout` chỉ trả `{"status":"ok"}`; nếu JWT bị lộ trong `localStorage` (rủi ro XSS), token vẫn hợp lệ tới khi hết 60 phút. |
| **Trung bình** | **Hardcoded fallback `SECRET_KEY`** | `backend/app/core/security.py:29` | Nếu quên đặt biến môi trường `SECRET_KEY`, hệ thống rơi về chuỗi khóa mặc định công khai trong code. |
| **Thấp** | **API `/register` công khai không có CAPTCHA / IP rate limit** | `auth/routers/auth.py:154-172` | Có thể bị gọi tự động để tạo hàng loạt tài khoản `Student` rác. |
| **Thấp** | **Chưa có Global Exception Handler tùy biến** | `backend/app/main.py` | Lỗi không lường trước rơi về handler 500 mặc định của Starlette; rate limiter đăng nhập lưu trên RAM (mất khi restart). |

### 1.3 Cơ chế giới hạn bài kiểm tra & Chống gian lận (Exam Lockdown)

> **Tuyên bố trung thực:** Hệ thống **KHÔNG** chống gian lận tuyệt đối; hiện tại chỉ ở mức **cảnh báo và hạn chế thao tác phía trình duyệt (Client-side Deterrence)**.

- **Đã triển khai trên trình duyệt (`StudentExerciseTakingPage.jsx:700-770`, `useExamLockdown.js`):**
  - Tự động yêu cầu **toàn màn hình (`requestFullscreen`)** và khóa lại sau 60ms nếu học sinh thoát.
  - Phát hiện **nhiều màn hình (`window.screen.isExtended` + kiểm tra hình học)** và phủ màn chắn chặn làm bài cho tới khi rút màn hình phụ.
  - Lắng nghe `visibilitychange` (chuyển tab) và `blur` (mất tiêu điểm cửa sổ) $\rightarrow$ bật modal cảnh báo.
  - Chặn chuột phải, `copy/cut/paste`, `F12`, `PrintScreen`, `Ctrl+U/P/S/Shift+I`, chặn nút Back và cảnh báo `beforeunload`.
- **Hạn chế lớn đã phát hiện:**
  1. **Không ghi log vi phạm về Backend:** Không có bảng hay cột DB lưu số lần chuyển tab/thoát fullscreen; học sinh chỉ cần bấm đóng modal cảnh báo là làm tiếp.
  2. **Không tự động nộp bài khi hết giờ:** Đồng hồ đếm ngược dừng ở `0` (`prev > 0 ? prev - 1 : 0`, line 629) mà không tự gọi `handleConfirmSubmit()`.
  3. **Tải lại trang (F5) reset đồng hồ:** Đồng hồ khởi tạo bằng `durationMinutes * 60` trên state React thay vì tính từ `attempt.start_time` của server.
  4. **Backend chưa ép thời lượng làm bài (`duration_minutes`):** `submit_attempt()` chỉ kiểm tra `now > due_at + duration_minutes`, không kiểm tra `now - attempt.start_time > duration_minutes`.

---

## 2. Kiểm toán Kiểm thử (Testing Audit)

### 2.1 Các bài kiểm thử đã tồn tại
- **Backend (`backend/tests/`): 74 tệp kiểm thử, 518 hàm test (`pytest`)** bao phủ:
  - `auth/` (5 tệp): bảo mật, đăng nhập, đổi mật khẩu, RBAC, luồng E2E auth.
  - `academic/` (13 tệp): lớp học, môn học, ghi danh, phân công GV, xóa mềm/khôi phục, nhập Excel nguyên tử.
  - `exercise/` (39 tệp — 13 integration + 26 unit): CRUD bài tập, giao bài, RBAC giao bài, làm bài, chấm điểm & báo cáo, xuất PDF, bóc tách đề DOCX/PDF, Vision/Figure OCR, sinh đề AI, RAG context/retrieval, Verbatim Guard, Learning Quality, ẩn đáp án EXAM.
  - `admin/` (9 tệp), `document/` (2 tệp), `notification/` (2 tệp), gốc `backend/tests/` (4 tệp: `bootstrap_admin`, `monitoring`, `storage`).
- **Frontend:**
  - **5 tệp Playwright E2E** (`frontend/e2e/`): `admin-portal`, `admin-subjects`, `admin-user-import`, `student-portal`, `teacher-portal`.
  - **5 tệp Node unit self-check** (`*.selfcheck.mjs`), trong đó `npm run test:unit` đang chạy 2 tệp (`mathDocSerializer`, `errorMessages`).

### 2.2 Khoảng trống kiểm thử (Testing Gaps)
1. **Chạy test Backend trên SQLite in-memory (`conftest.py:46`):** Không kiểm thử được truy vấn `pgvector` HNSW, `tsvector` GIN, `unaccent` hay migration PostgreSQL thực tế (dù `testcontainers[postgresql]` có khai báo trong `requirements-dev.txt` nhưng chưa dùng).
2. **3 bài test chấm điểm bị bỏ qua trong CI (`.github/workflows/ci.yml:27-31`):** `test_full_attempt_lifecycle_and_grading`, `test_short_answer_pending_manual_grade`, `test_all_short_answer_score_is_null` đang bị `deselect` vì lệch logic điểm câu Trả lời ngắn.
3. **Mock/Bỏ qua `DocumentIngestService.ingest` trong fixture test** (`conftest.py:375-378`).
4. **CI chưa chạy linter/typecheck/frontend tests:** `ruff`, `mypy`, `npm run test:unit` và Playwright E2E chưa được kích hoạt tự động trong `ci.yml`.

---

## 3. Bảng đánh giá chất lượng và hạn chế tổng thể

| Chức năng | Trạng thái | Bằng chứng trong code | Hạn chế chính |
|---|---|---|---|
| Đăng nhập & Phân quyền RBAC | Hoàn thiện | `auth/routers/auth.py`, `auth/dependencies.py`, `permission_service.py`, `scoping.py` | Chưa có UI đăng ký; chỉ đăng nhập bằng SĐT; lỗ hổng `status == "DELETED"` & `.capitalize()`. |
| Quản lý lớp học & Học sinh | Hoàn thiện | `academic/routers/classes.py`, `enrollments.py`, `TeacherHomeroomPage.jsx` | Tạo/xóa lớp chỉ có ở cổng Admin. |
| Tạo bài tập thủ công & Chỉnh sửa câu hỏi | Hoàn thiện | `CreateExerciseManualPage.jsx`, `EditExerciseModal.jsx`, `MathTextEditor.jsx` | Trình soạn thảo TipTap+MathLive chỉ có ở modal sửa, chưa có ở trang tạo thủ công. |
| Tạo bài tập bằng AI + Hybrid RAG | Hoàn thiện | `ai_generator_service.py`, `rag_retrieval_service.py`, `chunks`, `document_chunks` | Không có mức `VanDungCao`; không cảnh báo nếu RAG rỗng; chưa có timeout SDK & quota theo người dùng. |
| Kho tài liệu & Nạp Vector nền | Hoàn thiện | `document_service.py`, `document_ingest_service.py`, `DocumentRepositoryPage.jsx` | Đuôi `.doc`/`.xls` cũ upload được nhưng lỗi khi ingest; `ETL_SEMAPHORE=1` xử lý tuần tự. |
| Bóc tách đề thi DOCX/PDF | Hoàn thiện | `import_parser_service.py`, `mistral_vision_parser_service.py`, `pdf_layout_service.py` | Giới hạn cứng 1 MB; không có pre-save preview; DOCX bị lệch ảnh 1-1 và Regex `H2O -> H^{2}O`. |
| Giao bài tập & Thông báo | Hoàn thiện | `assignment_service.py`, `AssignExerciseModal.jsx`, `notification/service.py` | `duration_minutes`/`max_attempts` ghi đè chung trên `exercises.ai_metadata`; không có `open_at`. |
| Làm bài, Nộp bài & Chấm điểm tự động 2025 | Hoàn thiện | `StudentExerciseTakingPage.jsx`, `attempt_service.py`, `grading_service.py` | 3 test chấm điểm Trả lời ngắn đang bị skip trong CI. |
| Chế độ thi có giới hạn & Chống gian lận | Đã triển khai một phần | `useExamLockdown.js`, `StudentExerciseTakingPage.jsx:700-770` | Không log vi phạm lên Backend; không tự nộp khi hết giờ; F5 reset đồng hồ; Backend không kiểm tra `duration_minutes`. |
| Radar năng lực GVCN (6 môn) | Hoàn thiện | `learning_quality_service.py`, `LearningQualityCard.jsx`, `RadarChart.jsx` | Chỉ cố định 6 môn; nhận xét so sánh là rule-based (không dùng AI). |
| Radar năng lực Học sinh (6 môn & 3 trục nhận thức) | Đã triển khai một phần | `student_dashboard.py:115-145`, `StudentSubjectRadarDetailCard.jsx:510-580`, `assignment_service.py:749-763` | Radar 6 môn trên Dashboard hardcode; Radar 3 trục dùng hệ số nhân `1.05/1.0/0.95`; bug mapping `"NhanBiet"` ở Backend. |
| Nhận xét từ AI & Đề xuất bài bổ trợ tự động | Chưa triển khai | `student_dashboard.py:147-163`, `GradingFeedbackModal.jsx:286-293` | Hoàn toàn là dữ liệu tĩnh/mock; chưa có lời gọi LLM sinh nhận xét hay gợi ý bài học tự động. |
| Hộp thoại Hỏi đáp (Q&A) | Chưa tích hợp | `frontend/src/components/common/QADiscussionModal.jsx` | Chỉ là UI mock với 3 tin nhắn lưu trong React state. |
| Cổng Admin, Giám sát SSE & Xuất PDF | Hoàn thiện | `admin/routers/*`, `monitoring/router.py`, `pdf_export_service.py` | Cài đặt AI trong Admin Settings chưa được kết nối vào các AI service. |

---

## 4. Rủi ro kỹ thuật & Điểm dễ bị Giám khảo phản biện

1. **Tính trung thực về AI Feedback & Radar học sinh:** Nếu thuyết trình khẳng định "hệ thống có AI nhận xét cá nhân hóa và biểu đồ Radar đo đúng 3 mức độ nhận thức của học sinh" mà giám khảo yêu cầu mở code `student_dashboard.py` hoặc `StudentSubjectRadarDetailCard.jsx`, dự án sẽ bị trừ điểm nặng. **Cách xử lý đúng:** Khẳng định rõ Radar 6 môn cấp lớp chủ nhiệm và Hybrid RAG sinh đề là thật 100%, còn AI nhận xét và Radar 3 trục nhận thức hiện đang ở mức nguyên mẫu (prototype/synthetic) và đã xác định rõ lỗ hổng mapping trong `assignment_service.py` để hoàn thiện ở giai đoạn tiếp theo.
2. **Độ tin cậy của Chống gian lận (Anti-cheat):** Giám khảo kỹ thuật sẽ hỏi *"Nếu học sinh tắt JavaScript, mở máy thứ 2, hoặc bấm F5 để reset đồng hồ thì sao?"*. Cần thừa nhận đây là lớp răn đe phía client (deterrence), không phải hệ thống giám thị tuyệt đối, và nêu giải pháp nâng cấp (tính giờ từ `attempt.start_time` trên server, gửi heartbeat/log vi phạm về DB).
3. **Phụ thuộc hoàn toàn vào External AI API (Mistral/Gemini):** Chi phí token, độ trễ mạng, và giới hạn rate limit khi 100 học sinh cùng sinh đề (hiện chỉ có semaphore 4 slot trên 1 tiến trình).
4. **Ràng buộc 1 MB khi bóc tách PDF & lỗi DOCX:** Nếu giám khảo thử tải một đề PDF scan 3 MB hoặc đề Hóa học DOCX có `H2SO4`, hệ thống sẽ báo lỗi 413 hoặc biến thành `H^{2}SO^{4}`. Cần chuẩn bị sẵn lời giải thích về ngân sách RAM 5 GB và hướng khắc phục.
