# 09. BỘ 45 CÂU HỎI MÔ PHỎNG GIÁM KHẢO PHẢN BIỆN (DEFENSE Q&A BANK)

> Toàn bộ 45 câu hỏi dưới đây được xây dựng trực tiếp từ mã nguồn thực tế của **SmartLMS** (chia thành 11 nhóm theo đúng yêu cầu), giúp học sinh chuẩn bị cả câu trả lời kỹ thuật lẫn cách phản biện trung thực trước Hội đồng giám khảo.

---

## Nhóm 1: Kiến trúc hệ thống (4 câu)

### Câu 1. Kiến trúc tổng thể của hệ thống là gì và tại sao chọn mô hình này?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** Client-Server, Modular Monolith, SPA.
- **Gợi ý trả lời:** Hệ thống dùng kiến trúc **Client-Server** với Frontend là **React SPA** và Backend là **Modular Monolith** (FastAPI chia làm 7 module nghiệp vụ độc lập), giao tiếp qua REST API & SSE, dùng chung PostgreSQL 16 + `pgvector`. Mô hình này giữ mã nguồn sạch, dễ quản lý giao dịch DB và tối ưu gọn trong ngân sách $\le 5\text{ GB}$ RAM.
- **File liên quan:** `backend/app/main.py`, `frontend/src/App.jsx`, `docker-compose.yml:1-12`.

### Câu 2. Hệ thống làm cách nào để không bị sập (OOM-kill) khi nhiều người dùng tạo đề AI hoặc xuất PDF cùng lúc?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Concurrency, Semaphore, Memory Budget.
- **Gợi ý trả lời:** Hệ thống đặt giới hạn RAM cứng cho từng container trong `docker-compose.yml` (Backend `2560m`, Postgres `1536m`, Frontend `1024m`), tắt `marker-pdf`/PyTorch (`ENABLE_MARKER_PDF=0`), giới hạn `--limit-concurrency 128` trên Uvicorn, và dùng `threading.BoundedSemaphore` giới hạn tối đa 4 luồng sinh đề AI, 2 luồng import đề, 2 luồng xuất PDF và 1 luồng nạp tài liệu RAG cùng lúc (quá hạn chờ 30s trả `503`).
- **File liên quan:** `backend/app/core/resource_limits.py:31-45`, `docker-compose.yml:41-85`.

### Câu 3. Cơ chế đồng bộ dữ liệu giữa các tab trình duyệt và giữa các người dùng hoạt động ra sao?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** HTTP Headers, Polling, SSE, BroadcastChannel.
- **Gợi ý trả lời:** Backend có middleware `add_data_version_header` gắn mốc phiên bản `X-Data-Version` (cache 2 giây) vào mọi phản hồi `GET /api/*`. Axios interceptor đọc header này gửi cho `dataSync.js`; đồng thời `dataSync.js` định kỳ gọi `GET /api/v1/sync/version` (5s khi mở tab, 15s khi ẩn tab) và phát tín hiệu sang các tab khác bằng `BroadcastChannel('tk_data_sync')`. Ngoài ra Backend cũng có kênh SSE `/api/v1/sync/stream` dùng ticket 30 giây.
- **File liên quan:** `backend/app/main.py:285-311`, `frontend/src/services/dataSync.js`, `backend/app/modules/exercise/routers/sync.py`.

### Câu 4. Tệp tài liệu và hình ảnh câu hỏi được lưu trữ như thế nào? Có chuyển lên Cloud được không?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** Storage Abstraction, Local Storage vs Object Storage (S3/R2).
- **Gợi ý trả lời:** Hệ thống tách lớp trừu tượng `Storage` trong `storage.py`: mặc định chạy `LocalStorage` lưu tại `backend/uploads/` (có kiểm tra chống Path Traversal) và gắn URL tĩnh `/uploads/questions`, `/sgk-images`. Khi đổi biến môi trường `STORAGE_BACKEND=r2`, hệ thống tự chuyển sang `R2Storage` dùng `boto3` (S3v4) đẩy lên Cloudflare R2 mà không phải sửa code nghiệp vụ.
- **File liên quan:** `backend/app/core/storage.py`, `backend/app/main.py:341-350`.

---

## Nhóm 2: Công nghệ và Framework (4 câu)

### Câu 5. Tại sao dùng cả KaTeX, TipTap và MathLive ở Frontend? Mỗi thư viện làm nhiệm vụ gì?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** LaTeX rendering vs WYSIWYG math editing.
- **Gợi ý trả lời:** **KaTeX** dùng để **hiển thị** công thức toán siêu nhanh ở chế độ đọc (`MathRenderer.jsx`). **TipTap** là khung trình soạn thảo văn bản giàu định dạng (`MathTextEditor.jsx`). **MathLive** cung cấp ô nhập công thức trực quan `<math-field>` được nhúng làm một node nội tuyến (`MathFieldNode.jsx`) bên trong TipTap, rồi tuần tự hóa về chuỗi `$...$` qua `mathDocSerializer.js`.
- **File liên quan:** `frontend/package.json:14-25`, `frontend/src/components/common/MathRenderer.jsx`, `MathTextEditor.jsx`, `MathFieldNode.jsx`.

### Câu 6. Tại sao dự án dùng Plain CSS và SVG thủ công thay vì TailwindCSS hay Chart.js?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** CSS, SVG, Bundle size.
- **Gợi ý trả lời:** Dùng Plain CSS kết hợp biến CSS trong `index.css` và vẽ biểu đồ Radar bằng thẻ `<svg>` thủ công (`RadarChart.jsx`, `StudentRadarCard.jsx`) giúp giảm phụ thuộc thư viện ngoài, giữ kích thước bundle nhẹ và tùy biến chính xác giao diện 6 trục/3 trục theo thiết kế riêng của dự án.
- **File liên quan:** `frontend/package.json`, `frontend/src/index.css`, `frontend/src/components/teacher/RadarChart.jsx`.

### Câu 7. SQLAlchemy đang chạy ở chế độ Sync hay Async? Làm sao FastAPI không bị nghẽn khi chạy Sync DB?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** ASGI Event Loop, Threadpool, Connection Pool.
- **Gợi ý trả lời:** SQLAlchemy dùng Sync Engine (`psycopg2-binary`) với `pool_size=20`, `max_overflow=30` và `statement_timeout=30000ms`. Các endpoint khai báo `def` được FastAPI tự động đẩy sang Threadpool; còn các endpoint `async def` (như SSE `/sync/stream` hay `/ai-exercises/student`) gọi hàm đồng bộ qua `asyncio.to_thread` / `run_in_threadpool` để không chặn Event Loop.
- **File liên quan:** `backend/app/core/database.py`, `backend/app/modules/exercise/routers/sync.py:90-138`, `ai_generation.py:115,177`.

### Câu 8. Khi chạy Nginx trên production, tại sao phải cấu hình đặc biệt cho đường dẫn `/api/v1/sync/stream` và `/api/v1/admin/monitoring/stream`?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Reverse Proxy buffering, SSE streaming.
- **Gợi ý trả lời:** Mặc định Nginx gom (buffer) phản hồi trước khi gửi về trình duyệt, điều này làm tắc luồng SSE (`text/event-stream`). Do đó `deploy/nginx/nginx.conf` phải tắt `proxy_buffering off`, tắt `proxy_cache`, gắn header `X-Accel-Buffering no`, tăng `proxy_read_timeout 3600s` và loại `text/event-stream` khỏi nén Gzip.
- **File liên quan:** `deploy/nginx/nginx.conf`, `backend/app/main.py:263`.

---

## Nhóm 3: Database (5 câu)

### Câu 9. Cơ sở dữ liệu có bao nhiêu bảng và được chia thành các nhóm nghiệp vụ nào?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** Relational Database Design.
- **Gợi ý trả lời:** Có đúng **24 bảng** định nghĩa trong `backend/models/models.py`, chia làm 5 nhóm: (1) Người dùng & RBAC (5 bảng), (2) Học thuật lớp/môn/phân công (4 bảng), (3) Kho tài liệu & Vector RAG (4 bảng), (4) Bài tập/Câu hỏi/Giao bài/Bài làm (5 bảng), và (5) Vận hành/Thông báo/Giám sát/Quản trị (6 bảng).
- **File liên quan:** `backend/models/models.py`.

### Câu 10. Khi giáo viên giao 1 bài tập cho lớp có 40 học sinh, chính xác có bao nhiêu dòng mới được chèn vào những bảng nào?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** SQL Transactions, Foreign Keys, Lazy Creation.
- **Gợi ý trả lời:** Trong 1 giao dịch nguyên tử: hệ thống chèn **1 dòng** vào `class_assignments` và **40 dòng** vào `notifications` (trong `SAVEPOINT`), đồng thời cập nhật `exercises.ai_metadata` nếu giáo viên thay đổi thời lượng/số lần làm. Hệ thống **chưa tạo** dòng nào trong `student_exercise_attempts` cho tới khi từng học sinh bấm bắt đầu làm bài.
- **File liên quan:** `backend/app/modules/exercise/services/assignment_service.py:156-264`, `backend/app/modules/notification/service.py:21-53`.

### Câu 11. Hệ thống phân biệt bài tập do Giáo viên giao và bài tập AI do Học sinh tự tạo như thế nào trong Database?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Nullable Foreign Key, Data Scoping.
- **Gợi ý trả lời:** Cả hai đều lưu trong `class_assignments`, nhưng bài tập giao chung cho lớp có `owner_student_id = NULL`, còn bài tập AI cá nhân do học sinh tự tạo có `owner_student_id = student.user_id`. Nhờ cột này, hàm `personal_visibility_clause()` ẩn bài cá nhân khỏi các học sinh khác và loại nó khỏi thống kê điểm chung của lớp chủ nhiệm (`LearningQualityService`).
- **File liên quan:** `backend/models/models.py:274-295`, `assignment_service.py:117-125`, `learning_quality_service.py`.

### Câu 12. Nhược điểm thiết kế Database nào đang tồn tại khi lưu `duration_minutes` và `max_attempts`?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** Normalization, Shared vs Per-assignment attributes.
- **Gợi ý trả lời:** Hiện tại `duration_minutes` và `max_attempts` không phải cột riêng của `class_assignments` mà được ghi vào cột JSON `exercises.ai_metadata`. Nếu giáo viên giao cùng một đề cho lớp 12A1 (45 phút) rồi giao cho lớp 12A2 (60 phút), cấu hình của 12A2 sẽ ghi đè lên 12A1. Hướng khắc phục là tạo migration Alembic thêm 2 cột này trực tiếp vào bảng `class_assignments`.
- **File liên quan:** `backend/app/modules/exercise/services/assignment_service.py:240-248`, `backend/models/models.py:210-295`.

### Câu 13. Bảng `questions` lưu câu hỏi Đúng/Sai 4 ý (Phần II) như thế nào?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** JSON column vs Normalized child table.
- **Gợi ý trả lời:** Câu dẫn lưu ở `questions.content`; 4 mệnh đề `a, b, c, d` kèm `is_correct` được lưu dưới dạng mảng JSON trong `questions.segments` (`[{key, statement, is_correct}]`), đồng thời cũng được ghi song song vào bảng `answer_options` để thống nhất cấu trúc hiển thị và chấm điểm.
- **File liên quan:** `backend/models/models.py:234-272`, `backend/app/modules/exercise/services/ai_exercise_service.py:226-237`.

---

## Nhóm 4: API (4 câu)

### Câu 14. Làm sao Frontend tránh lỗi gửi 2 request trùng nhau khi học sinh mở bài thi, và làm sao đảm bảo đề gửi về trình duyệt không lộ đáp án?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Request deduplication, Server-side sanitization.
- **Gợi ý trả lời:** Phía Frontend, `studentTakingApi.js` giữ một bảng map `inFlightTakingRequests` để gộp các lời gọi trùng `GET /api/v1/assignments/{id}/taking`. Quan trọng hơn, phía Backend `AssignmentService.get_assignment_taking()` tự loại bỏ toàn bộ `is_correct`, `correct_answer`, `explanation` và xáo trộn thứ tự theo `shuffle_seed` trước khi gửi JSON xuống mạng (Frontend cũng có lớp lọc dự phòng `sanitizeQuestionsForStudent()`).
- **File liên quan:** `frontend/src/services/studentTakingApi.js`, `backend/app/modules/exercise/services/assignment_service.py:51-114`.

### Câu 15. Khi giao một bài tập cho nhiều lớp cùng lúc, API xử lý như thế nào? Có đảm bảo toàn vẹn (atomic) không?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Batch API vs Client-side loop.
- **Gợi ý trả lời:** Hiện tại Frontend (`AssignExerciseModal.jsx`) gọi lặp `Promise.all` tới endpoint đơn lẻ `POST /api/v1/classes/{class_id}/assignments` cho từng lớp. Do đó mỗi lớp là một transaction riêng chứ không phải một batch transaction duy nhất; nếu 1 lớp bị trùng (`409`), các lớp hợp lệ khác vẫn được giao thành công và UI báo lỗi chi tiết cho lớp bị trùng.
- **File liên quan:** `frontend/src/components/exercises/AssignExerciseModal.jsx`, `backend/app/modules/exercise/routers/assignments.py:54-69`.

### Câu 16. Hệ thống quản lý và theo dõi hiệu năng API (Monitoring) như thế nào?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Middleware, In-memory buffering, SSE.
- **Gợi ý trả lời:** `monitoring_middleware` gắn `X-Request-ID`, đo độ trễ, mã trạng thái, kích thước byte và băm ẩn danh `user_ref`/`ip_ref` (SHA-256 rút gọn) vào bộ đệm RAM `collector`. Một tác vụ nền trong `lifespan` xả bộ đệm xuống bảng `api_request_metrics` mỗi 5 giây và tự dọn dữ liệu cũ hơn 7 ngày; trang `AdminMonitoringPage.jsx` nhận số liệu trực tiếp qua SSE `/api/v1/admin/monitoring/stream`.
- **File liên quan:** `backend/app/modules/monitoring/middleware.py`, `router.py`, `backend/app/main.py:181-244`.

### Câu 17. Tại sao giao diện đăng nhập ghi "Email hoặc Số điện thoại" nhưng nhập Email lại không đăng nhập được?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** Frontend-Backend contract alignment.
- **Gợi ý trả lời:** Đây là một điểm lệch giữa UI và API được phát hiện khi kiểm toán: `LoginPage.jsx` cho phép nhập chuỗi email, nhưng `LoginRequest` (`auth/schemas.py:13-28`) bắt buộc regex SĐT Việt Nam `^0\d{9}$` và `AuthService.authenticate_user()` chỉ truy vấn bằng `UserRepository.get_by_phone()`. Em sẽ thống nhất nhãn giao diện hoặc bổ sung truy vấn `get_by_email` ở bản cập nhật tới.
- **File liên quan:** `frontend/src/pages/auth/LoginPage.jsx`, `backend/app/modules/auth/schemas.py:13-28`, `auth_service.py`.

---

## Nhóm 5: AI & Hybrid RAG (6 câu)

### Câu 18. Hệ thống dùng mô hình AI nào làm chính, mô hình nào làm dự phòng, và cơ chế chuyển đổi khi lỗi hoạt động ra sao?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** LLM Providers, Fallback pattern.
- **Gợi ý trả lời:** Với chức năng sinh bài tập, mô hình chính là **Mistral (`mistral-large-latest`)**, dự phòng là **Google Gemini (`gemini-2.5-flash`)**. Trong vòng lặp thử lại tối đa 3 lần cho mỗi phần đề (`ai_generator_service.py:309-348`), nếu Mistral ném lỗi hoặc không gọi được, hệ thống tự động chuyển sang gọi Gemini để hoàn thiện các câu còn thiếu.
- **File liên quan:** `backend/app/modules/exercise/services/ai_generator_service.py:309-394`, `backend/app/core/config.py:111`.

### Câu 19. Hybrid RAG trong dự án kết hợp những kỹ thuật tìm kiếm nào và dùng công thức gì để xếp hạng?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** Dense Vector Search (HNSW), Sparse Full-Text Search (TSVECTOR), Reciprocal Rank Fusion (RRF).
- **Gợi ý trả lời:** Trong `RagRetrievalService._hybrid()`, hệ thống chạy song song: (1) Tìm kiếm ngữ nghĩa bằng vector 1024 chiều (`mistral-embed`) qua toán tử cosine `<=>` trên chỉ mục **HNSW** (lấy Top 50), và (2) Tìm kiếm từ khóa toàn văn PostgreSQL `tsv @@ to_tsquery('simple', :q)` trên chỉ mục **GIN** (lấy Top 50). Hai danh sách được trộn bằng công thức **RRF** với hằng số $k=60$: $\text{score}(d) = \sum \frac{1}{60 + \text{rank}(d)}$, giúp vừa hiểu ngữ nghĩa vừa bắt chuẩn thuật ngữ/công thức.
- **File liên quan:** `backend/app/modules/exercise/services/rag_retrieval_service.py:157-287`.

### Câu 20. Làm sao ngăn chặn người dùng nhập lệnh độc hại (Prompt Injection) vào ô chủ đề yêu cầu AI?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** Prompt Injection, Input Sanitization, Data-Instruction separation.
- **Gợi ý trả lời:** Hệ thống áp dụng 2 lớp bảo vệ trong `ai_generator_service.py`: (1) Hàm `sanitize_untrusted()` xóa toàn bộ thẻ kiểu XML/HTML (`<...>`) và ký tự `\x00` khỏi ngữ cảnh SGK, tệp học sinh và yêu cầu người dùng để không ai có thể đóng giả thẻ `</student_request>`; (2) `_SYSTEM_INSTRUCTION` chỉ định rõ nội dung trong thẻ chỉ là **dữ liệu thuần túy**, và chỉ thị chính thức của máy chủ luôn đặt ở cuối cùng sau dữ liệu.
- **File liên quan:** `backend/app/modules/exercise/services/ai_generator_service.py:37-44,211-250`.

### Câu 21. Làm sao đảm bảo AI luôn trả về đúng định dạng JSON, đúng 4 đáp án MCQ, đúng 4 ý Đúng/Sai và đúng mức độ nhận thức?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Structured Outputs, Schema Validation, Repair & Retry.
- **Gợi ý trả lời:** Hệ thống ép AI xuất JSON (`response_schema` trên Gemini, `json_object` + nhúng schema trên Mistral), sau đó chạy bộ kiểm duyệt `validate_mcq` (đúng 4 phương án khác nhau, 1 đáp án đúng), `validate_tf` (đúng 4 ý `a-d` có boolean rõ ràng), `validate_short` ($\le 30$ ký tự) kèm hàm tự sửa lỗi format nhẹ. Câu nào sai/thiếu sẽ gửi kèm tối đa 10 thông báo lỗi để AI sinh bù (tối đa 3 lần, hạ `temperature` từ `0.7` xuống `0.4`). Mức độ nhận thức được máy chủ gán theo vị trí slot (`zip(valid, slots)`).
- **File liên quan:** `backend/app/modules/exercise/services/ai_generator_service.py:64-185,309-348`.

### Câu 22. Tại sao tạo sinh bài tập AI chỉ có 3 mức độ (Nhận biết, Thông hiểu, Vận dụng) mà không có Vận dụng cao?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Chương trình GDPT 2018 (Đề minh họa 2025 chỉ chia 3 mức độ: Biết, Hiểu, Vận dụng), Schema codebase.
- **Gợi ý trả lời:** Theo định hướng đánh giá của Chương trình GDPT 2018 (và ma trận đề thi THPT 2025), câu hỏi được phân thành 3 cấp độ tư duy cốt lõi là Biết – Hiểu – Vận dụng, nên `AiPartMatrix` (`schemas.py:619-623`) và `DIFFICULTIES` (`ai_generator_service.py:20`) chỉ định nghĩa 3 mức `NhanBiet`, `ThongHieu`, `VanDung` (trong khi `DifficultyEnum` chung vẫn giữ `VanDungCao` cho đề nhập tay/bóc tách).
- **File liên quan:** `backend/app/modules/exercise/services/ai_generator_service.py:20`, `backend/app/modules/exercise/schemas.py:25-28,619-623`.

### Câu 23. Điều gì xảy ra nếu kho RAG không tìm thấy đoạn kiến thức nào phù hợp hoặc dịch vụ Embedding bị lỗi?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** Graceful Degradation, Hallucination risk.
- **Gợi ý trả lời:** Trong `rag_retrieval_service.py`, nếu `mistral-embed` lỗi thì hệ thống tự hạ cấp sang tìm kiếm từ khóa FTS thuần. Nếu toàn bộ RAG không trả về đoạn nào, `RagContextService` ghi log cảnh báo và trả ngữ cảnh rỗng `""`, khi đó AI vẫn sinh câu hỏi từ kiến thức nền. Điểm cần cải thiện là hiển thị cờ cảnh báo lên UI để giáo viên biết đề này chưa có nguồn SGK đối chiếu.
- **File liên quan:** `backend/app/modules/exercise/services/rag_retrieval_service.py:183-185`, `rag_context_service.py:74-76,127-129`.

---

## Nhóm 6: Bóc tách đề thi (Document Parsing — 5 câu)

### Câu 24. Hệ thống xử lý tệp DOCX và tệp PDF khác nhau như thế nào?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** Local XML parsing vs Multimodal Vision Pipeline.
- **Gợi ý trả lời:** Tệp **DOCX** đi hoàn toàn theo luồng cục bộ (không gọi Vision AI): dùng `python-docx` + `lxml` chuyển công thức OMML sang LaTeX và tách 3 phần bằng Regex. Tệp **PDF** đi theo luồng lai: `PyMuPDF` phân tích bố cục & cắt hình, `pypdfium2` render ảnh trang, gửi cho **Mistral Vision LLM** (dự phòng Gemini Vision) trả về luồng **NDJSON**, sau đó đối chiếu tọa độ, kiểm tra câu thiếu và chỉ hạ cấp về `pdfplumber` + Regex nếu cả hai AI đều lỗi.
- **File liên quan:** `backend/app/modules/exercise/services/import_parser_service.py:354-538`.

### Câu 25. Tại sao khi bóc tách PDF lại dùng định dạng NDJSON Streaming và cửa sổ trượt 2 trang chồng lấn?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** LLM output token limits, Streaming parsing, Sliding window.
- **Gợi ý trả lời:** Một đề thi dài nếu yêu cầu AI trả 1 cục JSON lớn rất dễ bị cắt cụt giữa chừng làm hỏng toàn bộ JSON. Dùng **NDJSON** (mỗi câu hỏi là 1 dòng JSON độc lập) qua streaming giúp dù bị ngắt giữa chừng vẫn cứu được toàn bộ các câu trước đó. Còn cửa sổ trượt **2 trang chồng lấn (`max_pages=2, stride=1`)** giải quyết triệt để các câu hỏi bị ngắt nửa ở cuối trang trước sang đầu trang sau, sau đó `dedupe_questions()` loại bỏ câu trùng.
- **File liên quan:** `mistral_vision_parser_service.py`, `exam_sequence_service.py`, `import_parser_service.py`.

### Câu 26. Cơ chế `Verbatim Guard` trong bóc tách PDF có tác dụng gì?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** Hallucination detection, Dice similarity.
- **Gợi ý trả lời:** Vì Vision LLM đọc từ ảnh trang đôi khi có thể tự sửa chữ hoặc đọc nhầm từ tiếng Việt. `verbatim_guard_service.flag_deviations()` đối chiếu tập từ chữ cái ($\ge 3$ ký tự, bỏ công thức `$...$`) giữa tầng văn bản gốc của PDF và câu AI vừa đọc bằng độ tương đồng **Dice**. Nếu điểm tương đồng `< 0.85`, câu hỏi tự động bị gắn cờ `needs_review = True` để giáo viên kiểm tra lại.
- **File liên quan:** `backend/app/modules/exercise/services/verbatim_guard_service.py`.

### Câu 27. Nếu đề thi PDF không kèm đáp án thì hệ thống xử lý ra sao?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Answer key merging, LLM solver.
- **Gợi ý trả lời:** Nếu giáo viên không tải tệp đáp án rời (hỗ trợ 5 dạng bảng/danh sách đáp án), sau khi bóc tách xong, `exercises.py:394-398` gọi `AnswerSolverService.solve_questions()` nhờ `mistral-large-4-0` tự giải các câu Trắc nghiệm và Đúng/Sai chưa có đáp án. Nếu độ tự tin `< 0.7`, hệ thống gắn cờ `needs_review = True`; riêng câu Trả lời ngắn không tự giải để tránh sai số.
- **File liên quan:** `backend/app/modules/exercise/routers/exercises.py:394-398`, `answer_solver_service.py:85-138`.

### Câu 28. Những lỗi bóc tách nào đang tồn tại trong mã nguồn hiện tại và hướng khắc phục là gì?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** Edge cases, OMML, Regex pitfalls.
- **Gợi ý trả lời:** Có 4 hạn chế đã xác định rõ: (1) DOCX gán ảnh tuần tự 1-1 theo chỉ số câu thay vì theo vị trí thẻ `<w:drawing>` trong đoạn văn; (2) Regex `([a-zA-Z])(\d+)` trong `normalize_extracted_text` làm biến dạng công thức Hóa như `H2O` thành `H^{2}O`; (3) Chưa hỗ trợ MathType OLE và chưa gắn được ảnh riêng vào từng phương án A/B/C/D; (4) Giới hạn dung lượng 1 MB khá chật với PDF scan. Khắc phục bằng cách đọc ảnh theo vị trí XML run trong DOCX, bỏ regex lũy thừa tổng quát và hỗ trợ nén ảnh trước khi upload.
- **File liên quan:** `backend/app/modules/exercise/services/import_parser_service.py:242,1240-1243,1534-1537`, `exercises.py:319`.

---

## Nhóm 7: Radar năng lực & Chấm điểm (4 câu)

### Câu 29. Hệ thống chấm điểm câu hỏi Đúng/Sai (Phần II) theo quy định thi tốt nghiệp THPT 2025 như thế nào?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** Quy chế điểm 2025 Bộ GD&ĐT.
- **Gợi ý trả lời:** `GradingService` đặt trọng số 3 phần là `MultipleChoice: 3.0`, `TrueFalse: 4.0`, `ShortAnswer: 3.0` rồi chuẩn hóa tổng về thang 10. Riêng câu Đúng/Sai có 4 ý `a, b, c, d`, hệ thống áp dụng chính xác bảng điểm `TF_PARTIAL = {0: 0.0, 1: 0.1, 2: 0.25, 3: 0.5, 4: 1.0}` nhân với điểm tối đa của câu đó.
- **File liên quan:** `backend/app/modules/exercise/services/grading_service.py:17-35,124-166`.

### Câu 30. Biểu đồ Radar 6 môn của Giáo viên chủ nhiệm lấy dữ liệu từ đâu?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** SQL Aggregation (`AVG`), Cohort comparison.
- **Gợi ý trả lời:** `LearningQualityService.get_homeroom_learning_quality()` truy vấn trực tiếp `AVG(StudentExerciseAttempt.score)` từ bảng `student_exercise_attempts` trong năm học hiện tại (loại bài xóa mềm và bài AI cá nhân `owner_student_id IS NULL`) cho 6 môn cố định, so sánh trung bình lớp chủ nhiệm với trung bình tất cả các lớp cùng khối (lọc tên lớp theo regex khối).
- **File liên quan:** `backend/app/modules/exercise/services/learning_quality_service.py:20-194`.

### Câu 31. Tại sao kết quả kiểm toán chỉ ra Radar học sinh và Nhận xét AI hiện chưa hoàn thiện thực sự?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** Honesty in technical audit, Mock vs Production code.
- **Gợi ý trả lời:** Kiểm tra mã nguồn cho thấy 3 điểm chưa hoàn thiện: (1) `student_dashboard.py:115-163` đang trả điểm cứng `default_scores` cho Radar 6 môn và 2 đoạn nhận xét cố định ("Thầy Long", "Cô Trang"); (2) `StudentSubjectRadarDetailCard.jsx:510-580` tính 3 trục Nhận biết/Thông hiểu/Vận dụng bằng nhân hệ số `1.05 / 1.0 / 0.95` từ điểm trung bình môn thay vì thống kê câu hỏi; (3) `assignment_service.py:749-763` bị lỗi thiếu chuỗi `"nhanbiet"`/`"thonghieu"`/`"vandung"` nên rơi về chia đều `idx % 3`. Em báo cáo trung thực để tập trung nối dữ liệu thật từ `CognitiveAnalysis` và tích hợp LLM nhận xét ở giai đoạn kế tiếp.
- **File liên quan:** `student_dashboard.py:115-163`, `StudentSubjectRadarDetailCard.jsx:510-580`, `assignment_service.py:749-763`, `GradingFeedbackModal.jsx:286-293`.

### Câu 32. Sự khác nhau giữa "Phân tích điểm số" và "Đánh giá năng lực thực sự" là gì?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Educational Measurement, Competency-based assessment.
- **Gợi ý trả lời:** Phân tích điểm số chỉ cho biết học sinh được bao nhiêu điểm tổng (ví dụ 7.5 môn Toán) — điều hệ thống đã làm tốt ở cấp lớp chủ nhiệm. Đánh giá năng lực thực sự phải bóc tách được học sinh sai ở **chuyên đề kiến thức nào** (ví dụ Tích phân hay Xác suất) và **mức độ tư duy nào** (Biết/Hiểu/Vận dụng) qua nhiều bài làm theo thời gian, từ đó tự động đề xuất bài tập bổ trợ đúng lỗ hổng kiến thức.
- **File liên quan:** `learning_quality_service.py`, `assignment_service.py:748-900`.

---

## Nhóm 8: Bảo mật & Chống gian lận (5 câu)

### Câu 33. Mật khẩu người dùng được bảo vệ như thế nào trong Database?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** Cryptographic Hashing, Bcrypt, Salt.
- **Gợi ý trả lời:** Mật khẩu không bao giờ lưu dạng văn bản rõ mà được băm một chiều bằng thuật toán **Bcrypt** qua `passlib` (`security.py:21-26`), mỗi mật khẩu có salt ngẫu nhiên riêng nên hai người đặt mật khẩu giống nhau vẫn có mã băm khác nhau. Đồng thời có cơ chế khóa 5 phút nếu nhập sai 5 lần trong 5 phút (`rate_limit.py`).
- **File liên quan:** `backend/app/core/security.py:21-26`, `backend/app/core/rate_limit.py`.

### Câu 34. Hệ thống phân quyền RBAC + Row-level Scoping hoạt động như thế nào?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** RBAC, Permission Overrides, Row-level security.
- **Gợi ý trả lời:** Hệ thống kiểm tra 3 tầng: (1) Vai trò (`require_roles`); (2) Quyền chi tiết (`require_perm`) tính theo công thức `(Quyền của Vai trò | Quyền cấp riêng allow) - Quyền cấm riêng deny`; (3) Phạm vi dữ liệu theo hàng (`scoping.py`, `access_policy.py`), ví dụ giáo viên chỉ được giao bài cho lớp có bản ghi trong `teacher_subjects` hoặc là giáo viên chủ nhiệm lớp đó.
- **File liên quan:** `backend/app/modules/auth/dependencies.py`, `permission_service.py:44-62`, `academic/scoping.py`, `auth/access_policy.py`.

### Câu 35. Làm sao bảo vệ các API Key của Mistral và Gemini không bị rò rỉ ra Frontend hay file log?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** Server-side secrets, Log redaction.
- **Gợi ý trả lời:** Toàn bộ lời gọi AI đều thực hiện ở Backend; Frontend tuyệt đối không giữ API Key. Khóa đọc từ biến môi trường (`.env` bị cấm đưa lên Git), khi khởi động `_mask_key()` (`main.py:58-72`) chỉ in độ dài chuỗi, và API Admin Settings chỉ trả chuỗi ẩn `••••••••••••`.
- **File liên quan:** `backend/app/main.py:58-72`, `backend/app/modules/admin/routers/settings.py:131-157`.

### Câu 36. Chế độ thi có giới hạn (`useExamLockdown.js`) bảo vệ được những gì và không bảo vệ được những gì?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Browser APIs (Fullscreen, Visibility, Screen), Client vs Server trust.
- **Gợi ý trả lời:** Trình duyệt bật khóa toàn màn hình, phát hiện đa màn hình (`window.screen.isExtended`), chặn chuột phải/copy/paste/DevTools và cảnh báo khi chuyển tab (`visibilitychange`/`blur`). Tuy nhiên, em thẳng thắn nhìn nhận 4 lỗ hổng: vi phạm chưa được gửi về lưu DB, đồng hồ đếm ngược dừng ở `0` chưa tự nộp bài, bấm F5 bị reset đồng hồ client, và Backend chưa kiểm tra `now - attempt.start_time > duration_minutes`.
- **File liên quan:** `frontend/src/hooks/useExamLockdown.js`, `StudentExerciseTakingPage.jsx:626-770`, `attempt_service.py:186-195`.

### Câu 37. Những lỗ hổng bảo mật nào cần vá ngay trước khi triển khai đại trà ở trường học?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** CORS, JWT lifecycle, Soft-delete auth check.
- **Gợi ý trả lời:** Cần vá 4 điểm đã phát hiện: (1) Thu hẹp `CORSMiddleware` bỏ `"*"` khi bật `allow_credentials=True`; (2) Bổ sung kiểm tra `status == "DELETED"` trong `ensure_active_user()`; (3) Xóa nhánh thử lại `password_plain.capitalize()` trong `auth_service.py:82-84`; (4) Không cho phép chạy production với fallback `SECRET_KEY` mặc định và thêm CAPTCHA/IP rate limit cho `/register`.
- **File liên quan:** `backend/app/main.py:250-257`, `auth/dependencies.py:83-98`, `auth_service.py:82-84`, `security.py:29`.

---

## Nhóm 9: Kiểm thử (3 câu)

### Câu 38. Dự án đã thực hiện những loại kiểm thử tự động nào?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** Unit Test, Integration Test, E2E Test.
- **Gợi ý trả lời:** Backend có **74 tệp `pytest` với 518 test case** phủ từ bảo mật, RBAC, lớp học, chấm điểm, xuất PDF, bóc tách đề đến RAG. Frontend có **5 bộ kịch bản Playwright E2E** chạy trên trình duyệt Chromium thật (`admin`, `teacher`, `student`) và **5 tệp Node self-check** kiểm tra hàm xử lý công thức toán & bảng Markdown.
- **File liên quan:** `backend/tests/`, `frontend/e2e/`, `frontend/package.json:8-11`.

### Câu 39. Tại sao trong file CI (`.github/workflows/ci.yml`) lại có 3 bài test chấm điểm bị bỏ qua (`deselect`)?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** CI/CD hygiene, Grading logic.
- **Gợi ý trả lời:** Trong `ci.yml:27-31`, 3 test về chấm điểm câu Trả lời ngắn (`test_full_attempt_lifecycle_and_grading`, `test_short_answer_pending_manual_grade`, `test_all_short_answer_score_is_null`) bị tạm bỏ qua do `GradingService` đã nâng cấp tự động chấm số thực cho câu Trả lời ngắn nhưng vẫn giữ cờ `pending_manual_grade`, làm lệch kỳ vọng `score is None` của bộ test cũ. Cần cập nhật lại 3 test này khớp đặc tả mới thay vì bỏ qua.
- **File liên quan:** `.github/workflows/ci.yml:27-31`, `backend/app/modules/exercise/services/grading_service.py:168-192`.

### Câu 40. Hạn chế của việc chạy toàn bộ test Backend trên SQLite in-memory là gì?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** SQLite vs PostgreSQL dialect differences.
- **Gợi ý trả lời:** SQLite không có extension `pgvector`, không có `TSVECTOR`/`GIN` và không có `unaccent`, nên `conftest.py` không kiểm thử được các câu SQL RAG lai thực tế và không kiểm thử được độ tương thích của 28 file migration Alembic. Dù đã cài sẵn `testcontainers[postgresql]` trong `requirements-dev.txt`, cần kích hoạt thêm 1 job CI chạy trên PostgreSQL thật.
- **File liên quan:** `backend/tests/conftest.py:46`, `backend/requirements-dev.txt`.

---

## Nhóm 10: Tính sáng tạo và Khả năng mở rộng (3 câu)

### Câu 41. Điểm sáng tạo kỹ thuật nổi bật nhất của sản phẩm so với các nền tảng làm bài tập thông thường (như Azota, Google Forms) là gì?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Hybrid RAG, Multimodal Parsing, MoET 2025 format.
- **Gợi ý trả lời:** Có 3 điểm khác biệt rõ rệt: (1) **Hybrid RAG gắn chặt kho 41 SGK lớp 10–12 + tài liệu riêng của giáo viên** giúp sinh đề chuẩn 3 phần thi THPT 2025 kèm trích dẫn nguồn; (2) **Pipeline bóc tách PDF lai** kết hợp PyMuPDF cắt hình minh họa + Vision LLM NDJSON streaming + Verbatim Guard chống AI bịa chữ; (3) **Chấm điểm tự động chuẩn thang 2025** (tính điểm từng phần 0.1/0.25/0.5/1.0 cho câu Đúng/Sai) và **trình soạn thảo công thức Toán học trực quan** (TipTap + MathLive + KaTeX).
- **File liên quan:** `rag_retrieval_service.py`, `import_parser_service.py`, `grading_service.py`, `MathTextEditor.jsx`.

### Câu 42. Nếu toàn tỉnh (ví dụ 10.000 học sinh) cùng sử dụng hệ thống, những nút thắt cổ chai (bottleneck) nào sẽ xảy ra đầu tiên?
- **Mức độ khó:** Khó
- **Kiến thức cần có:** Horizontal Scaling, Redis, Message Queue, Connection Pooling.
- **Gợi ý trả lời:** Có 4 nút thắt: (1) `BoundedSemaphore`, `rate_limit.py` và cache quyền đang lưu trên **RAM của 1 tiến trình** nên không chia sẻ được khi nhân bản nhiều worker/server; (2) `BackgroundTasks` nạp tài liệu RAG chạy ngay trong tiến trình web thay vì hàng đợi tác vụ rời; (3) `LocalStorage` không dùng chung được giữa nhiều máy chủ; (4) Giới hạn rate limit từ Mistral/Gemini API. Hướng mở rộng: chuyển sang **Redis** (rate limit, cache, Celery/RQ queue), bật **Cloudflare R2** (đã có sẵn code) và đặt PgBouncer trước PostgreSQL.
- **File liên quan:** `resource_limits.py`, `rate_limit.py`, `storage.py`, `docker-compose.yml`.

### Câu 43. Làm sao mở rộng hệ thống để biến "phân tích điểm số" thành "lộ trình học tập cá nhân hóa bằng AI" thực thụ?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Knowledge Tagging, Automated Remediation.
- **Gợi ý trả lời:** (1) Lưu `source_ref` / `chuong` (hiện đã có trong output AI nhưng chưa lưu xuống cột DB) vào bảng `questions`; (2) Sửa lỗi mapping `"NhanBiet"` trong `assignment_service.py` và nối dữ liệu thật ra Radar 3 trục; (3) Khi học sinh nộp bài, thống kê các chương/mức độ có tỷ lệ sai cao $\rightarrow$ tự động gọi `AiExerciseService.generate_for_student()` sinh ngay bộ bài tập bổ trợ trúng chương yếu kèm nhận xét từ LLM.
- **File liên quan:** `ai_exercise_service.py:226-237`, `assignment_service.py:749-763`, `student_dashboard.py`.

---

## Nhóm 11: Mức độ độc lập của người nghiên cứu (2 câu)

### Câu 44. Quy mô dự án khá lớn (24 bảng DB, 22 router, Hybrid RAG, Vision OCR). Em đã tự thực hiện và làm chủ hệ thống như thế nào, đặc biệt khi có sử dụng công cụ hỗ trợ lập trình hiện đại?
- **Mức độ khó:** Trung bình
- **Kiến thức cần có:** Vai trò kiến trúc sư / kiểm chứng kỹ thuật, tính trung thực khoa học.
- **Gợi ý trả lời:** Em trực tiếp xác định bài toán thực tiễn của giáo viên/học sinh THPT theo chương trình mới 2025, thiết kế luồng nghiệp vụ, lựa chọn công nghệ phù hợp ngân sách RAM 5 GB, kiểm thử và kiểm toán lại từng module trong mã nguồn. Dù có tận dụng công cụ hỗ trợ lập trình để tăng tốc viết mã lặp lại, em hiểu rõ cách vận hành của từng thành phần — minh chứng là em chỉ ra được chính xác cả những phần đã hoàn thiện (Hybrid RAG, bóc tách PDF, chấm điểm 2025) lẫn những lỗi cụ thể còn tồn tại trong code (lỗi mapping `NhanBiet`, Radar học sinh còn mock, đồng hồ thi chưa kiểm tra ở server).
- **File liên quan:** Toàn bộ bộ hồ sơ `TECHNICAL_DEFENSE_REPORT/`.

### Câu 45. Nếu Hội đồng yêu cầu em mở ngay một file code bất kỳ để giải thích một luồng dữ liệu trực tiếp (Live Code Walkthrough), em tự tin chọn luồng nào nhất và sẽ mở những file nào?
- **Mức độ khó:** Dễ
- **Kiến thức cần có:** Nắm chắc vị trí file cốt lõi.
- **Gợi ý trả lời:** Em tự tin trình bày luồng **Tạo bài tập AI có Hybrid RAG** qua đúng 4 tệp theo thứ tự chạy: (1) `frontend/src/components/exercises/CreateExerciseModal.jsx` (thu thập ma trận câu hỏi & tài liệu), (2) `backend/app/modules/exercise/services/rag_retrieval_service.py` (hàm `_hybrid` chạy `pgvector` HNSW + FTS + RRF), (3) `backend/app/modules/exercise/services/ai_generator_service.py` (chống Prompt Injection, gọi Mistral/Gemini song song 3 phần, kiểm duyệt JSON), và (4) `backend/models/models.py` (cấu trúc bảng `exercises`, `questions`, `chunks`).
- **File liên quan:** 4 tệp nêu trên.
