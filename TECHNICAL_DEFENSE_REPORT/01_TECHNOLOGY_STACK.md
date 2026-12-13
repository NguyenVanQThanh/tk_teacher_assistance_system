# 01. KIỂM KÊ TOÀN BỘ CÔNG NGHỆ (TECHNOLOGY STACK)

> Mọi công nghệ và phiên bản dưới đây đều được xác minh trực tiếp từ `backend/requirements.txt`, `backend/requirements-dev.txt`, `frontend/package.json`, `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml` và `deploy/`.
>
> **Lưu ý về cấu trúc mã nguồn:** Các thư mục gốc `app/`, `alembic/`, `models/`, `tests/` chỉ còn tệp `.pyc` cũ (`__pycache__`). Mã nguồn đang vận hành thực tế nằm tại `backend/` và `frontend/`.

---

## 1. Ngôn ngữ lập trình (Programming Languages)

| Công nghệ | Phiên bản | Vai trò trong hệ thống | Vị trí sử dụng trong source code | Ví dụ cụ thể trong dự án |
|---|---|---|---|---|
| **Python** | `3.11` (`python:3.11-slim`) | Ngôn ngữ phát triển toàn bộ Backend API, nghiệp vụ, bóc tách tài liệu, tích hợp AI và kiểm thử Backend | `backend/Dockerfile:1`, toàn bộ `backend/app/`, `backend/models/`, `backend/tests/` | Định nghĩa 22 router FastAPI, mô hình ORM trong `backend/models/models.py`, và dịch vụ sinh đề AI `ai_generator_service.py`. |
| **JavaScript (ES Modules / JSX)** | ES2022+ (Node `20-alpine` dev/prod, Node `22` CI) | Ngôn ngữ phát triển toàn bộ giao diện Web (SPA), quản lý trạng thái, gọi API và kiểm thử E2E | `frontend/package.json` (`"type": "module"`), `frontend/src/**/*.jsx`, `*.js`, `*.mjs` | Giao diện làm bài `StudentExerciseTakingPage.jsx`, trình soạn thảo công thức `MathTextEditor.jsx`. |
| **SQL (PostgreSQL dialect)** | PostgreSQL 16 | Truy vấn lai (Hybrid RAG: `pgvector` + `tsvector`), kích hoạt extension, migration | `postgres-init/01_extensions.sql`, `backend/app/modules/exercise/services/rag_retrieval_service.py` | Truy vấn kết hợp khoảng cách cosine `c.embedding <=> CAST(:vec AS vector)` và `to_tsquery('simple', :q)` trong `_hybrid()`. |
| **HTML5 & CSS3** | Chuẩn hiện hành | Cấu trúc trang SPA, định kiểu giao diện thuần (Plain CSS) và vẽ biểu đồ SVG thủ công | `frontend/index.html`, `frontend/src/index.css`, các tệp `*.css` cạnh component | Biến CSS toàn cục trong `frontend/src/index.css` và các component biểu đồ Radar viết bằng thẻ `<svg>` thuần. |

---

## 2. Frontend Framework & Libraries

| Công nghệ | Phiên bản | Vai trò trong hệ thống | Vị trí sử dụng | Ví dụ cụ thể |
|---|---|---|---|---|
| **React** | `18.3.1` | Thư viện xây dựng giao diện người dùng dạng thành phần (Component-based SPA) | `frontend/package.json:26`, `frontend/src/main.jsx`, `App.jsx` | Sử dụng `React.lazy` để tách mã (code-splitting) 21 trang và `AuthContext` (`AuthContext.jsx`) quản lý phiên đăng nhập. |
| **React DOM** | `18.3.1` | Gắn cây component React vào DOM trình duyệt | `frontend/package.json:27`, `frontend/src/main.jsx` | Khởi tạo gốc ứng dụng bằng `createRoot`. |
| **React Router DOM** | `6.23.1` | Điều hướng phía client (Client-side Routing) và phân nhánh layout theo vai trò | `frontend/package.json:28`, `frontend/src/App.jsx`, `ProtectedRoute.jsx` | Điều hướng các nhóm route `/teacher/*` (10 trang), `/student/*` (3 trang), `/admin/*` (8 trang) và trang làm bài toàn màn hình `/student/exercises/:exerciseId/taking`. |
| **Vite** | `5.2.11` (`@vitejs/plugin-react` `^4.3.0`) | Công cụ đóng gói (Bundler) và máy chủ phát triển (Dev Server) tốc độ cao | `frontend/package.json:34-35`, `frontend/vite.config.js` | Proxy đường dẫn `/api` sang `http://backend:8000` khi chạy dev ở cổng `3000`, build bản production cho Nginx/preview. |
| **Axios** | `^1.7.2` | Thư viện gửi yêu cầu HTTP (HTTP Client) với cơ chế Interceptor | `frontend/package.json:22`, `frontend/src/services/api.js`, `studentTakingApi.js` | Tự động gắn header `Authorization: Bearer <token>`, tự xóa phiên khi gặp lỗi `401`, và đọc header `X-Data-Version` để đồng bộ dữ liệu liên tab. |

---

## 3. Backend Framework & Runtime

| Công nghệ | Phiên bản | Vai trò trong hệ thống | Vị trí sử dụng | Ví dụ cụ thể |
|---|---|---|---|---|
| **FastAPI** | `>=0.110.0` | Framework xây dựng REST API & SSE, tự động kiểm tra kiểu dữ liệu (Pydantic) và sinh tài liệu OpenAPI | `backend/requirements.txt:1`, `backend/app/main.py`, 22 file router trong `backend/app/modules/*/routers/` | Đăng ký 22 router dưới tiền tố `/api/v1/...`, dùng `Depends(require_roles(...))` và `BackgroundTasks` cho tác vụ nạp tài liệu RAG. |
| **Uvicorn** | `>=0.28.0` | Máy chủ ASGI (ASGI Server) chạy ứng dụng FastAPI | `backend/requirements.txt:2`, `docker-compose.yml:85` | Khởi chạy `uvicorn app.main:app --host 0.0.0.0 --port 8000 --limit-concurrency 128` để giới hạn kết nối đồng thời (bao gồm SSE). |
| **Pydantic (v2)** | Đi kèm FastAPI | Kiểm tra dữ liệu đầu vào/đầu ra (Request/Response Schema Validation) | `backend/app/modules/*/schemas.py` | Kiểm tra số điện thoại Việt Nam `^0\d{9}$` trong `LoginRequest` (`auth/schemas.py:13-28`), kiểm tra ma trận mức độ nhận thức `AiPartMatrix` (`exercise/schemas.py:619-623`). |
| **HTTPX** | `>=0.27.0` | HTTP Client gọi trực tiếp API của Mistral AI (REST & SSE streaming) | `backend/requirements.txt`, `mistral_vision_parser_service.py`, `document_ingest_service.py`, `answer_solver_service.py` | Dùng `httpx.Client.stream(...)` để nhận từng dòng NDJSON từ Mistral VLM khi bóc tách đề PDF, tránh mất toàn bộ kết quả nếu bị cắt token. |
| **python-multipart** | `>=0.0.9` | Phân tích dữ liệu `multipart/form-data` khi tải tệp lên | `backend/requirements.txt`, `documents.py`, `exercises.py`, `ai_generation.py` | Nhận tệp đề thi `.docx`/`.pdf` tại `POST /api/v1/exercises/{id}/questions/import` và tài liệu học tập tại `POST /api/v1/documents/upload`. |
| **python-dotenv** | `>=1.0.1` | Nạp biến môi trường vào tiến trình Python | `backend/app/main.py:30`, `gemini_vision_parser_service.py:80` | Nạp cấu hình kết nối DB và API key từ môi trường khi khởi chạy ứng dụng. |

---

## 4. Database, ORM & Vector Search

| Công nghệ | Phiên bản | Vai trò trong hệ thống | Vị trí sử dụng | Ví dụ cụ thể |
|---|---|---|---|---|
| **PostgreSQL** | `16` (`pgvector/pgvector:pg16`) | Hệ quản trị cơ sở dữ liệu quan hệ (RDBMS) chính, hỗ trợ `JSONB`, `TSVECTOR` (Full-Text Search) và `unaccent` | `docker-compose.yml:16`, `postgres-init/01_extensions.sql`, `backend/app/core/database.py` | Lưu trữ toàn bộ 24 bảng nghiệp vụ, tìm kiếm toàn văn tiếng Việt bằng `to_tsvector('simple', ...)` và đánh chỉ mục GIN. |
| **pgvector** | Extension PG16 + Python `pgvector>=0.3.0` | Mở rộng lưu trữ và tìm kiếm vector tương đồng (Vector Similarity Search) ngay trong PostgreSQL | `postgres-init/01_extensions.sql`, `backend/models/models.py:173,200`, `rag_retrieval_service.py` | Lưu vector 1024 chiều (`Vector(1024)`) cho bảng `chunks` (SGK) và `document_chunks` (tài liệu GV) kèm chỉ mục HNSW (`vector_cosine_ops`, `m=16, ef_construction=64`). |
| **SQLAlchemy** | `>=2.0.0` | ORM ánh xạ đối tượng Python với bảng SQL, quản lý Connection Pool và Transaction | `backend/requirements.txt`, `backend/app/core/database.py`, `backend/models/models.py` | Khởi tạo Sync Engine với `pool_size=20`, `max_overflow=30`, `statement_timeout=30000ms`, định nghĩa 24 model và listener `check_user_age_by_role`. |
| **psycopg2-binary** | `>=2.9.9` | Driver kết nối Python tới PostgreSQL | `backend/requirements.txt`, `backend/app/core/database.py` | Chuỗi kết nối `postgresql+psycopg2://...` cho SQLAlchemy. |
| **Alembic** | `>=1.13.0` | Công cụ quản lý phiên bản lược đồ cơ sở dữ liệu (Database Migration) | `backend/alembic/`, `backend/alembic/versions/` (28 file migration) | Tự động chạy `alembic upgrade head` trong `backend/docker/entrypoint.sh` khi container khởi động. |

---

## 5. Kiến trúc API (API Architecture)

| Cơ chế | Phiên bản / Chuẩn | Vai trò | Vị trí sử dụng | Ví dụ cụ thể |
|---|---|---|---|---|
| **RESTful JSON API** | HTTP/1.1, OpenAPI 3 (`/api/v1/...`) | Kênh giao tiếp chính giữa React SPA và FastAPI | 22 router trong `backend/app/modules/*/routers/` | CRUD bài tập, giao bài tập, nộp bài, chấm điểm, quản trị người dùng. |
| **Server-Sent Events (SSE)** | `text/event-stream` | Đẩy cập nhật một chiều thời gian thực từ Server xuống Client | `backend/app/modules/exercise/routers/sync.py`, `backend/app/modules/monitoring/router.py` | `GET /api/v1/sync/stream` (đồng bộ phiên bản dữ liệu dùng ticket 30 giây) và `GET /api/v1/admin/monitoring/stream` (đẩy số liệu giám sát hệ thống mỗi 2 giây). |
| **Binary File Streaming** | `StreamingResponse` | Xuất tệp báo cáo PDF, Excel, CSV | `classes.py`, `exercises.py`, `admin/routers/reports.py` | `GET /api/v1/exercises/{id}/export/pdf` xuất đề thi chuẩn Bộ GD&ĐT. |
| **WebSockets** | **Không sử dụng** | Không có trong mã nguồn | — | Hệ thống chọn Polling + `X-Data-Version` + SSE thay cho WebSocket. |

---

## 6. AI Provider, AI Models & SDK

| Công nghệ | Phiên bản / Tên Model | Vai trò trong hệ thống | Vị trí sử dụng | Ví dụ cụ thể |
|---|---|---|---|---|
| **Mistral AI SDK & REST** | `mistralai>=1.0.0` | Nhà cung cấp AI **chính** cho sinh đề, embedding, VLM bóc tách đề, giải đáp án và OCR hình ảnh | `backend/requirements.txt:10`, `ai_generator_service.py`, `rag_retrieval_service.py`, `document_ingest_service.py`, `mistral_vision_parser_service.py`, `answer_solver_service.py` | Dùng `mistral-large-latest` sinh câu hỏi JSON; `mistral-embed` (1024-dim) tạo vector RAG; `mistral-large-4-0` làm VLM bóc tách PDF & giải đáp án; `mistral-ocr-2512` hỗ trợ OCR hình ảnh/bảng. |
| **Google Gemini SDK** | `google-genai>=0.1.0` | Nhà cung cấp AI **dự phòng** (fallback) cho sinh đề & bóc tách đề, và **chính** cho mở rộng truy vấn RAG (Query Expansion) | `backend/requirements.txt:11`, `ai_generator_service.py:338-394`, `gemini_vision_parser_service.py`, `rag_retrieval_service.py:203-217` | Dùng `gemini-2.5-flash` (`api_version="v1beta"`) với `response_schema` khi Mistral lỗi, và mở rộng 1 truy vấn thành tối đa 3 truy vấn con trong `expand_query()`. |
| **Local PyTorch / OpenAI / Anthropic / Ollama** | **Không sử dụng** | Không chạy mô hình AI cục bộ để giữ RAM dưới 5 GB | `docker-compose.yml:55-56` (`ENABLE_MARKER_PDF=0`) | `marker-pdf` đã bị gỡ khỏi `requirements.txt`; OpenAI chỉ xuất hiện ở màn hình cấu hình Admin giả lập kiểm tra biến môi trường, không gọi thực tế. |

---

## 7. Thư viện xử lý PDF, DOCX, Hình ảnh & Công thức Toán học

| Công nghệ | Phiên bản | Vai trò | Vị trí sử dụng | Ví dụ cụ thể |
|---|---|---|---|---|
| **python-docx** (+ `lxml`) | `>=1.1.0` | Đọc cấu trúc XML tệp `.docx` (đoạn văn, bảng, ảnh nhúng, công thức OMML) | `import_parser_service.py`, `document_ingest_service.py` | Chuyển đổi thẻ `<m:oMath>` (OMML) sang LaTeX trong `omml_to_latex()` (`import_parser_service.py:109-166`). |
| **PyMuPDF (`fitz`)** | `>=1.24` | Phân tích bố cục PDF (tọa độ từ, khối văn bản, hình vẽ vector, cắt ảnh hình minh họa) | `pdf_layout_service.py`, `figure_detection_service.py`, `ai_generation.py` | Cắt chính xác hình vẽ minh họa của từng câu hỏi theo bounding box trong `PdfLayoutService.analyze()`. |
| **pypdfium2** | `>=4.30.0` | Render từng trang PDF sang ảnh raster (độ phân giải cao) để gửi VLM OCR | `gemini_vision_parser_service.py:103-116`, `document_ingest_service.py:173-268` | Render trang PDF ở `scale=3.0` (bóc tách đề) và `DPI=200` (nạp tài liệu RAG theo từng trang để tiết kiệm RAM). |
| **pdfplumber** | `>=0.10.0` | Trích xuất văn bản và bảng biểu từ tầng text của PDF (dự phòng cục bộ & đọc bảng đáp án) | `import_parser_service.py` | Đọc bảng ma trận đáp án nhiều mã đề trong `parse_answer_keys()` và dự phòng khi Vision AI thất bại. |
| **Pillow (`PIL`)** | `>=10.0.0` | Xử lý, cắt (crop), kiểm tra kích thước/tỉ lệ và nén ảnh câu hỏi | `import_parser_service.py`, `figure_detection_service.py`, `question_image_service.py` | Loại bỏ vùng cắt lỗi (`<20px` hoặc tỉ lệ `>6:1`) và thu nhỏ ảnh vượt dung lượng cho phép. |
| **ReportLab** & **Matplotlib** | `>=4.0.0`, `>=3.8.0` | Sinh tệp PDF đề thi chuẩn Bộ GD&ĐT và render công thức/đồ họa khi xuất PDF | `backend/app/modules/exercise/services/pdf_export_service.py` | Xuất đề thi có định dạng 3 phần, bảo vệ bằng `PDF_EXPORT_SEMAPHORE` (tối đa 2 tiến trình song song). |
| **openpyxl** | `>=3.1.0` | Đọc và ghi tệp Excel `.xlsx` | `document_ingest_service.py:304-320`, `academic/routers/enrollments.py`, `admin/routers/users.py` | Nhập danh sách học sinh/người dùng hàng loạt từ Excel và chuyển bảng tính Excel sang Markdown khi nạp tài liệu RAG. |
| **KaTeX** | `^0.18.5` | Hiển thị (render) công thức toán học LaTeX siêu nhanh trên trình duyệt | `frontend/src/components/common/MathRenderer.jsx`, `QuestionContentView.jsx` | Chuẩn hóa chuỗi văn bản tiếng Việt pha lẫn `$...$` / `$$...$$` và hiển thị công thức toán, lý, hóa sắc nét. |
| **TipTap** | `3.32.0` (`@tiptap/react`, `core`, `pm`, ...) | Trình soạn thảo văn bản giàu định dạng (WYSIWYG Rich Text Editor) cho giáo viên & học sinh | `frontend/src/components/common/MathTextEditor.jsx`, `EditExerciseModal.jsx` | Soạn thảo câu hỏi có xen kẽ công thức toán, hình ảnh nội tuyến (`InlineImage`) và bảng Markdown (`mathDocSerializer.js`). |
| **MathLive** | `0.111.1` | Ô nhập công thức toán học trực quan (`<math-field>`) nhúng vào TipTap | `frontend/src/components/common/MathFieldNode.jsx` | Cho phép giáo viên và học sinh gõ phân số, căn thức, tích phân trực quan rồi xuất ngược thành chuỗi LaTeX. |

---

## 8. Authentication, Authorization & Lưu trữ tệp (Storage)

| Công nghệ | Phiên bản | Vai trò | Vị trí sử dụng | Ví dụ cụ thể |
|---|---|---|---|---|
| **python-jose (`cryptography`)** | `>=3.3.0` | Ký và xác thực JWT (`HS256`) cho Access Token (60 phút) và SSE Stream Ticket (30 giây) | `backend/app/core/security.py`, `backend/app/modules/auth/dependencies.py` | `create_access_token()` và `create_stream_ticket()` phân biệt bằng claim `typ="sse"`. |
| **passlib + bcrypt** | `>=1.7.4`, `>=4.0.1` | Băm mật khẩu một chiều (Password Hashing) chống lộ mật khẩu gốc | `backend/app/core/security.py:21-26` | `CryptContext(schemes=["bcrypt"])` có xử lý cắt mật khẩu >72 byte để tương thích `bcrypt>=4.0`. |
| **RBAC + Row-level Scoping** | Tự xây dựng | Phân quyền theo vai trò (`Admin`, `Teacher`, `HomeroomTeacher`, `Student`), quyền chi tiết (`allow`/`deny`) và phạm vi lớp/môn | `auth/dependencies.py`, `auth/services/permission_service.py`, `auth/access_policy.py`, `academic/scoping.py` | Tính quyền hiệu lực: `(RolePermissions | UserAllow) - UserDeny` và kiểm tra giáo viên có dạy lớp đó không trước khi cho giao bài. |
| **LocalStorage / Cloudflare R2 (`boto3`)** | `boto3>=1.34` | Lưu trữ tệp tải lên (tài liệu, ảnh câu hỏi, ảnh SGK) | `backend/app/core/storage.py` | Mặc định dùng `LocalStorage` (`uploads/` có chống path traversal); khi đặt `STORAGE_BACKEND=r2` tự chuyển sang Cloudflare R2 qua S3v4 API. |

---

## 9. CSS, UI Components & Biểu đồ Radar

| Công nghệ | Phiên bản | Vai trò | Vị trí sử dụng | Ví dụ cụ thể |
|---|---|---|---|---|
| **Plain CSS (CSS thuần)** | CSS3 | Định kiểu toàn bộ giao diện (không dùng Tailwind, MUI hay Ant Design) | `frontend/src/index.css` và các file `.css` đi kèm từng component | Quản lý biến màu sắc, responsive layout và chế độ hiển thị bài thi toàn màn hình. |
| **lucide-react** | `^0.383.0` | Bộ biểu tượng vector (Icon Library) | Toàn bộ `frontend/src/pages/` và `components/` | Biểu tượng đồng hồ đếm ngược, cờ đánh dấu câu hỏi, cảnh báo khóa toàn màn hình, chuông thông báo. |
| **Custom SVG Charts** | Tự xây dựng (không dùng Chart.js / Recharts) | Vẽ biểu đồ Radar 6 trục môn học và Radar 3 trục mức độ nhận thức | `frontend/src/components/teacher/RadarChart.jsx`, `student/StudentRadarCard.jsx`, `student/StudentSubjectRadarDetailCard.jsx` | Tự tính tọa độ lượng giác (`Math.cos`, `Math.sin`) vẽ đa giác mạng nhện `<polygon>` và đường lưới `<line>` trực tiếp bằng SVG. |

---

## 10. Kiểm thử (Testing) & DevOps / Deployment

| Công nghệ | Phiên bản | Vai trò | Vị trí sử dụng | Ví dụ cụ thể |
|---|---|---|---|---|
| **pytest** (+ `pytest-cov`, `pytest-asyncio`, `pytest-mock`) | `>=8.0.0` | Framework kiểm thử đơn vị (Unit) và tích hợp (Integration) cho Backend | `backend/requirements-dev.txt`, `backend/tests/` (74 file, 518 test case) | Chạy trên SQLite in-memory trong `conftest.py` và tự động chạy trong GitHub Actions `ci.yml`. |
| **testcontainers[postgresql]** | `>=4.0.0` | Khai báo trong dev dependencies nhưng **chưa được sử dụng** trong `conftest.py` | `backend/requirements-dev.txt` | Hiện tại toàn bộ test Backend vẫn chạy trên SQLite, chưa chạy trên container Postgres thật. |
| **Playwright** | `^1.63.0` | Kiểm thử đầu-cuối (End-to-End Testing) trên trình duyệt Chromium thật | `frontend/playwright.config.js`, `frontend/e2e/*.spec.js` (5 file) | Mô phỏng luồng đăng nhập và thao tác trên cổng `admin`, `teacher`, `student` tại `http://127.0.0.1:3000`. |
| **Node Self-Check Scripts** | Node 20+ | Kiểm thử đơn vị nhẹ không cần framework cho các hàm tiện ích Frontend | `frontend/package.json:8`, 5 tệp `*.selfcheck.mjs` | Kiểm tra hàm chuyển đổi công thức `mathDocSerializer.selfcheck.mjs` và ánh xạ lỗi `errorMessages.selfcheck.mjs`. |
| **Docker & Docker Compose** | Compose v2 | Đóng gói và vận hành đồng bộ Postgres, Backend, Frontend, Nginx, Cloudflared trong ngân sách **<= 5 GB RAM** | `docker-compose.yml`, `deploy/docker-compose.prod.yml`, `deploy/docker-compose.images.yml` | Giới hạn RAM cứng: Postgres `1536m`, Backend `2560m`, Frontend `1024m`/`896m`, Nginx `128m`, Cloudflared `128m`. |
| **Nginx** | Official container | Reverse Proxy, nén Gzip, cấu hình không buffer cho SSE, cache ảnh tĩnh 7 ngày | `deploy/nginx/nginx.conf` | Đặt `proxy_buffering off` và `proxy_read_timeout 3600s` cho `/api/v1/sync/stream` và `/api/v1/admin/monitoring/stream`. |
| **Cloudflare Tunnel (`cloudflared`)** | `latest` / `2026.5.1` (CI) | Công khai web ra Internet an toàn không cần mở port Router và SSH triển khai tự động | `deploy/docker-compose.prod.yml`, `.github/workflows/deploy.yml` | Kết nối SSH qua Cloudflare Access Service Token để chạy `deploy/scripts/remote-deploy.sh`. |
| **GitHub Actions & GHCR** | GitHub CI/CD | Tự động chạy kiểm thử (`ci.yml`), đóng gói Docker image lên `ghcr.io` và triển khai (`deploy.yml`) | `.github/workflows/ci.yml`, `deploy.yml`, `agent-review.yml` | Mỗi khi push lên `prod`, tự động build 2 image `smartlms-backend` và `smartlms-frontend` rồi cập nhật lên server. |
| **Ruff & Mypy** | `>=0.5.0`, `>=1.10.0` | Khai báo trong `requirements-dev.txt` để kiểm tra cú pháp/kiểu tĩnh nhưng **chưa chạy trong CI** | `backend/requirements-dev.txt` | Chưa có bước gọi `ruff` hay `mypy` trong `.github/workflows/ci.yml`. |
