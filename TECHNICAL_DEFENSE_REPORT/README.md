# HỒ SƠ KIỂM TOÁN KỸ THUẬT & BẢO VỆ DỰ ÁN — SMARTLMS (`tk_teacher_assistance_system`)

> **Tác giả kiểm toán / Cập nhật:** Tam Khang  
> **Ngày thực hiện:** 2026-12-12  
> **Phạm vi kiểm toán:** Toàn bộ mã nguồn thực tế (`backend/`, `frontend/`, `deploy/`, `docker-compose.yml`, `.github/workflows/`, `postgres-init/`). Không chỉnh sửa mã nguồn, cấu hình hay cơ sở dữ liệu; không đọc tệp `.env`.

---

## Mục lục bộ tài liệu (`TECHNICAL_DEFENSE_REPORT/`)

| STT | Tệp tài liệu | Nội dung chính | Đáp ứng mục yêu cầu |
|---|---|---|---|
| 1 | [`01_TECHNOLOGY_STACK.md`](./01_TECHNOLOGY_STACK.md) | Kiểm kê toàn bộ công nghệ (Frontend, Backend, Database, ORM, AI, PDF/DOCX, Toán học, Auth, CSS, Biểu đồ, Kiểm thử, DevOps) kèm phiên bản, vai trò và ví dụ trong code | Mục 2, 13.1 |
| 2 | [`02_SYSTEM_ARCHITECTURE_AND_FLOWS.md`](./02_SYSTEM_ARCHITECTURE_AND_FLOWS.md) | Kiến trúc tổng thể (Modular Monolith), sơ đồ kiến trúc Mermaid, cơ chế giao tiếp (REST, SSE, Hybrid RAG) và sơ đồ các luồng nghiệp vụ trọng tâm | Mục 3, 13.2, 13.4 |
| 3 | [`03_DATABASE_ANALYSIS_AND_ERD.md`](./03_DATABASE_ANALYSIS_AND_ERD.md) | Phân tích chi tiết toàn bộ 24 bảng, PK, FK, quan hệ, ràng buộc, Soft Delete, sơ đồ ERD Mermaid và vết giao dịch thực tế khi giao bài tập | Mục 4, 13.3 |
| 4 | [`04_FEATURE_AUDIT.md`](./04_FEATURE_AUDIT.md) | Kiểm toán trung thực 11 chức năng Giáo viên, 9 chức năng Học sinh và các phân hệ bổ sung (Admin, Kho tài liệu, Xuất PDF, Lịch, Thông báo, Q&A) | Mục 5 |
| 5 | [`05_AI_AND_RAG_ARCHITECTURE.md`](./05_AI_AND_RAG_ARCHITECTURE.md) | Phân tích chuyên sâu AI Provider/Model (Mistral & Gemini), Prompt Engineering, JSON Schema, Tạo sinh bài tập 3 phần và cơ chế Hybrid RAG (`pgvector` + FTS + RRF) | Mục 6, 13.5 |
| 6 | [`06_DOCUMENT_PARSING_AND_ANALYTICS.md`](./06_DOCUMENT_PARSING_AND_ANALYTICS.md) | Quy trình bóc tách đề thi DOCX/PDF (phân biệt Text Extraction, Document Parsing, OCR), phân loại 3 phần, lỗi tiềm ẩn; Đánh giá năng lực & Biểu đồ Radar (phần thật vs mock) | Mục 7, 8 |
| 7 | [`07_SECURITY_TESTING_AND_LIMITATIONS.md`](./07_SECURITY_TESTING_AND_LIMITATIONS.md) | Bảo mật (JWT, RBAC, Bcrypt, CORS, Chống gian lận/Lockdown), Kiểm thử (Pytest, Playwright), Bảng đánh giá chất lượng & Hạn chế, Rủi ro bị phản biện | Mục 9, 10, 13.6 |
| 8 | [`08_TECHNICAL_DEFENSE_STUDY_GUIDE.md`](./08_TECHNICAL_DEFENSE_STUDY_GUIDE.md) | **TECHNICAL DEFENSE STUDY GUIDE** — Tài liệu ôn tập chuyên sâu 11 chủ đề (A–K) dành cho học sinh lớp 12 bảo vệ đề tài KHKT | Mục 11, 13.7 |
| 9 | [`09_DEFENSE_QA_BANK.md`](./09_DEFENSE_QA_BANK.md) | **Bộ 45 câu hỏi mô phỏng giám khảo** chia 11 nhóm bám sát mã nguồn thực tế, kèm mức độ khó, kiến thức nền, gợi ý trả lời và đường dẫn code | Mục 12, 13.8 |

---

## Tóm tắt nhanh các phát hiện quan trọng nhất (Executive Summary)

1. **Kiến trúc thực tế (Active Codebase):** Hệ thống là một **Modular Monolith** gồm Backend **FastAPI (Python 3.11)**, Frontend **React 18 + Vite 5**, và **PostgreSQL 16 + `pgvector`**. Các thư mục `app/`, `alembic/`, `models/`, `tests/` ở gốc dự án chỉ còn file `__pycache__` cũ; mã nguồn hoạt động nằm hoàn toàn trong `backend/` và `frontend/`.
2. **RAG là CÓ THẬT (Verified Hybrid RAG):** Dự án thực sự triển khai **Hybrid RAG** kết hợp tìm kiếm vector cosine (`pgvector` HNSW, `mistral-embed` 1024 chiều) + tìm kiếm toàn văn PostgreSQL (`tsvector` GIN) + hợp nhất thứ hạng **RRF** (`k=60`), sử dụng kho 41 sách giáo khoa (`chunks`, `sgk_docs`) và tài liệu giáo viên tải lên (`document_chunks`).
3. **Bóc tách đề thi là kiến trúc lai (Hybrid Parsing):** File **DOCX** được bóc tách cục bộ bằng `python-docx` + `lxml` (OMML sang LaTeX) + Regex; file **PDF** kết hợp phân tích bố cục `PyMuPDF` + render trang `pypdfium2` + **Multimodal Vision LLM** (Mistral `mistral-large-4-0` mặc định, dự phòng Gemini `gemini-2.5-flash`) trả về luồng **NDJSON**. Không dùng Tesseract/PaddleOCR cục bộ.
4. **Những điểm cần trung thực khi bảo vệ (Honest Limitations):**
   - **Nhận xét từ AI (AI Feedback)** và **Đề xuất bài tập bổ trợ tự động** chưa được tích hợp AI thực tế (đang là dữ liệu tĩnh/mock ở `student_dashboard.py` và `GradingFeedbackModal.jsx`).
   - **Biểu đồ Radar**: Radar 6 môn của Giáo viên chủ nhiệm (`LearningQualityService`) tính từ **dữ liệu thật trong Database**; ngược lại, Radar 6 môn trên Dashboard Học sinh đang **hardcode điểm mẫu**, và Radar 3 trục nhận thức (Nhận biết/Thông hiểu/Vận dụng) trên giao diện đang dùng **hệ số nhân tổng hợp** (`avg * 1.05`, `avg`, `avg * 0.95`) thay vì tính từ mức độ câu hỏi thực tế.
   - **Chống gian lận (Exam Lockdown)**: Có khóa toàn màn hình, phát hiện đa màn hình, cảnh báo chuyển tab và chặn sao chép ở phía trình duyệt (`useExamLockdown.js`), nhưng **chưa ghi log vi phạm về Backend**, **chưa tự động nộp bài khi hết giờ**, và **chưa kiểm tra thời gian làm bài thực tế (`now - start_time`) ở Backend**.
