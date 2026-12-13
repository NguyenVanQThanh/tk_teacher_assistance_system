# 04. KIỂM TOÁN TOÀN BỘ CHỨC NĂNG (FEATURE AUDIT)

> Mỗi chức năng dưới đây được kiểm tra xuyên suốt từ **Giao diện (Frontend)** $\rightarrow$ **API Route** $\rightarrow$ **Service nghiệp vụ (Backend)** $\rightarrow$ **Bảng cơ sở dữ liệu (Database)**. Trạng thái được phân loại trung thực: **Hoàn thiện**, **Đã triển khai một phần**, **Chưa tích hợp**, hoặc **Chưa triển khai**.

---

## Phần A: Chức năng của Giáo viên (11 chức năng)

### 1. Đăng ký, đăng nhập
- **Trạng thái:** **Đã triển khai một phần** *(Đăng nhập: Hoàn thiện; Đăng ký: Chưa tích hợp giao diện)*
- **Thao tác người dùng:** Giáo viên truy cập `/login`, nhập số điện thoại và mật khẩu, đăng nhập và tự động chuyển hướng sang `/teacher`. Có thể đổi mật khẩu và sửa hồ sơ tại trang hồ sơ cá nhân.
- **Frontend:** `frontend/src/pages/auth/LoginPage.jsx`, `frontend/src/context/AuthContext.jsx`, `frontend/src/pages/teacher/TeacherProfilePage.jsx`.
- **Backend API:** `POST /api/v1/auth/login`, `GET /api/v1/auth/me`, `PUT /api/v1/auth/profile`, `POST /api/v1/auth/change-password`, `POST /api/v1/auth/logout` (có sẵn `POST /api/v1/auth/register` nhưng chỉ tạo vai trò `Student`).
- **Service/Hàm:** `backend/app/modules/auth/routers/auth.py` $\rightarrow$ `AuthService`, `PasswordService`, `PermissionService`.
- **Bảng DB:** `users`, `roles`, `permissions`, `role_permissions`, `user_permissions`.
- **Hạn chế:** (1) Không có giao diện `/register` (các liên kết quên mật khẩu/liên hệ trên `LoginPage.jsx` chỉ là anchor tĩnh); (2) Giao diện ghi hỗ trợ Email/SĐT nhưng Backend chỉ truy vấn theo SĐT (`UserRepository.get_by_phone`), nhập Email sẽ báo lỗi.

### 2. Quản lý lớp học
- **Trạng thái:** **Hoàn thiện** *(trong phạm vi lớp được phân công/chủ nhiệm)*
- **Thao tác người dùng:** Xem danh sách lớp đang giảng dạy hoặc lớp chủ nhiệm, xem sĩ số, thêm/xóa học sinh (nếu có quyền `ACAD_ENROLLMENT_MANAGE`), nhập học sinh bằng Excel, sửa thông tin và in bảng điểm học sinh.
- **Frontend:** `TeacherClassesPage.jsx`, `TeacherClassDetailPage.jsx`, `TeacherHomeroomPage.jsx`, `AddStudentModal.jsx`, `EditStudentInfoModal.jsx`, `EditStudentGradesModal.jsx`, `StudentDetailModal.jsx`, `StudentTranscriptPrintModal.jsx`.
- **Backend API:** `GET /api/v1/classes`, `GET /api/v1/classes/{id}`, `GET/POST/DELETE /api/v1/classes/{id}/students`, `POST /api/v1/classes/{id}/students/import-excel`, `GET /api/v1/classes/available-students`.
- **Service/Hàm:** `backend/app/modules/academic/routers/classes.py`, `enrollments.py` $\rightarrow$ `ClassService`, `EnrollmentService`.
- **Bảng DB:** `classes`, `student_class`, `teacher_subjects`, `subjects`, `users`.
- **Hạn chế:** Giáo viên không tự tạo/xóa lớp mới (quyền CRUD lớp nằm ở cổng Admin `AdminClassesPage.jsx`).

### 3. Tạo bài tập trực tuyến (Thủ công)
- **Trạng thái:** **Hoàn thiện**
- **Thao tác người dùng:** Từ Kho bài tập, chọn "Tạo thủ công", nhập tiêu đề, môn học, loại bài (`PRACTICE`/`EXAM`), lần lượt thêm câu hỏi Trắc nghiệm 4 lựa chọn, Đúng/Sai hoặc Trả lời ngắn kèm mức độ nhận thức và đáp án.
- **Frontend:** `ExerciseRepositoryPage.jsx`, `CreateExerciseModal.jsx`, `CreateExerciseManualPage.jsx`.
- **Backend API:** `POST /api/v1/exercises`, `POST /api/v1/exercises/{id}/questions`.
- **Service/Hàm:** `backend/app/modules/exercise/routers/exercises.py` $\rightarrow$ `ExerciseService`, `QuestionService`.
- **Bảng DB:** `exercises`, `questions`, `answer_options`.
- **Hạn chế:** Trang tạo thủ công dùng ô nhập văn bản thường (trình soạn thảo công thức WYSIWYG TipTap + MathLive nằm ở `EditExerciseModal.jsx`). Các ô `startTime`/`dueTime` ở trang tạo thủ công chỉ lưu vào `ai_metadata`, chưa tự tạo `class_assignments`.

### 4. Tạo bài tập bằng AI
- **Trạng thái:** **Hoàn thiện**
- **Thao tác người dùng:** Chọn môn học, khối lớp, nhập yêu cầu chủ đề, cấu hình ma trận số câu theo 3 dạng (MCQ/Đúng-Sai/Trả lời ngắn) và 3 mức độ nhận thức (Nhận biết/Thông hiểu/Vận dụng), có thể chọn thêm tài liệu tham khảo từ kho tài liệu cá nhân; xem nguồn SGK/tài liệu AI đã trích dẫn sau khi sinh đề.
- **Frontend:** `CreateExerciseModal.jsx` (bước `ai`), `AiSourcesList.jsx`.
- **Backend API:** `POST /api/v1/exercises/ai-generate`, `GET /api/v1/documents?ready_only=true`.
- **Service/Hàm:** `exercises.py::generate_ai_exercise` $\rightarrow$ `AiExerciseService.generate` $\rightarrow$ `RagContextService` + `RagRetrievalService` + `AiExerciseGeneratorService`.
- **Bảng DB:** `exercises`, `questions`, `answer_options`, `chunks`, `sgk_docs`, `documents`, `document_chunks`.
- **Hạn chế:** Chỉ hỗ trợ 3 mức độ nhận thức (không có `VanDungCao` trong tạo sinh AI). Nếu RAG không tìm thấy đoạn phù hợp, AI vẫn sinh câu hỏi từ kiến thức nền mà không cảnh báo người dùng.

### 5. Bóc tách đề thi từ DOCX/PDF
- **Trạng thái:** **Hoàn thiện**
- **Thao tác người dùng:** Tải lên tệp đề thi `.docx` hoặc `.pdf` ($\le 1\text{ MB}$), tùy chọn tải thêm tệp đáp án rời và nhập mã đề; hệ thống tự tạo bài tập, bóc tách câu hỏi/hình ảnh/công thức/đáp án và lưu trực tiếp vào DB để giáo viên rà soát.
- **Frontend:** `CreateExerciseModal.jsx` (bước `upload`).
- **Backend API:** `POST /api/v1/exercises`, `POST /api/v1/exercises/{id}/questions/import` (trả header `X-Import-Skipped-Count`).
- **Service/Hàm:** `exercises.py::import_questions` $\rightarrow$ `ImportParserService`, `MistralVisionParserService`, `GeminiVisionParserService`, `PdfLayoutService`, `exam_structure_service`, `figure_detection_service`, `verbatim_guard_service`, `AnswerSolverService`.
- **Bảng DB:** `exercises`, `questions`, `answer_options`.
- **Hạn chế:** Giới hạn dung lượng tệp cứng 1 MB (khó tải PDF scan nhiều trang); không có bước xem trước (pre-save preview) trước khi lưu vào DB; file DOCX có lỗi gán ảnh tuần tự 1-1 theo chỉ số câu.

### 6. Chỉnh sửa câu hỏi
- **Trạng thái:** **Hoàn thiện**
- **Thao tác người dùng:** Mở bài tập trong modal chỉnh sửa, chọn từng câu hỏi, soạn nội dung kèm công thức toán trực quan (MathLive) và hình ảnh nội tuyến, chuyển đổi loại câu hỏi, tải ảnh minh họa, xóa mềm câu hỏi và lưu (có cảnh báo nếu thoát khi chưa lưu).
- **Frontend:** `EditExerciseModal.jsx`, `MathTextEditor.jsx`, `MathFieldNode.jsx`, `MathRenderer.jsx`, `AddQuestionModal.jsx`, `QuestionMedia.jsx`, `useUnsavedChangesGuard`.
- **Backend API:** `PUT /api/v1/exercises/{id}`, `POST /api/v1/exercises/{id}/questions`, `PUT /api/v1/questions/{id}`, `DELETE /api/v1/questions/{id}`, `POST /api/v1/questions/upload-image`.
- **Service/Hàm:** `routers/questions.py`, `routers/exercises.py` $\rightarrow$ `QuestionService`, `QuestionImageService`.
- **Bảng DB:** `exercises`, `questions`, `answer_options`.

### 7. Giao bài tập cho một hoặc nhiều lớp
- **Trạng thái:** **Hoàn thiện**
- **Thao tác người dùng:** Từ kho bài tập chọn "Giao bài", tích chọn 1 hoặc nhiều lớp, đặt hạn nộp/thời lượng/số lần làm và xác nhận; hoặc từ trang chi tiết lớp chọn nhiều bài tập để giao cho lớp đó.
- **Frontend:** `AssignExerciseModal.jsx`, `AssignExercisesDialog.jsx`.
- **Backend API:** `POST /api/v1/classes/{class_id}/assignments`, `DELETE /api/v1/assignments/{id}`, `POST /api/v1/assignments/{id}/restore`.
- **Service/Hàm:** `routers/assignments.py` $\rightarrow$ `AssignmentService.create_assignment` (kèm phát thông báo cho học sinh).
- **Bảng DB:** `class_assignments`, `exercises`, `notifications`, `student_class`.
- **Hạn chế:** Giao nhiều lớp được lặp ở phía client (`Promise.all`) thay vì một endpoint batch nguyên tử trên server.

### 8. Quản lý thời gian làm bài
- **Trạng thái:** **Đã triển khai một phần**
- **Thao tác người dùng:** Cấu hình hạn nộp (`due_at`), thời lượng làm bài (`duration_minutes`: 5–180 phút), số lần làm tối đa (`max_attempts`: 1–10) và nút mở/ẩn đáp án cho bài kiểm tra (`EXAM`).
- **Frontend:** `AssignExerciseModal.jsx`, `AnswerReleaseButton.jsx`.
- **Backend API:** `POST /api/v1/classes/{id}/assignments`, `PUT /api/v1/assignments/{id}/answer-release`, `PUT /api/v1/exercises/{id}/answer-release`.
- **Service/Hàm:** `AssignmentService.create_assignment`, `AttemptService.start_attempt`, `open_attempt_deadline`.
- **Bảng DB:** `class_assignments` (`due_at`, `answers_released_at`), `exercises` (`ai_metadata`).
- **Hạn chế:** (1) Không có thời gian mở đề (`open_at`/`start_at`), giao xong là học sinh thấy ngay; (2) `duration_minutes` và `max_attempts` lưu trên `exercises.ai_metadata` dùng chung thay vì trên `class_assignments`; (3) Backend chưa kiểm tra `now - start_time > duration_minutes` khi nộp bài.

### 9. Theo dõi bài nộp
- **Trạng thái:** **Hoàn thiện**
- **Thao tác người dùng:** Lọc danh sách bài nộp theo lớp, khối, trạng thái chấm, loại bài, tìm kiếm và xem danh sách bài nộp mới nhất trên Dashboard.
- **Frontend:** `TeacherGradingPage.jsx`, `RecentSubmissionsTable.jsx`, `RecentSubmissionsSummaryCard.jsx`, `PendingGradingCard.jsx`, `TeacherClassDetailPage.jsx`.
- **Backend API:** `GET /api/v1/attempts`, `GET /api/v1/attempts/{id}`, `GET /api/v1/attempts/dashboard`, `GET /api/v1/assignments/{id}/attempts`, `GET /api/v1/teacher/dashboard`.
- **Service/Hàm:** `routers/attempts.py`, `routers/teacher_dashboard.py` $\rightarrow$ `AttemptService`.
- **Bảng DB:** `student_exercise_attempts`, `class_assignments`, `exercises`, `classes`, `users`.

### 10. Xem điểm và thống kê
- **Trạng thái:** **Hoàn thiện** *(trừ nút "Gợi ý từ AI" là mock)*
- **Thao tác người dùng:** Xem chi tiết từng câu trả lời của học sinh, chấm tay/ghi đè điểm, viết nhận xét giáo viên, sửa đáp án gốc để chấm lại hàng loạt (cascade regrading), xuất báo cáo CSV/PDF/bảng điểm.
- **Frontend:** `TeacherGradingPage.jsx`, `GradingFeedbackModal.jsx`, `gradebookExport.js`.
- **Backend API:** `PUT /api/v1/attempts/{id}/grade`, `PUT /api/v1/exercises/{id}/answer-key`, `GET /api/v1/attempts/export`.
- **Service/Hàm:** `AttemptService`, `GradingService` (`regrade_exercise`), `grading_report_service.py`.
- **Bảng DB:** `student_exercise_attempts`, `questions`, `answer_options`.
- **Hạn chế:** Nút *"Gợi ý từ AI"* trong `GradingFeedbackModal.jsx:286-293` chỉ là chuỗi văn bản cố định chạy qua `setTimeout(600ms)`, không gọi AI.

### 11. Phân tích năng lực học tập
- **Trạng thái:** **Hoàn thiện ở cấp Lớp chủ nhiệm (Radar 6 môn)**; **Mock/Synthetic ở cấp từng học sinh**
- **Thao tác người dùng:** Giáo viên chủ nhiệm xem biểu đồ Radar 6 môn học so sánh điểm trung bình lớp với trung bình toàn khối kèm nhận xét so sánh trên Dashboard; có thể mở modal chi tiết học sinh.
- **Frontend:** `HomeroomTeacherDashboard.jsx`, `LearningQualityCard.jsx`, `RadarChart.jsx`, `StudentDetailModal.jsx`.
- **Backend API:** `GET /api/v1/teacher/dashboard`, `GET /api/v1/teacher/learning-quality`.
- **Service/Hàm:** `LearningQualityService.get_homeroom_learning_quality` (truy vấn SQL `AVG(score)` thật từ DB + nhận xét theo luật if/else).
- **Bảng DB:** `student_exercise_attempts`, `class_assignments`, `exercises`, `classes`, `subjects`.
- **Hạn chế:** Biểu đồ Radar 3 trục nhận thức trong `StudentDetailModal.jsx:248-314` dùng hệ số nhân cố định (`baseScore * 1.02`, `* 0.98`, `* 0.94`) thay vì thống kê câu hỏi thật.

---

## Phần B: Chức năng của Học sinh (9 chức năng)

### 1. Đăng nhập
- **Trạng thái:** **Hoàn thiện** *(chỉ bằng SĐT)*
- **Frontend:** `LoginPage.jsx` $\rightarrow$ `AuthContext.jsx` $\rightarrow$ `/student`.
- **Backend API & Service:** `POST /api/v1/auth/login`, `GET /api/v1/auth/me` $\rightarrow$ `AuthService`.
- **Bảng DB:** `users`, `roles`, `student_class`, `classes`.

### 2. Nhận bài tập
- **Trạng thái:** **Hoàn thiện** *(kèm tính năng học sinh tự tạo bài tập luyện tập bằng AI)*
- **Thao tác người dùng:** Xem bài tập sắp đến hạn trên Dashboard hoặc danh sách đầy đủ theo tab (đang mở / quá hạn / đã hoàn thành), nhận thông báo khi giáo viên giao bài; học sinh còn có thể tự chọn chương SGK và tạo bài tập luyện tập cá nhân bằng AI.
- **Frontend:** `StudentDashboard.jsx`, `StudentExercisesPage.jsx`, `NotificationBell.jsx`.
- **Backend API:** `GET /api/v1/assignments`, `GET /api/v1/student/dashboard`, `GET /api/v1/ai-exercises/chapters`, `POST /api/v1/ai-exercises/student`.
- **Service/Hàm:** `AssignmentService`, `AiExerciseService.generate_for_student`.
- **Bảng DB:** `class_assignments` (dùng `owner_student_id` cho bài cá nhân), `exercises`, `student_class`, `notifications`.

### 3. Làm bài tập
- **Trạng thái:** **Hoàn thiện**
- **Thao tác người dùng:** Mở màn hình làm bài toàn màn hình, trả lời các dạng câu hỏi (MCQ, Đúng/Sai 4 ý, Trả lời ngắn có bàn phím số, Tự luận/Khác dùng TipTap + MathLive), cắm cờ câu hỏi, lưu nháp vào `sessionStorage` và tiếp tục lượt làm đang dở nếu tải lại trang.
- **Frontend:** `StudentExerciseTakingPage.jsx`, `studentTakingApi.js`, `MathRenderer.jsx`, `MathTextEditor.jsx`.
- **Backend API:** `GET /api/v1/assignments/{id}/taking`, `POST /api/v1/assignments/{id}/attempts`.
- **Service/Hàm:** `AssignmentService.get_assignment_taking` (xóa đáp án và xáo trộn theo `shuffle_seed`), `AttemptService.start_attempt`.
- **Bảng DB:** `class_assignments`, `exercises`, `questions`, `answer_options`, `student_exercise_attempts`.

### 4. Nộp bài
- **Trạng thái:** **Hoàn thiện**
- **Thao tác người dùng:** Bấm nút nộp bài, xác nhận trên hộp thoại; hệ thống gửi toàn bộ câu trả lời lên server, chấm điểm tự động ngay lập tức và trả kết quả.
- **Frontend:** `StudentExerciseTakingPage.jsx`.
- **Backend API:** `PUT /api/v1/attempts/{id}/submit`.
- **Service/Hàm:** `AttemptService.submit_attempt` $\rightarrow$ `GradingService.grade_attempt` $\rightarrow$ `AttemptService.redact_for_owner`.
- **Bảng DB:** `student_exercise_attempts`.

### 5. Làm lại bài luyện tập
- **Trạng thái:** **Hoàn thiện**
- **Thao tác người dùng:** Với bài `PRACTICE`, học sinh có thể bắt đầu lượt làm mới cho tới khi đạt `max_attempts` (mặc định 3 lần nếu giáo viên không đổi); với bài `EXAM`, hệ thống khóa ở 1 lần làm.
- **Frontend:** `StudentExercisesPage.jsx`, `StudentExerciseTakingPage.jsx`.
- **Backend API & Service:** `POST /api/v1/assignments/{id}/attempts` $\rightarrow$ `AttemptService.start_attempt` (kiểm tra `attempt_count >= max_attempts` $\rightarrow$ `403 ERR-EXE-ATTEMPT_LIMIT_REACHED`).
- **Bảng DB:** `student_exercise_attempts`, `exercises`.

### 6. Thực hiện bài kiểm tra có giới hạn
- **Trạng thái:** **Đã triển khai một phần** *(chống gian lận chỉ ở Client, chưa có đồng hồ server & auto-submit)*
- **Thao tác người dùng:** Khi vào làm bài, hệ thống yêu cầu chế độ toàn màn hình, kiểm tra đa màn hình, chặn chuột phải/copy/DevTools, cảnh báo khi chuyển tab/rời cửa sổ và chạy đồng hồ đếm ngược.
- **Frontend:** `StudentExerciseTakingPage.jsx`, `frontend/src/hooks/useExamLockdown.js`.
- **Backend API & Service:** `AttemptService.start_attempt`, `submit_attempt`, `open_attempt_deadline`.
- **Bảng DB:** `student_exercise_attempts`, `class_assignments`.
- **Hạn chế nghiêm trọng:** Xem chi tiết tại Báo cáo 07 — vi phạm không lưu DB, hết giờ không tự nộp bài, F5 reset đồng hồ client, Backend chưa chặn nộp quá `duration_minutes`.

### 7. Xem điểm
- **Trạng thái:** **Hoàn thiện**
- **Thao tác người dùng:** Xem lịch sử các lần làm bài, điểm số, chi tiết từng câu đúng/sai và lời giải chi tiết (`explanation`). Nếu là bài `EXAM` chưa mở đáp án, hệ thống ẩn đáp án đúng và kết quả từng câu.
- **Frontend:** `StudentExercisesPage.jsx`, `StudentExerciseTakingPage.jsx` (chế độ chỉ đọc review).
- **Backend API & Service:** `GET /api/v1/assignments/{id}/attempts`, `GET /api/v1/attempts/{id}`, `GET /api/v1/attempts/{id}/paper` $\rightarrow$ `AttemptService.redact_for_owner`.
- **Bảng DB:** `student_exercise_attempts`, `class_assignments`, `questions`.

### 8. Nhận xét từ AI
- **Trạng thái:** **Chưa triển khai**
- **Bằng chứng trong code:** `GET /api/v1/student/dashboard` (`backend/app/modules/exercise/routers/student_dashboard.py:147-163`) trả về **2 đoạn nhận xét cố định (hardcoded)** của *"Thầy Long"* và *"Cô Trang"*. Không có service LLM nào sinh nhận xét cho bài làm học sinh và không có bảng/cột DB lưu nhận xét AI.

### 9. Theo dõi năng lực học tập
- **Trạng thái:** **Đã triển khai một phần** *(nhiều thành phần vẫn dùng dữ liệu mẫu/tổng hợp)*
- **Frontend:** `StudentDashboard.jsx` (`StudentRadarCard.jsx`), `StudentSubjectRadarModal.jsx`, `StudentSubjectRadarDetailCard.jsx`.
- **Backend API:** `GET /api/v1/student/dashboard`, `GET /api/v1/assignments`, `GET /api/v1/attempts`.
- **Bảng DB:** `student_exercise_attempts`, `class_assignments`, `exercises`, `subjects`.
- **Hạn chế:** (1) Hai biểu đồ Radar 6 môn trên `StudentDashboard.jsx` hoàn toàn **hardcode** (`student_dashboard.py:118-145` và `StudentDashboard.jsx:130`); (2) Modal chi tiết môn `StudentSubjectRadarDetailCard.jsx` có lấy **điểm thật** từ các bài đã nộp nhưng 3 trục Nhận biết/Thông hiểu/Vận dụng được tạo bằng công thức nhân cố định (`avg * 1.05`, `avg`, `avg * 0.95`).

---

## Phần C: Các phân hệ bổ sung hiện có trong mã nguồn

| Phân hệ | Trạng thái | Thành phần chính | Ghi chú |
|---|---|---|---|
| **Cổng Quản trị (Admin Portal)** | **Hoàn thiện** | `AdminDashboard`, `AdminUsersPage`, `AdminClassesPage`, `AdminRolesPage`, `AdminSubjectsPage`, `AdminReportsPage`, `AdminMonitoringPage`, `AdminSettingsPage` | Quản lý toàn bộ người dùng, nhập Excel, ma trận RBAC, giám sát API SSE theo thời gian thực. Lưu ý: cài đặt AI trong `AdminSettingsPage` chưa nối vào AI services. |
| **Kho tài liệu & Nạp RAG** | **Hoàn thiện** | `DocumentRepositoryPage.jsx`, `UploadDocumentModal.jsx`, `DocumentPreviewModal.jsx`, `document_ingest_service.py` | Tải PDF/DOCX/XLSX, kiểm tra trùng SHA-256, nạp vector `document_chunks` chạy nền, xóa mềm/khôi phục đồng bộ. |
| **Xuất đề thi PDF chuẩn Bộ GD&ĐT** | **Hoàn thiện** | `ExerciseRepositoryPage.jsx` $\rightarrow$ `GET /api/v1/exercises/{id}/export/pdf` $\rightarrow$ `pdf_export_service.py` | Dùng ReportLab + Matplotlib, bảo vệ bằng `PDF_EXPORT_SEMAPHORE`. |
| **Lịch giảng dạy & Ghi chú** | **Hoàn thiện** | `TeacherSchedulePage.jsx`, `teacher_schedule.py`, bảng `schedule_notes` | Đồng bộ lịch hạn nộp bài tập/kiểm tra kèm ghi chú cá nhân. |
| **Hệ thống Thông báo** | **Hoàn thiện** | `NotificationBell.jsx`, `NotificationDropdown.jsx`, `notification/service.py`, bảng `notifications` | Tự động tạo thông báo khi giáo viên giao bài hoặc học sinh nộp bài. |
| **Hộp thoại Hỏi đáp (Q&A Modal)** | **Chưa tích hợp (UI Mock)** | `frontend/src/components/common/QADiscussionModal.jsx` | Chỉ có 3 tin nhắn mẫu lưu trong React state cục bộ, không có API hay bảng DB. |
| **Gia sư AI (AI Tutor / Chat)** | **Chưa triển khai** | Không tìm thấy trong Frontend hay Backend | Hệ thống tập trung vào sinh đề AI + bóc tách đề, không có khung chat AI. |
