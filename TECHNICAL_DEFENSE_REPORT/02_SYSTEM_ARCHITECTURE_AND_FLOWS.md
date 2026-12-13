# 02. PHÂN TÍCH KIẾN TRÚC HỆ THỐNG & CÁC LUỒNG NGHIỆP VỤ (SYSTEM ARCHITECTURE & FLOWS)

---

## 1. Tổng quan kiến trúc hệ thống (System Architecture)

Hệ thống **SmartLMS** được thiết kế theo mô hình **Client-Server** kết hợp **Modular Monolith** ở tầng Backend, đóng gói hoàn toàn bằng Docker Compose trong ngân sách bộ nhớ chặt chẽ ($\le 5\text{ GB}$ RAM).

### 1.1 Các thành phần cốt lõi

1. **Frontend (Single Page Application — React + Vite):**
   - Mã nguồn: `frontend/src/`.
   - Chạy tại cổng `3000` (qua Nginx Reverse Proxy trên môi trường production).
   - Chia làm 3 cổng giao diện độc lập theo vai trò (`TeacherLayout`, `StudentLayout`, `AdminLayout`) kèm trang làm bài thi toàn màn hình (`/student/exercises/:exerciseId/taking`).
   - Sử dụng `React.lazy` tách mã 21 trang, `Axios` gắn JWT Bearer Token, và cơ chế đồng bộ liên tab (`dataSync.js`: đọc header `X-Data-Version` + polling `/api/v1/sync/version` + `BroadcastChannel`).
2. **Backend (Modular Monolith — FastAPI + Uvicorn):**
   - Mã nguồn: `backend/app/main.py` và 7 module nghiệp vụ độc lập dưới `backend/app/modules/`:
     - `auth`: Đăng nhập, JWT, RBAC, phân quyền chi tiết và phạm vi dữ liệu.
     - `academic`: Lớp học, Môn học, Ghi danh học sinh, Phân công giảng dạy.
     - `exercise`: Bài tập, Câu hỏi, Giao bài, Làm bài, Chấm điểm, Sinh đề AI, Bóc tách đề, Xuất PDF, Phân tích năng lực, Lịch dạy, Đồng bộ SSE.
     - `document`: Kho tài liệu học tập và luồng nạp RAG nền (background ingestion).
     - `admin`: Quản trị người dùng, vai trò, báo cáo, cài đặt, nhật ký kiểm toán (`audit_logs`).
     - `monitoring`: Thu thập chỉ số độ trễ/lỗi API theo thời gian thực (bộ đệm RAM + ghi định kỳ xuống DB mỗi 5 giây).
     - `notification`: Thông báo giao bài tập và nộp bài.
   - Bảo vệ tài nguyên bằng **Semaphore** (`backend/app/core/resource_limits.py`): giới hạn đồng thời `AI_GENERATE=4`, `IMPORT=2`, `PDF_EXPORT=2`, `ETL=1` để tránh quá tải RAM/CPU (OOM-kill).
3. **Database (PostgreSQL 16 + `pgvector` + `unaccent`):**
   - Một cụm cơ sở dữ liệu duy nhất đảm nhận cả **dữ liệu quan hệ** (24 bảng nghiệp vụ) lẫn **Vector Database & Full-Text Search** cho RAG (`chunks`, `document_chunks` với cột `Vector(1024)` + chỉ mục HNSW và `TSVECTOR` + chỉ mục GIN).
   - SQLAlchemy Connection Pool: `pool_size=20`, `max_overflow=30`, `statement_timeout=30000ms`.
4. **AI Services (External API-only):**
   - Không chạy mô hình AI cục bộ (không PyTorch).
   - Gọi **Mistral AI API** (`mistral-large-latest`, `mistral-large-4-0`, `mistral-embed`, `mistral-ocr-2512`) làm nhà cung cấp chính và **Google Gemini API** (`gemini-2.5-flash`) làm dự phòng & mở rộng truy vấn RAG.
5. **File Storage (Pluggable Storage Abstraction):**
   - Cài đặt trong `backend/app/core/storage.py`.
   - Mặc định dùng **LocalStorage** lưu tại `backend/uploads/` (gồm `documents/`, `questions/`, `sgk_images/`, `documents_figures/`), được phục vụ tĩnh tại `/uploads/questions` và `/sgk-images`.
   - Hỗ trợ chuyển sang **Cloudflare R2** (chuẩn S3v4 qua `boto3`) chỉ bằng biến môi trường `STORAGE_BACKEND=r2`.
6. **Reverse Proxy & Network Edge (Production):**
   - **Nginx** (`deploy/nginx/nginx.conf`) định tuyến `/api/*` sang Backend, tắt buffering cho các luồng SSE, cache ảnh tĩnh 7 ngày, giới hạn kích thước tải lên 50 MB.
   - **Cloudflare Tunnel (`cloudflared`)** phơi bày dịch vụ ra Internet qua HTTPS mà không cần mở cổng mạng nội bộ.

---

## 2. Sơ đồ kiến trúc tổng thể (System Architecture Diagram)

```mermaid
flowchart TB
    subgraph Client["Người dùng (Browser - Giáo viên / Học sinh / Admin)"]
        UI["React 18 SPA (Vite)<br/>KaTeX · TipTap · MathLive · SVG Radar"]
        Sync["DataSync Engine<br/>X-Data-Version · Polling · BroadcastChannel"]
    end

    subgraph Edge["Mạng biên & Proxy (Production)"]
        CF["Cloudflare Tunnel (cloudflared)"]
        NGX["Nginx Reverse Proxy<br/>Gzip · No-buffer SSE · Static Cache"]
    end

    subgraph Backend["FastAPI Modular Monolith (Uvicorn, RAM <= 2.5 GB)"]
        MW["Middleware Stack<br/>CORS -> GZip -> StaticCache -> Monitoring -> X-Data-Version"]
        RTR["22 API Routers (/api/v1/*)<br/>REST JSON · SSE Streams · File Export"]
        SVC["Domain Services<br/>Auth/RBAC · Academic · Exercise/Grading<br/>AI Generator · Hybrid RAG · Doc Parser · Document ETL"]
        SEM["Resource Semaphores<br/>AI:4 · Import:2 · PDF:2 · ETL:1"]
    end

    subgraph Data["Lưu trữ dữ liệu"]
        PG[("PostgreSQL 16 + pgvector<br/>24 bảng nghiệp vụ<br/>HNSW Vector(1024) + GIN TSVector")]
        FS[("File Storage<br/>Local uploads/ hoặc Cloudflare R2")]
        SGK[("sgk_data/<br/>vectors.dump + images.tar")]
    end

    subgraph ExternalAI["Dịch vụ AI bên ngoài (HTTPS)"]
        MIS["Mistral AI API<br/>mistral-large-latest · mistral-large-4-0<br/>mistral-embed · mistral-ocr-2512"]
        GEM["Google Gemini API<br/>gemini-2.5-flash (Fallback & Query Expansion)"]
    end

    UI <-->|"HTTPS / JSON / SSE"| CF
    Sync <-->|"Polling / SSE Ticket"| CF
    CF <--> NGX
    NGX <-->|"Proxy /api/* & /uploads/*"| MW
    MW --> RTR --> SVC
    SVC --- SEM
    SVC <-->|"SQLAlchemy 2.0 (psycopg2)"| PG
    SVC <-->|"storage.py (Local / boto3)"| FS
    SGK -.->|"Startup pg_restore / tar"| PG
    SGK -.->|"Startup extract"| FS
    SVC <-->|"mistralai SDK / httpx"| MIS
    SVC <-->|"google-genai SDK"| GEM
```

---

## 3. Cơ chế giao tiếp giữa các thành phần & Đường đi của một Request

Khi người dùng thực hiện một thao tác trên trình duyệt (ví dụ: bấm nút **Nộp bài** hoặc **Tạo đề AI**), luồng dữ liệu đi qua 7 bước chuẩn:

1. **Tương tác UI (React Component):** Component thu thập dữ liệu từ State (ví dụ đáp án các câu hỏi) và gọi hàm trong `frontend/src/services/api.js`.
2. **Axios Request Interceptor:** Tự động đọc `access_token` từ `localStorage` và gắn header `Authorization: Bearer <JWT>`.
3. **Middleware Backend (`backend/app/main.py:250-311`):**
   - `CORSMiddleware` kiểm tra nguồn gốc yêu cầu.
   - `monitoring_middleware` gắn `X-Request-ID`, bắt đầu bấm giờ độ trễ và băm ẩn danh `user_ref`/`ip_ref`.
4. **Router & Dependency Injection (FastAPI):**
   - Kiểm tra JWT trong `get_current_user`, xác thực trạng thái tài khoản (`ensure_active_user`), kiểm tra vai trò (`require_roles`) hoặc quyền chi tiết (`require_perm`).
   - Pydantic tự động kiểm tra và ép kiểu payload JSON; nếu sai định dạng trả ngay `422 Unprocessable Entity`.
5. **Service & Repository (Nghiệp vụ & Database):**
   - Kiểm tra phạm vi dữ liệu theo hàng (Row-level Scoping: giáo viên có dạy lớp đó không, học sinh có thuộc lớp đó không).
   - Thực thi nghiệp vụ (chấm điểm, gọi AI, bóc tách file...) và thao tác SQLAlchemy ORM trên PostgreSQL trong Transaction.
6. **Phản hồi & Đóng dấu phiên bản:**
   - Với các lệnh `GET /api/*` thành công (`2xx`), middleware `add_data_version_header` gắn thêm header `X-Data-Version` (cache 2 giây).
   - `GZipMiddleware` nén JSON nếu dung lượng $\ge 1024$ bytes.
7. **Cập nhật UI & Đồng bộ liên tab:**
   - Axios Response Interceptor đẩy `X-Data-Version` sang `dataSync.js` (nếu phiên bản mới hơn, phát tín hiệu qua `BroadcastChannel` tới các tab khác đang mở cùng trình duyệt).
   - React cập nhật State và render lại giao diện (bao gồm công thức KaTeX hoặc biểu đồ SVG).

---

## 4. Sơ đồ các luồng nghiệp vụ quan trọng

### 4.1 Luồng 1: Giáo viên tạo bài tập bằng AI tích hợp Hybrid RAG

```mermaid
sequenceDiagram
    actor GV as Giáo viên
    participant FE as CreateExerciseModal.jsx
    participant API as POST /api/v1/exercises/ai-generate
    participant RAG as RagContextService + RagRetrievalService
    participant DB as PostgreSQL (pgvector + FTS)
    participant AI as Mistral AI (Primary) / Gemini (Fallback)

    GV->>FE: Chọn môn, lớp, chủ đề, ma trận câu hỏi & tài liệu tham khảo
    FE->>API: Gửi JSON payload + JWT
    API->>API: Kiểm tra quyền Teacher & xin AI_GENERATE_SEMAPHORE (max 4)
    API->>RAG: build_context_with_sources(topic, subject, grade, document_ids)
    RAG->>AI: expand_query() -> tối đa 3 truy vấn con (Gemini/Mistral)
    loop Với mỗi truy vấn con
        RAG->>AI: mistral-embed -> vector 1024 chiều (có LRU cache 512)
        RAG->>DB: Hybrid Search (HNSW Cosine + GIN FTS) trên chunks & document_chunks
        DB-->>RAG: Top-50 dense + Top-50 FTS
        RAG->>RAG: Hợp nhất thứ hạng bằng RRF (k=60), giới hạn 12.000 ký tự
    end
    RAG-->>API: context (văn bản) + sources (nguồn trích dẫn)
    par Sinh song song tối đa 3 phần (ThreadPoolExecutor)
        API->>AI: Part1 (MCQ) + Prompt chống Injection + JSON Schema
        API->>AI: Part2 (True/False) + Prompt + JSON Schema
        API->>AI: Part3 (ShortAnswer) + Prompt + JSON Schema
    end
    AI-->>API: JSON câu hỏi (retry tối đa 2 lần nếu thiếu/sai, fallback Gemini nếu Mistral lỗi)
    API->>API: validate_question(), sửa lỗi format, gán độ khó theo vị trí slot
    API->>DB: Lưu exercises, questions, answer_options (1 transaction)
    DB-->>API: Trả về exercise_id + danh sách câu hỏi
    API-->>FE: HTTP 201 + ExerciseResponse (kèm ai_metadata.sources)
    FE-->>GV: Hiển thị bài tập vừa tạo & danh sách nguồn SGK/tài liệu
```

### 4.2 Luồng 2: Học sinh làm bài kiểm tra có giới hạn & Chấm điểm tự động

```mermaid
sequenceDiagram
    actor HS as Học sinh
    participant UI as StudentExerciseTakingPage.jsx + useExamLockdown
    participant API as FastAPI (assignments.py / attempts.py)
    participant GRD as GradingService
    participant DB as PostgreSQL

    HS->>UI: Mở bài tập (/student/exercises/:id/taking)
    UI->>API: GET /api/v1/assignments/{id}/taking
    API->>DB: Kiểm tra ghi danh (student_class) & đọc đề
    API->>API: Xáo trộn câu hỏi & phương án MCQ theo shuffle_seed; xóa đáp án đúng
    API-->>UI: Trả về đề thi đã làm sạch (không có is_correct/correct_answer)
    UI->>API: POST /api/v1/assignments/{id}/attempts
    API->>DB: Kiểm tra hạn nộp (due_at) & số lần làm (max_attempts) -> Tạo bản ghi attempt
    UI->>UI: Bật Fullscreen Lockdown, chặn copy/DevTools, kiểm tra đa màn hình, chạy đồng hồ đếm ngược
    HS->>UI: Làm bài (lưu nháp vào sessionStorage) và bấm Nộp bài
    UI->>API: PUT /api/v1/attempts/{attempt_id}/submit (danh sách câu trả lời)
    API->>DB: Kiểm tra quyền sở hữu, chưa nộp, hạn open_attempt_deadline
    API->>GRD: grade_attempt() (MCQ 3đ, TF 4đ theo thang 0.1/0.25/0.5/1.0, ShortAnswer 3đ)
    GRD-->>API: score + detailed_results (JSON từng câu)
    API->>DB: Cập nhật student_exercise_attempts (is_finished=True, score, end_time)
    API->>API: redact_for_owner() (nếu EXAM chưa mở đáp án thì ẩn chi tiết đúng/sai)
    API-->>UI: Trả về kết quả & thoát chế độ toàn màn hình
    UI-->>HS: Hiển thị điểm số (và lời giải chi tiết nếu được phép xem)
```

### 4.3 Luồng 3: Giáo viên tải tài liệu lên kho & Nạp dữ liệu RAG chạy nền

```mermaid
flowchart LR
    A["Giáo viên tải tệp PDF/DOCX/XLSX<br/>(<= 50 MB)"] --> B["POST /api/v1/documents/upload<br/>Kiểm tra trùng SHA-256 & lưu Storage"]
    B --> C["Lưu bảng documents<br/>ingest_status = PENDING<br/>Trả HTTP 201 ngay lập tức"]
    C --> D["FastAPI BackgroundTasks<br/>DocumentIngestService.ingest()<br/>(ETL_SEMAPHORE = 1)"]
    D --> E{"Loại tệp?"}
    E -->|PDF| F["pypdfium2 render từng trang 200 DPI<br/>-> Mistral VLM (mistral-large-4-0)<br/>chuyển sang Markdown + LaTeX + [HÌNH]"]
    E -->|DOCX| G["python-docx đọc đoạn & bảng<br/>+ Mistral VLM mô tả ảnh nhúng"]
    E -->|XLSX| H["openpyxl chuyển từng sheet<br/>thành bảng Markdown"]
    F & G & H --> I["Chunking thông minh (300-500 token)<br/>Giữ nguyên công thức $$...$$ & bảng"]
    I --> J["Mistral Embed API (mistral-embed)<br/>Batch 16 chunk -> Vector 1024 chiều"]
    J --> K["Lưu document_chunks (batch 100)<br/>kèm to_tsvector('simple', content)<br/>Cập nhật ingest_status = DONE"]
```
