# 05. PHÂN TÍCH CHUYÊN SÂU CƠ CHẾ AI & RAG (AI & RAG ARCHITECTURE)

> Tất cả nhận định trong báo cáo này được kiểm chứng trực tiếp từ `backend/app/modules/exercise/services/ai_generator_service.py`, `ai_exercise_service.py`, `rag_context_service.py`, `rag_retrieval_service.py`, `backend/app/modules/document/services/document_ingest_service.py` và `backend/app/core/config.py`.

---

## 1. Nhà cung cấp AI, Mô hình & Cơ chế gọi API thực tế

Hệ thống sử dụng hoàn toàn **External AI API** (không chạy mô hình PyTorch cục bộ) với **2 nhà cung cấp thực tế**: **Mistral AI** (`mistralai>=1.0.0` và `httpx`) và **Google Gemini** (`google-genai>=0.1.0`).

| Tác vụ AI | Provider / Model Chính | Provider / Model Dự phòng | Cách gọi API & Định dạng | Tệp mã nguồn |
|---|---|---|---|---|
| **Tạo sinh bài tập (Question Generation)** | Mistral `mistral-large-latest` (`AI_MISTRAL_MODEL`) | Gemini `gemini-2.5-flash` (`GEMINI_MODEL_NAME`) | Sync: `Mistral.chat.complete` (`response_format={"type":"json_object"}`); `genai.Client(api_version="v1beta")` (`response_mime_type="application/json"`, `response_schema`) | `ai_generator_service.py:338-394` |
| **Tạo Vector truy vấn RAG (Query Embedding)** | Mistral `mistral-embed` (1024 chiều) | Không có *(tự hạ cấp sang PostgreSQL FTS)* | Sync: `Mistral.embeddings.create` có bộ nhớ đệm LRU 512 phần tử (`_EMBED_CACHE_SIZE = 512`) | `rag_retrieval_service.py:157-199` |
| **Tạo Vector tài liệu RAG (Ingest Embedding)** | Mistral `mistral-embed` (1024 chiều) | Không có *(lỗi nạp tài liệu)* | Sync `httpx.Client` POST theo lô 16 chunk (`EMBED_BATCH_SIZE=16`), timeout `60s` | `document_ingest_service.py:324-343` |
| **Mở rộng truy vấn RAG (Query Expansion)** | Gemini `gemini-2.5-flash` | Mistral `mistral-small-latest` | Sync text generation, trích xuất mảng JSON bằng Regex `\[.*\]` | `rag_retrieval_service.py:203-217,359-377` |
| **Chuyển PDF tài liệu sang Markdown (VLM OCR)** | Mistral `mistral-large-4-0` | Không có | Sync `httpx.Client` POST, `temperature=0.02`, `reasoning_effort="low"`, timeout `180s` | `document_ingest_service.py:202-228` |
| **Bóc tách đề thi PDF (Exam Vision OCR)** | Mistral `mistral-large-4-0` *(tùy chọn OCR-first `mistral-ocr-2512`)* | Gemini `gemini-2.5-flash` | **Streaming NDJSON**: `httpx.Client.stream` (Mistral SSE) / `generate_content_stream` (Gemini) | `mistral_vision_parser_service.py`, `gemini_vision_parser_service.py` |
| **Tự động giải đáp án đề nhập (Answer Solver)** | Mistral `mistral-large-4-0` | Không có *(đánh cờ `needs_review`)* | Sync `httpx.Client` POST với `json_schema` | `answer_solver_service.py:85-138` |

### Bảo vệ API Key, Xử lý lỗi, Timeout & Giới hạn đồng thời
- **Bảo vệ API Key:** Đọc từ biến môi trường (`MISTRAL_API_KEY`, `GEMINI_API_KEY` và các bí danh) qua `load_dotenv()`. Khi khởi động, `_mask_key()` (`main.py:58-72`) chỉ in độ dài chuỗi (`set(N chars)`), tuyệt đối không in khóa. Ở API Admin Settings, `_mask_secret()` trả về chuỗi cố định `••••••••••••`.
- **Giới hạn đồng thời (Concurrency Control):** `backend/app/core/resource_limits.py` dùng `threading.BoundedSemaphore`: tối đa `4` yêu cầu sinh đề AI đồng thời (`AI_GENERATE_SEMAPHORE`, chờ tối đa 30s rồi trả `503 ERR-EXE-AI_BUSY`), và `1` tác vụ nạp tài liệu RAG đồng thời (`ETL_SEMAPHORE`).
- **Retry & Fallback:** Trong `AiExerciseGeneratorService.generate_questions()` (`ai_generator_service.py:294-348`), các phần (`Part1`, `Part2`, `Part3`) chạy song song qua `ThreadPoolExecutor(max_workers=3)`. Mỗi phần thử tối đa `1 + AI_PART_MAX_RETRIES = 3` lần: lần đầu `temperature=0.7`, các lần sau hạ xuống `0.4`, đính kèm tối đa 10 lỗi kiểm tra trước đó để AI chỉ sinh bù các câu thiếu/sai; nếu Mistral lỗi sẽ tự chuyển sang Gemini.
- **Điểm yếu cần lưu ý:** Các lời gọi SDK `_call_mistral_part`, `_call_gemini_part` và `rag_retrieval_service.py` **chưa đặt tham số timeout tường minh**, và hệ thống **chưa có cơ chế giới hạn token/lượt gọi theo từng người dùng** (cấu hình `dailyTokenLimitPerTeacher` ở màn hình Admin Settings chưa được nối vào luồng AI).

---

## 2. Prompt Engineering & Xử lý kết quả JSON

1. **Xây dựng Prompt (`ai_generator_service.py:211-250`):**
   - `_SYSTEM_INSTRUCTION` yêu cầu tuân thủ cấu trúc Bộ GD&ĐT, viết tiếng Việt (trừ môn Tiếng Anh), bọc công thức toán trong `$`, coi các thẻ `<textbook_context>`, `<student_file>`, `<student_request>` là **dữ liệu thuần túy**, không sao chép nguyên văn mà phải tạo câu hỏi mới từ lý thuyết, và không bịa kiến thức ngoài ngữ cảnh.
   - **Chống tấn công Prompt Injection (`sanitize_untrusted()`, lines 37-44):** Chủ động loại bỏ toàn bộ thẻ kiểu XML/HTML (`_TAG_RE`, `_PARTIAL_TAG_RE`) và ký tự null `\x00` khỏi ngữ cảnh và yêu cầu người dùng để kẻ tấn công không thể đóng thẻ `</student_request>` và chèn lệnh giả.
   - `build_part_prompt()` đặt khối dữ liệu không tin cậy ở trước và đặt chỉ thị chính thức của máy chủ ở cuối cùng.
2. **Cấu trúc đầu ra (`_response_schema()`, lines 188-208):**
   - Đối tượng gốc `{"questions": [...]}` với các trường chung `content`, `explanation`, `source_ref`.
   - Gemini áp buộc trực tiếp bằng `response_schema` (`v1beta`); Mistral áp buộc qua `response_format={"type":"json_object"}` kết hợp nhúng schema JSON vào prompt.
3. **Phân tích, Tự sửa lỗi (Repair) & Kiểm tra kết quả (`ai_generator_service.py:64-185`):**
   - Dùng `json.loads()` và bộ hàm kiểm duyệt thủ công `validate_question`, `validate_mcq`, `validate_tf`, `validate_short`.
   - Tự động sửa các lỗi phổ biến của LLM: cắt tiền tố `A.`/`B)` (`_clean_option`), ép kiểu boolean tiếng Việt (`"đúng"`, `"yes"`, `"1"` $\rightarrow$ `True`), suy luận `is_correct` từ chữ cái `A-D` nếu thiếu, cắt bớt nếu AI sinh thừa >4 phương án mà vẫn giữ phương án đúng, loại bỏ câu trùng lặp theo `content.lower()`.
   - Nếu sau 3 lần thử vẫn không đủ số câu hợp lệ, ném `RuntimeError` (`502 ERR-EXE-AI_GENERATION_FAILED`) chứ **không tự bịa câu hỏi giả**.
   - **Khoảng trống kiểm duyệt:** Chưa có bước kiểm tra tính đúng đắn toán học/học thuật tự động cho câu hỏi AI vừa sinh ra (`AnswerSolverService` chỉ dùng ở luồng bóc tách đề thi). Trường `source_ref` từng câu được parse nhưng chưa lưu xuống cột DB (chỉ lưu danh sách nguồn chung của đề vào `Exercise.ai_metadata["sources"]`).

---

## 3. Phân tích riêng chức năng Tạo sinh bài tập 3 phần

- **Câu hỏi Trắc nghiệm 4 lựa chọn (`Part1` / `MultipleChoice`):** `validate_mcq()` kiểm tra bắt buộc có **đúng 4 phương án** khác rỗng, không trùng nhau và **chính xác 1 phương án `is_correct=True`**. Lưu vào bảng `answer_options`.
- **Câu hỏi Đúng/Sai (`Part2` / `TrueFalse`):** `validate_tf()` kiểm tra bắt buộc có 1 câu dẫn (`content`) và **đúng 4 mệnh đề `a, b, c, d`**, mỗi mệnh đề có giá trị boolean `is_correct` tường minh. Dữ liệu được lưu song song vào `questions.segments` (JSON) và `answer_options` (dạng `"a) <mệnh đề>"`).
- **Câu hỏi Trả lời ngắn (`Part3` / `ShortAnswer`):** `validate_short()` kiểm tra có chuỗi `correct_answer` khác rỗng và độ dài $\le 30$ ký tự (`SHORT_ANSWER_MAX_CHARS = 30`), không tạo `answer_options`.
- **Xác định đáp án & lời giải:** AI trả đồng thời `is_correct` / `correct_answer` và `explanation` trong cùng JSON phản hồi. (Lưu ý: dù schema yêu cầu `explanation`, hàm `validate_question` dòng 182 vẫn chấp nhận nếu `explanation` bị rỗng).
- **Xác định mức độ nhận thức:**
  - **Chỉ hỗ trợ 3 mức độ trong tạo sinh AI:** `NhanBiet`, `ThongHieu`, `VanDung` (`ai_generator_service.py:20`, `AiPartMatrix` trong `schemas.py:619-623`). Mức `VanDungCao` **không được hỗ trợ** ở tính năng AI Generate.
  - Máy chủ trải phẳng ma trận thành danh sách slot theo thứ tự (mặc định tỷ lệ ~47% / 33% / 20% nếu người dùng chỉ nhập tổng số câu), yêu cầu AI sinh đúng thứ tự đó rồi **máy chủ tự gán nhãn độ khó theo vị trí (`zip(valid, slots)`)** thay vì tin nhãn AI tự gắn.
- **Kiểm soát bám sát chương trình học:** Nhờ cơ chế **Hybrid RAG** truy xuất trực tiếp từ kho 41 đầu Sách giáo khoa (`sgk_docs`, `chunks`) lọc cứng theo `subject_key`, `grade` (và `chuong = ANY(:chapters)` đối với học sinh). Tuy nhiên, nếu RAG trả rỗng do lỗi hoặc không khớp từ khóa, hệ thống vẫn gọi LLM sinh câu hỏi không có ngữ cảnh SGK (`rag_context_service.py:74-76`).

---

## 4. Phân tích riêng Kho tài liệu & Cơ chế Hybrid RAG (Đã xác minh trong code)

**Kết luận kiểm toán:** Hệ thống **CÓ triển khai RAG thực thụ (Hybrid RAG: Dense Vector + PostgreSQL Full-Text Search + Reciprocal Rank Fusion)** và **thực sự gọi RAG trước khi tạo câu hỏi** ở cả luồng Giáo viên lẫn Học sinh.

### 4.1 Quy trình tải lên, đọc và lưu trữ tài liệu Giáo viên
1. **Tải lên:** Giáo viên gọi `POST /api/v1/documents/upload` (`documents.py:89-118`, tối đa 50 MB, kiểm tra trùng lặp bằng mã băm SHA-256 theo người dùng). Tệp gốc được lưu vào `LocalStorage` (`uploads/documents/<uuid><ext>`) hoặc Cloudflare R2.
2. **Đọc tài liệu chạy nền (`DocumentIngestService`, `document_ingest_service.py`):**
   - **PDF:** Render từng trang bằng `pypdfium2` ở `200 DPI` $\rightarrow$ gửi sang **Mistral VLM (`mistral-large-4-0`)** để chuyển thành Markdown + LaTeX + mô tả hình `[HÌNH: caption]`.
   - **DOCX:** Đọc đoạn văn và bảng bằng `python-docx`; ảnh nhúng (`d.part.rels`) được gửi Mistral VLM mô tả.
   - **XLSX:** Đọc bằng `openpyxl`, chuyển từng sheet thành bảng Markdown.
   - *(Lưu ý lỗi nhỏ: đuôi `.doc`/`.xls` cũ qua được bước upload nhưng bị từ chối khi chạy `build_chunks` dòng 392).*
3. **Phân đoạn (Chunking) & Embedding:**
   - Cắt đoạn thông minh (`chunk_page`, lines 58-169) mục tiêu **300–500 token**, giữ nguyên bảng biểu (`modality='table'`), giữ nguyên công thức `$...$` / `$$...$$`, tách mô tả ảnh thành `modality='image'`.
   - Gọi `mistral-embed` theo lô 16 chunk tạo vector **1024 chiều**, lưu vào bảng **`document_chunks`** cùng cột `tsv = to_tsvector('simple', content)` và chỉ mục **HNSW (`vector_cosine_ops`) + GIN (`tsv`)**.

### 4.2 Kho Sách giáo khoa (`sgk_data/`)
- 41 đầu SGK lớp 10–12 được seed trong bảng `sgk_docs` (migration `9c2d4e6f8a1b`).
- Khi container Backend khởi động (`backend/docker/load_sgk.sh`), tệp `sgk_data/vectors.dump` được nạp vào bảng `chunks` qua `pg_restore`, chuẩn hóa `tsv`, chạy `ANALYZE`, và giải nén `sgk_data/images.tar` vào `/app/uploads/sgk_images`.

### 4.3 Chuỗi truy xuất Hybrid RAG thực tế khi sinh đề (`RagRetrievalService._hybrid`)
- **Luồng Giáo viên (`RagContextService.build_context_with_sources`):**
  1. Gọi `expand_query()` (Gemini/Mistral) tách yêu cầu thành tối đa **3 truy vấn con**.
  2. Với mỗi truy vấn con, tạo vector 1024 chiều (`mistral-embed`, có LRU cache 512) và tìm kiếm song song trên `chunks` (`k=4`, lọc `subject_key` + `grade`) và `document_chunks` (`k=3`, **chỉ** trong các `document_ids` giáo viên đã chọn và có quyền xem).
  3. Trong `_hybrid()` (`rag_retrieval_service.py:237-287`): chạy đồng thời **Dense Search** (`ORDER BY c.embedding <=> CAST(:vec AS vector) LIMIT 50` với `SET LOCAL hnsw.iterative_scan = relaxed_order`) và **Full-Text Search** (`c.tsv @@ to_tsquery('simple', :q) LIMIT 50`), sau đó hợp nhất thứ hạng bằng công thức **Reciprocal Rank Fusion (RRF)**:
     $$\text{RRF\_score}(d) = \sum_{r \in \{\text{dense}, \text{fts}\}} \frac{1}{60 + \text{rank}_r(d)}$$
  4. Xếp SGK ưu tiên trước, loại trùng và giới hạn ngữ cảnh tối đa **12.000 ký tự** (`MAX_CONTEXT_CHARS = 12000`) rồi truyền vào `AiExerciseGeneratorService.generate_questions()`.
- **Luồng Học sinh (`RagContextService.build_student_context`):**
  - Không chạy Query Expansion để tiết kiệm thời gian; dùng 1 vector duy nhất tìm kiếm xen kẽ (`round_robin`) trên các chương SGK học sinh chọn (`chuong = ANY(:chapters)`, ngân sách **7.000 ký tự**) và tài liệu của giáo viên đang dạy lớp đó (**3.000 ký tự**), khử trùng bằng Jaccard token $\ge 0.8$; nếu học sinh tải thêm tệp đính kèm ($\le 1\text{ MiB}$), trích xuất văn bản tối đa **4.000 ký tự** (qua `PyMuPDF`/`python-docx`, không OCR) đưa vào thẻ `<student_file>`.
