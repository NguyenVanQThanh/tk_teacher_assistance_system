# 08. TECHNICAL DEFENSE STUDY GUIDE (TÀI LIỆU ÔN TẬP BẢO VỆ DỰ ÁN KHKT)

> **Mục tiêu:** Giúp học sinh lớp 12 nắm vững bản chất, giải thích mạch lạc và bảo vệ trung thực toàn bộ kiến trúc, công nghệ và mã nguồn thực tế của hệ thống **SmartLMS** trước Hội đồng giám khảo KHKT.

---

## A. Tổng quan kiến trúc website (System Architecture)

1. **Định nghĩa dễ hiểu:** Kiến trúc hệ thống là "bản vẽ thiết kế ngôi nhà" quy định website gồm những bộ phận nào (Giao diện, Máy chủ xử lý, Cơ sở dữ liệu, AI bên ngoài, Lưu trữ tệp) và chúng nói chuyện với nhau ra sao.
2. **Vai trò trong website của bạn:** Tách biệt rõ phần hiển thị cho người dùng (Frontend), phần xử lý nghiệp vụ và bảo mật (Backend) và phần lưu dữ liệu (PostgreSQL), giúp nhiều giáo viên và học sinh truy cập cùng lúc ổn định trong giới hạn 5 GB RAM.
3. **Cách hoạt động trong source code thực tế:** Áp dụng mô hình **Modular Monolith** (một ứng dụng Backend duy nhất `backend/app/main.py` nhưng chia gọn thành 7 module `auth`, `academic`, `exercise`, `document`, `admin`, `monitoring`, `notification`) kết hợp React SPA ở `frontend/src/`, đóng gói bằng `docker-compose.yml`, đi qua Nginx và Cloudflare Tunnel khi chạy thật.
4. **Ví dụ cụ thể từ dự án:** Để tránh tràn RAM (OOM-kill) khi nhiều người bấm tạo đề AI hoặc xuất PDF cùng lúc, `backend/app/core/resource_limits.py` đặt các "cổng chặn" **Semaphore** (`AI_GENERATE=4`, `IMPORT=2`, `PDF_EXPORT=2`, `ETL=1`).
5. **Thuật ngữ chuyên ngành cần nhớ:** `Client-Server`, `SPA (Single Page Application)`, `Modular Monolith`, `Reverse Proxy (Nginx)`, `Concurrency / Semaphore`, `Containerization (Docker)`.
6. **Câu hỏi giám khảo có thể hỏi:** *"Tại sao em chọn Modular Monolith thay vì Microservices?"*
7. **Gợi ý trả lời ngắn gọn, chính xác:** *"Với quy mô dự án cấp trường và ngân sách phần cứng giới hạn dưới 5 GB RAM, Modular Monolith giúp em vẫn tách biệt rõ ràng 7 phân hệ nghiệp vụ trong code, dễ bảo trì, giao dịch cơ sở dữ liệu đơn giản và không tốn chi phí tài nguyên mạng/RAM để chạy hàng chục server rời như Microservices."*
8. **Kiến thức cần học sâu hơn:** Cách hoạt động của HTTP Request/Response, vai trò của Reverse Proxy, và cách tính toán tài nguyên RAM/Connection Pool.

---

## B. Technology Stack (Bộ công nghệ)

1. **Định nghĩa dễ hiểu:** Technology Stack là "bộ đồ nghề" gồm các ngôn ngữ lập trình, framework và thư viện được chọn để xây dựng từng phần của website.
2. **Vai trò trong website của bạn:** Mỗi công cụ giải quyết đúng một bài toán: Python mạnh về AI & xử lý PDF/DOCX; React mạnh về giao diện tương tác toán học; PostgreSQL + `pgvector` vừa lưu dữ liệu quan hệ vừa tìm kiếm vector AI.
3. **Cách hoạt động trong source code thực tế:** Backend dùng Python 3.11 + FastAPI + SQLAlchemy 2.0 + Alembic (`backend/requirements.txt`); Frontend dùng React 18 + Vite 5 + Axios + KaTeX + TipTap + MathLive (`frontend/package.json`); AI dùng Mistral AI SDK và Google GenAI SDK.
4. **Ví dụ cụ thể từ dự án:** Thay vì dựng thêm một Vector Database riêng (như Pinecone hay Qdrant) gây tốn RAM và phức tạp, dự án dùng trực tiếp extension `pgvector` ngay trong PostgreSQL 16 (`pgvector/pgvector:pg16` trong `docker-compose.yml:16`).
5. **Thuật ngữ chuyên ngành cần nhớ:** `Framework vs Library`, `ASGI (Uvicorn)`, `ORM (SQLAlchemy)`, `Bundler (Vite)`, `Extension (pgvector, unaccent)`.
6. **Câu hỏi giám khảo có thể hỏi:** *"Vì sao Backend em chọn FastAPI (Python) mà không dùng Node.js hay PHP?"*
7. **Gợi ý trả lời ngắn gọn, chính xác:** *"Vì dự án có hai bài toán lõi là tích hợp AI/RAG và bóc tách đề thi PDF/DOCX (`python-docx`, `PyMuPDF`, `pypdfium2`, `pdfplumber`, `ReportLab`). Hệ sinh thái Python mạnh vượt trội ở các thư viện này, còn FastAPI cho hiệu năng cao và tự động kiểm tra dữ liệu đầu vào bằng Pydantic."*
8. **Kiến thức cần học sâu hơn:** So sánh FastAPI vs Django/Express, hiểu cơ chế quản lý gói (`requirements.txt`, `package.json`).

---

## C. Frontend (Giao diện người dùng)

1. **Định nghĩa dễ hiểu:** Frontend là toàn bộ những gì giáo viên và học sinh nhìn thấy và bấm vào trên trình duyệt web.
2. **Vai trò trong website của bạn:** Cung cấp 3 cổng làm việc riêng biệt (Giáo viên, Học sinh, Admin), hiển thị công thức toán học sắc nét, cho phép soạn đề trực quan và tổ chức phòng thi toàn màn hình.
3. **Cách hoạt động trong source code thực tế:** `frontend/src/App.jsx` dùng `React.lazy` tải lười 21 trang; `ProtectedRoute.jsx` chặn truy cập sai vai trò; `MathRenderer.jsx` dùng **KaTeX** vẽ công thức; `MathTextEditor.jsx` kết hợp **TipTap** + **MathLive** để soạn công thức; `dataSync.js` đồng bộ dữ liệu giữa các tab trình duyệt qua `BroadcastChannel`.
4. **Ví dụ cụ thể từ dự án:** Khi giáo viên sửa một câu Toán trong `EditExerciseModal.jsx`, `MathFieldNode.jsx` nhúng thẻ `<math-field>` của MathLive ngay giữa dòng chữ, rồi `mathDocSerializer.js` chuyển thành chuỗi `$...$` lưu xuống Backend.
5. **Thuật ngữ chuyên ngành cần nhớ:** `Component`, `State & Context (AuthContext)`, `Code Splitting (React.lazy)`, `Client-side Routing`, `WYSIWYG Editor`, `LaTeX / KaTeX`.
6. **Câu hỏi giám khảo có thể hỏi:** *"Làm sao website hiển thị và cho phép gõ công thức Toán/Lý/Hóa đẹp như Word trên trình duyệt?"*
7. **Gợi ý trả lời ngắn gọn, chính xác:** *"Em tách làm hai lớp: khi hiển thị em dùng **KaTeX** (`MathRenderer.jsx`) vì tốc độ render rất nhanh; khi giáo viên/học sinh cần nhập công thức em tích hợp **MathLive** làm một node tùy biến (`MathFieldNode.jsx`) bên trong trình soạn thảo **TipTap**, sau đó tuần tự hóa về chuẩn LaTeX `$...$`."*
8. **Kiến thức cần học sâu hơn:** Vòng đời React Hooks (`useState`, `useEffect`, `useContext`), DOM và cách trình duyệt lưu `localStorage`/`sessionStorage`.

---

## D. Backend (Máy chủ xử lý nghiệp vụ)

1. **Định nghĩa dễ hiểu:** Backend là "bộ não ẩn phía sau", nơi kiểm tra quyền hạn, tính toán điểm số, gọi AI, đọc tệp PDF/DOCX và giao tiếp với Database.
2. **Vai trò trong website của bạn:** Đảm bảo mọi quy tắc nghiệp vụ (không cho học sinh xem đáp án đề thi, không cho làm quá số lần, chấm điểm chuẩn Bộ GD&ĐT) được thực thi an toàn trên máy chủ.
3. **Cách hoạt động trong source code thực tế:** Mỗi module trong `backend/app/modules/` chia theo kiến trúc phân lớp: **Router** (nhận HTTP) $\rightarrow$ **Schema** (Pydantic kiểm tra dữ liệu) $\rightarrow$ **Service** (xử lý nghiệp vụ) $\rightarrow$ **Repository / Model** (truy vấn DB).
4. **Ví dụ cụ thể từ dự án:** Khi học sinh nộp bài (`PUT /api/v1/attempts/{id}/submit`), `AttemptService.submit_attempt()` gọi `GradingService.grade_attempt()` (`grading_service.py`) tính điểm 3 phần (MCQ 3đ, Đúng/Sai 4đ theo bảng 0.1/0.25/0.5/1.0, Trả lời ngắn 3đ), rồi gọi `redact_for_owner()` để ẩn đáp án nếu là bài `EXAM` chưa mở khóa.
5. **Thuật ngữ chuyên ngành cần nhớ:** `Layered Architecture (Router-Service-Repository)`, `Dependency Injection (Depends)`, `Middleware`, `BackgroundTasks`, `ThreadPoolExecutor`.
6. **Câu hỏi giám khảo có thể hỏi:** *"Khi giáo viên tải file PDF 30 MB lên kho tài liệu, tại sao web không bị treo 2–3 phút chờ AI đọc xong?"*
7. **Gợi ý trả lời ngắn gọn, chính xác:** *"Vì `POST /api/v1/documents/upload` chỉ lưu tệp, tạo bản ghi trạng thái `PENDING` rồi trả phản hồi ngay, đồng thời đẩy hàm `DocumentIngestService.ingest()` vào `BackgroundTasks` của FastAPI để chạy ngầm theo hàng đợi `ETL_SEMAPHORE=1`."*
8. **Kiến thức cần học sâu hơn:** Đồng bộ vs Bất đồng bộ (Sync vs Async/Threadpool) trong FastAPI và xử lý ngoại lệ HTTP.

---

## E. Database (Cơ sở dữ liệu)

1. **Định nghĩa dễ hiểu:** Database là "kho lưu trữ có tổ chức" dạng các bảng liên kết chặt chẽ với nhau, giúp lưu vĩnh viễn thông tin tài khoản, lớp học, đề thi, bài nộp và cả vector kiến thức SGK.
2. **Vai trò trong website của bạn:** Đảm bảo dữ liệu không bị mất, không bị trùng lặp và truy vấn nhanh dù có hàng chục nghìn đoạn văn bản SGK và bài nộp.
3. **Cách hoạt động trong source code thực tế:** Định nghĩa 24 bảng trong `backend/models/models.py` (quản lý lịch sử thay đổi bằng 28 file Alembic trong `backend/alembic/versions/`). Áp dụng **Xóa mềm (Soft Delete)** qua cột `status = 'DELETED'` để không bao giờ mất dấu lịch sử học tập.
4. **Ví dụ cụ thể từ dự án:** Bảng `class_assignments` liên kết 3 bảng `classes`, `exercises`, `users` (`assigned_by`), và dùng thêm cột `owner_student_id` để phân biệt bài tập giao chung cả lớp (`NULL`) với bài tập AI cá nhân của riêng một học sinh.
5. **Thuật ngữ chuyên ngành cần nhớ:** `Primary Key (UUID)`, `Foreign Key`, `Composite Key`, `Soft Delete`, `Transaction / Savepoint`, `Index (B-Tree, GIN, HNSW)`, `Migration (Alembic)`.
6. **Câu hỏi giám khảo có thể hỏi:** *"Tại sao dự án dùng Xóa mềm (Soft Delete) mà không xóa hẳn dòng dữ liệu trong bảng?"*
7. **Gợi ý trả lời ngắn gọn, chính xác:** *"Trong giáo dục, nếu xóa cứng một bài tập hay học sinh thì toàn bộ điểm số, thống kê lịch sử và nhật ký liên quan sẽ bị hỏng hoặc biến mất. Xóa mềm bằng cách đổi `status='DELETED'` vừa giữ toàn vẹn lịch sử, vừa cho phép giáo viên/Admin khôi phục khi lỡ tay xóa nhầm."*
8. **Kiến thức cần học sâu hơn:** Chuẩn hóa dữ liệu (1NF–3NF), khóa ngoại `ON DELETE CASCADE` vs `SET NULL`, và giao dịch ACID.

---

## F. API và Luồng dữ liệu (API & Data Flow)

1. **Định nghĩa dễ hiểu:** API là "bản hợp đồng giao tiếp" quy định Frontend gửi dữ liệu dạng gì lên địa chỉ nào, và Backend trả về kết quả cấu trúc ra sao.
2. **Vai trò trong website của bạn:** Kết nối mượt mà giữa React SPA và FastAPI, hỗ trợ cả thao tác tức thời (REST JSON), đồng bộ dữ liệu mới (SSE & `X-Data-Version`) và tải tệp (PDF/Excel).
3. **Cách hoạt động trong source code thực tế:** 22 router REST dưới `/api/v1/...`; thêm 2 kênh **SSE (`text/event-stream`)** là `/api/v1/sync/stream` và `/api/v1/admin/monitoring/stream`. Mỗi phản hồi `GET` thành công đều gắn header `X-Data-Version` để Frontend biết dữ liệu đã thay đổi.
4. **Ví dụ cụ thể từ dự án:** Khi học sinh mở đề thi, `studentTakingApi.js` có cơ chế **chống gọi trùng (`inFlightTakingRequests`)** và `GET /api/v1/assignments/{id}/taking` trả đề đã được Backend xáo trộn theo `shuffle_seed` và xóa sạch đáp án đúng.
5. **Thuật ngữ chuyên ngành cần nhớ:** `REST API`, `HTTP Methods (GET/POST/PUT/DELETE)`, `HTTP Status Codes (200/201/401/403/409/422/503)`, `SSE (Server-Sent Events)`, `JSON`, `Header`.
6. **Câu hỏi giám khảo có thể hỏi:** *"Hệ thống đồng bộ dữ liệu thời gian thực bằng WebSocket hay công nghệ nào?"*
7. **Gợi ý trả lời ngắn gọn, chính xác:** *"Hệ thống không dùng WebSocket mà dùng kết hợp **Polling nhẹ** (`/api/v1/sync/version`), **Header `X-Data-Version`**, **`BroadcastChannel`** giữa các tab và **SSE (`text/event-stream`)** (đặc biệt cho màn hình giám sát Admin), vì nhu cầu đồng bộ chủ yếu là một chiều từ Server xuống Client nên SSE đơn giản và nhẹ tài nguyên hơn WebSocket."*
8. **Kiến thức cần học sâu hơn:** So sánh Polling, Long Polling, SSE và WebSocket; ý nghĩa các mã lỗi HTTP.

---

## G. AI và Prompt Engineering (Trí tuệ nhân tạo & Hybrid RAG)

1. **Định nghĩa dễ hiểu:** LLM (Mô hình ngôn ngữ lớn) giống như một "gia sư thông minh" biết tạo câu hỏi, nhưng dễ bị "bịa kiến thức" (hallucination). **RAG** là kỹ thuật "mở sách giáo khoa tìm đúng trang rồi mới đưa cho AI ra đề".
2. **Vai trò trong website của bạn:** Tạo sinh đề thi chuẩn 3 phần của Bộ GD&ĐT bám sát 41 đầu SGK lớp 10–12 và tài liệu riêng của giáo viên.
3. **Cách hoạt động trong source code thực tế:**
   - **Hybrid RAG (`rag_retrieval_service.py`):** Chuyển câu hỏi thành vector 1024 chiều bằng `mistral-embed` $\rightarrow$ tìm song song bằng **Vector Cosine (HNSW)** và **Từ khóa toàn văn (GIN FTS)** $\rightarrow$ hợp nhất bằng công thức **RRF (`k=60`)**.
   - **Sinh đề (`ai_generator_service.py`):** Gọi song song 3 phần tới `mistral-large-latest` (dự phòng `gemini-2.5-flash`), lọc thẻ chống **Prompt Injection** (`sanitize_untrusted`), ép xuất JSON theo schema, kiểm duyệt và tự retry tối đa 3 lần.
4. **Ví dụ cụ thể từ dự án:** Máy chủ không tin AI tự gắn nhãn độ khó; thay vào đó `ai_generator_service.py:333-334` gửi danh sách thứ tự mức độ (`NhanBiet`, `ThongHieu`, `VanDung`) rồi tự gán lại theo đúng vị trí slot bằng `zip(valid, slots)`.
5. **Thuật ngữ chuyên ngành cần nhớ:** `LLM`, `Embedding (Vector 1024-dim)`, `Hybrid RAG`, `Cosine Similarity`, `Full-Text Search (TSVECTOR)`, `RRF (Reciprocal Rank Fusion)`, `Structured Output (JSON Schema)`, `Prompt Injection`, `Fallback`.
6. **Câu hỏi giám khảo có thể hỏi:** *"Làm sao em chứng minh hệ thống có RAG thật chứ không phải chỉ gửi câu lệnh suông cho ChatGPT/Gemini?"*
7. **Gợi ý trả lời ngắn gọn, chính xác:** *"Em có thể chỉ trực tiếp 3 bằng chứng trong code: bảng `chunks` và `document_chunks` lưu cột `Vector(1024)` với chỉ mục HNSW (`models.py:167-208`); hàm `_hybrid()` trong `rag_retrieval_service.py:237-287` chạy truy vấn `<=>` kết hợp `to_tsquery` và hợp nhất RRF; và kết quả nguồn SGK/tài liệu được lưu lại trong `Exercise.ai_metadata['sources']` hiển thị trên giao diện."*
8. **Kiến thức cần học sâu hơn:** Bản chất của Embedding & khoảng cách Cosine, tại sao Hybrid Search (Vector + Keyword) tốt hơn chỉ dùng Vector cho tên riêng/công thức.

---

## H. Document Parsing (Bóc tách đề thi DOCX/PDF)

1. **Định nghĩa dễ hiểu:** Là quá trình "số hóa tự động" một tệp đề thi Word hoặc PDF có sẵn thành từng câu hỏi, phương án, hình vẽ và công thức toán tách rời để học sinh làm bài trực tuyến.
2. **Vai trò trong website của bạn:** Tiết kiệm hàng giờ gõ lại đề thủ công cho giáo viên.
3. **Cách hoạt động trong source code thực tế:** Tách 2 nhánh rõ rệt trong `import_parser_service.py`:
   - **DOCX:** Đọc cục bộ bằng `python-docx` + `lxml`, đổi công thức OMML `<m:oMath>` sang LaTeX (`omml_to_latex`) và tách câu bằng Regex.
   - **PDF:** Kết hợp `PyMuPDF` (phân tích tọa độ cột/hình vẽ), `pypdfium2` (render ảnh trang), **Mistral Vision LLM (`mistral-large-4-0`) / Gemini Vision (`gemini-2.5-flash`)** stream từng câu dạng **NDJSON**, kiểm tra độ khớp chữ bằng `verbatim_guard_service` (Dice `< 0.85` $\rightarrow$ bật cờ `needs_review`), cắt hình minh họa và tự giải đáp án còn thiếu (`AnswerSolverService`).
4. **Ví dụ cụ thể từ dự án:** Để tránh AI bị "quên câu" khi đề PDF dài nhiều trang, `exam_sequence_service.py` cắt cửa sổ trượt **2 trang chồng lấn (stride=1)**, sau đó khử trùng theo 160 ký tự đầu và tự gọi retry tối đa 3 lần cho các câu bị thiếu.
5. **Thuật ngữ chuyên ngành cần nhớ:** `Text Extraction`, `Document Parsing`, `OCR vs Multimodal Vision LLM`, `OMML (Office Math Markup Language)`, `NDJSON Streaming`, `Bounding Box`, `Verbatim Guard (Dice Similarity)`.
6. **Câu hỏi giám khảo có thể hỏi:** *"Tại sao em dùng Vision LLM thay vì Tesseract OCR truyền thống cho PDF?"*
7. **Gợi ý trả lời ngắn gọn, chính xác:** *"OCR truyền thống như Tesseract rất yếu khi gặp công thức toán học 2 chiều (phân số, tích phân, ký hiệu hình học) và bố cục 2 cột. Multimodal Vision LLM vừa đọc được ảnh trang PDF vừa phiên âm thẳng công thức sang LaTeX và xuất cấu trúc câu hỏi JSON, kết hợp với PyMuPDF để cắt hình minh họa chính xác."*
8. **Kiến thức cần học sâu hơn:** Cách biểu diễn công thức OMML trong Word XML, điểm yếu thực tế của DOCX parser (lệch ảnh tuần tự, thiếu MathType OLE) để trình bày hướng khắc phục.

---

## I. Learning Analytics và Biểu đồ Radar

1. **Định nghĩa dễ hiểu:** Là việc biến các con số điểm bài làm rời rạc thành biểu đồ trực quan giúp giáo viên và học sinh thấy ngay môn mạnh, môn yếu.
2. **Vai trò trong website của bạn:** Giúp giáo viên chủ nhiệm nắm bắt chất lượng học tập của cả lớp so với toàn khối và giúp học sinh theo dõi kết quả học tập.
3. **Cách hoạt động trong source code thực tế:**
   - **Chấm điểm chuẩn 2025:** `GradingService` tính điểm 3 phần (3–4–3) và chấm từng phần Đúng/Sai (`0.1 / 0.25 / 0.5 / 1.0`).
   - **Radar 6 môn GVCN (Thật):** `LearningQualityService` tính `AVG(score)` từ bảng `student_exercise_attempts` theo lớp vs toàn khối và vẽ bằng SVG thuần trong `RadarChart.jsx`.
   - **Phần còn hạn chế (cần nói trung thực):** Radar 6 môn trên Dashboard Học sinh đang hardcode (`student_dashboard.py:118-145`); Radar 3 trục nhận thức hiện nhân hệ số tổng hợp từ điểm trung bình (`avg * 1.05 / 1.0 / 0.95`), và hàm `get_question_level()` ở Backend đang có lỗi khớp chuỗi `"NhanBiet"`.
4. **Ví dụ cụ thể từ dự án:** Biểu đồ Radar không dùng thư viện nặng (Chart.js/Recharts) mà tự tính tọa độ $(x, y) = (c_x + r\cos\theta, c_y + r\sin\theta)$ bằng thẻ `<svg><polygon /></svg>` trong `RadarChart.jsx`.
5. **Thuật ngữ chuyên ngành cần nhớ:** `Learning Analytics`, `Score Analysis vs Competency Assessment`, `Bloom's Taxonomy (Nhận biết/Thông hiểu/Vận dụng)`, `SVG (Scalable Vector Graphics)`, `Rule-based vs AI-generated Feedback`.
6. **Câu hỏi giám khảo có thể hỏi:** *"Biểu đồ Radar 3 trục Nhận biết – Thông hiểu – Vận dụng của học sinh hiện tính như thế nào?"*
7. **Gợi ý trả lời ngắn gọn, chính xác:** *"Em xin báo cáo trung thực: ở phiên bản hiện tại, chỉ biểu đồ Radar 6 môn của Giáo viên chủ nhiệm là tổng hợp trực tiếp từ điểm thật trong Database. Còn Radar 3 trục nhận thức của học sinh trên giao diện hiện đang ước lượng theo hệ số từ điểm trung bình môn (`1.05 / 1.0 / 0.95`), vì hàm phân loại mức độ ở Backend (`assignment_service.py`) đang gặp lỗi khớp chuỗi CamelCase `NhanBiet`. Đây là hạng mục ưu tiên số 1 em sẽ sửa để nối dữ liệu câu hỏi thật ra biểu đồ."*
8. **Kiến thức cần học sâu hơn:** Mô hình đánh giá năng lực (IRT, Knowledge Tracing) và cách gắn thẻ chuẩn kiến thức (Topic/Skill Tagging) cho câu hỏi.

---

## J. Authentication, Authorization và Security

1. **Định nghĩa dễ hiểu:** **Authentication** là trả lời *"Bạn là ai?"* (đăng nhập); **Authorization** là trả lời *"Bạn được phép làm gì?"* (phân quyền); **Security** là bảo vệ dữ liệu không bị đánh cắp hay gian lận.
2. **Vai trò trong website của bạn:** Bảo vệ tài khoản giáo viên/học sinh, ngăn học sinh xem đáp án đề thi trước giờ hoặc sửa điểm, bảo vệ API Key AI.
3. **Cách hoạt động trong source code thực tế:** Đăng nhập bằng SĐT + mật khẩu băm **Bcrypt** $\rightarrow$ cấp **JWT (`HS256`, 60 phút)**; phân quyền 3 lớp (`require_roles`, `require_perm`, `scoping.py`/`access_policy.py`); chống dò mật khẩu 5 lần sai khóa 5 phút; chế độ phòng thi `useExamLockdown.js` khóa toàn màn hình và cảnh báo chuyển tab phía trình duyệt.
4. **Ví dụ cụ thể từ dự án:** Để mở kênh SSE mà không làm lộ Access Token chính trên URL log, Backend cấp một **Stream Ticket** sống đúng **30 giây** mang nhãn `typ="sse"` (`security.py`) chỉ dùng được cho SSE, không gọi được REST API.
5. **Thuật ngữ chuyên ngành cần nhớ:** `Authentication vs Authorization`, `JWT (JSON Web Token)`, `Bcrypt Password Hashing`, `RBAC`, `Row-level Scoping`, `CORS`, `Brute-force Rate Limiting`, `Client-side Deterrence`.
6. **Câu hỏi giám khảo có thể hỏi:** *"Hệ thống của em có đảm bảo chống gian lận thi cử 100% không?"*
7. **Gợi ý trả lời ngắn gọn, chính xác:** *"Không ạ. Trên nền web không thể chống gian lận tuyệt đối (ví dụ học sinh dùng điện thoại ngoài). Hiện tại hệ thống triển khai lớp răn đe phía trình duyệt (toàn màn hình, phát hiện 2 màn hình, chặn copy/DevTools, cảnh báo chuyển tab) và bảo vệ đề phía server (xáo trộn đề, xóa đáp án trước khi gửi). Ở bước tiếp theo em sẽ bổ sung ghi nhận lịch sử vi phạm về Database và kiểm tra thời gian làm bài trực tiếp trên server."*
8. **Kiến thức cần học sâu hơn:** Lỗ hổng OWASP Top 10 cơ bản (XSS với `localStorage`, CORS misconfiguration, Broken Access Control).

---

## K. Testing và Deployment (Kiểm thử và Triển khai)

1. **Định nghĩa dễ hiểu:** **Testing** là viết chương trình tự động kiểm tra xem code có chạy đúng không; **Deployment** là đưa website từ máy cá nhân lên máy chủ để mọi người truy cập qua Internet.
2. **Vai trò trong website của bạn:** Phát hiện sớm lỗi khi sửa code và giúp triển khai đồng nhất trên mọi máy nhờ Docker.
3. **Cách hoạt động trong source code thực tế:**
   - **Testing:** 74 tệp `pytest` (518 test case) ở `backend/tests/` chạy trên SQLite in-memory; 5 kịch bản **Playwright E2E** ở `frontend/e2e/`; 5 tệp self-check NodeJS.
   - **CI/CD & Deploy:** `.github/workflows/ci.yml` tự chạy pytest + build Frontend; `deploy.yml` build Docker image đẩy lên GHCR rồi SSH qua **Cloudflare Tunnel** chạy `deploy/scripts/remote-deploy.sh` với `deploy/docker-compose.prod.yml`.
4. **Ví dụ cụ thể từ dự án:** Khi container Backend khởi động, `backend/docker/entrypoint.sh` tự động chạy theo đúng thứ tự: `alembic upgrade head` (cập nhật DB) $\rightarrow$ `bootstrap_admin.py` (tạo Admin gốc) $\rightarrow$ `load_sgk.sh` (nạp kho vector 41 SGK) $\rightarrow$ bật `uvicorn`.
5. **Thuật ngữ chuyên ngành cần nhớ:** `Unit Test`, `Integration Test`, `E2E Test (Playwright)`, `CI/CD (GitHub Actions)`, `Docker Image / Container`, `Cloudflare Tunnel`, `Healthcheck`.
6. **Câu hỏi giám khảo có thể hỏi:** *"Bộ kiểm thử Backend của em hiện có hạn chế gì lớn nhất?"*
7. **Gợi ý trả lời ngắn gọn, chính xác:** *"Dù đã có 518 bài test pytest, hiện tại chúng đang chạy trên SQLite trong bộ nhớ nên chưa kiểm thử trực tiếp được truy vấn vector `pgvector` và full-text search trên PostgreSQL thật; đồng thời đang có 3 bài test chấm điểm câu Trả lời ngắn bị tạm bỏ qua trong CI do lệch logic chờ đồng bộ lại."*
8. **Kiến thức cần học sâu hơn:** Cách dùng `testcontainers` chạy pytest với PostgreSQL thật trong CI và quy trình Blue-Green / Rolling Deployment cơ bản.
