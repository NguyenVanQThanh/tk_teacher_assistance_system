# 06. PHÂN TÍCH BÓC TÁCH ĐỀ THI (DOCUMENT PARSING) & ĐÁNH GIÁ NĂNG LỰC (LEARNING ANALYTICS)

---

## Phần I: Phân tích Bóc tách đề thi (Exam Document Parsing)

### 1. Phân biệt rõ 3 khái niệm trong dự án

| Khái niệm | Bản chất kỹ thuật | Cách dự án SmartLMS triển khai thực tế |
|---|---|---|
| **Text Extraction** *(Trích xuất văn bản)* | Lấy nguyên văn ký tự đã có sẵn trong cấu trúc file số (XML/PDF text layer), không hiểu ngữ nghĩa đề thi | `python-docx` + `lxml` đọc thẻ `<w:t>` của DOCX; `pdfplumber` / `PyMuPDF` đọc tầng văn bản có sẵn của PDF. |
| **Document Parsing** *(Phân tích cấu trúc tài liệu)* | Nhận diện bố cục cột, đầu trang/chân trang, phân chia Phần I/II/III, tách câu hỏi, phương án A-D, mệnh đề a-d, ghép đáp án | `ImportParserService` (Regex cục bộ), `PdfLayoutService` (tọa độ hình học), `exam_structure_service.py` (LLM phân tích khung đề), `exam_sequence_service.py` (khử trùng, ghép câu, kiểm tra thiếu câu). |
| **OCR / Multimodal Vision** *(Nhận dạng quang học)* | Đọc nội dung từ **ảnh raster** (trang PDF scan, ảnh chứa công thức toán/bảng biểu phức tạp) | **KHÔNG dùng OCR truyền thống** (không có Tesseract hay PaddleOCR). Dự án render trang PDF sang ảnh độ phân giải cao bằng `pypdfium2` (`scale=3.0`) rồi gửi cho **Multimodal Vision LLM** (Mistral `mistral-large-4-0` chính, Gemini `gemini-2.5-flash` dự phòng; tùy chọn `mistral-ocr-2512`). |

### 2. Sơ đồ quy trình bóc tách đề thi đầu-cuối (End-to-End Pipeline)

```mermaid
flowchart TD
    U["Giáo viên tải tệp DOCX/PDF (<= 1 MB)<br/>+ tùy chọn file đáp án & mã đề"] --> V["POST /api/v1/exercises/{id}/questions/import<br/>IMPORT_SEMAPHORE=2 · Kiểm tra trùng SHA-256"]
    V --> T{"Định dạng tệp?"}

    T -->|DOCX| D1["Luồng cục bộ (KHÔNG gọi Vision AI)<br/>python-docx + lxml XPath"]
    D1 --> D2["omml_to_latex(): <m:oMath> -> $LaTeX$<br/>normalize_extracted_text()"]
    D2 --> D3["split_sections() + Regex parse_questions()<br/>Tách Phần I / II / III & parse_answer_keys()"]
    D3 --> SAVE

    T -->|PDF| P1["Phát hiện nhiều mã đề (detect_pdf_exam_sections)<br/>Render ảnh trang bằng pypdfium2 (scale=3.0)"]
    P1 --> P2["Che tiêu đề/chân trang lặp (page_furniture_service)<br/>Phân tích khung đề JSON (exam_structure_service)"]
    P2 --> P3["Cắt cửa sổ trượt 2 trang chồng lấn (stride=1)<br/>Gọi Mistral VLM / Gemini VLM stream NDJSON"]
    P3 -->|Nếu AI lỗi| FB["Dự phòng cục bộ: pdfplumber + Regex"]
    P3 --> P4["Khử trùng & gộp câu (exam_sequence_service)<br/>Đối chiếu tọa độ PDF & thử lại câu thiếu (<=3 lần)"]
    P4 --> P5["Verbatim Guard (Dice similarity < 0.85 -> needs_review)<br/>Cắt hình minh họa & bảng (PyMuPDF / Pillow)"]
    P5 --> P6["Ghép file đáp án rời (5 định dạng bảng/text)<br/>hoặc gọi AnswerSolverService giải MCQ/TF chưa có đáp án"]
    P6 --> SAVE["Lưu trực tiếp vào DB (questions + answer_options)<br/>KHÔNG có bước xem trước trước khi lưu -> GV sửa trong EditExerciseModal"]
```

### 3. Chi tiết kỹ thuật xử lý từng loại dữ liệu

- **Văn bản (Plain Text):**
  - DOCX: `extract_docx_content()` đọc đoạn văn kèm thuộc tính chỉ số trên/dưới `<w:vertAlign>`.
  - PDF: Vision LLM đọc trực tiếp từ ảnh trang; sau đó `verbatim_guard_service.flag_deviations()` đối chiếu độ tương đồng Dice của tập từ chữ cái ($\ge 3$ ký tự, đã bỏ công thức `$...$`) giữa tầng văn bản PDF và đầu ra AI — nếu `< 0.85` thì bật cờ `needs_review = True`.
- **Bảng biểu (Tables):**
  - DOCX: `doc.tables` chỉ dùng để đọc **bảng đáp án**, không chèn thành bảng nội dung trong câu hỏi.
  - PDF: Vision LLM tách bảng thành đối tượng `table: {page, bbox, markdown}` và lưu vào `questions.segments` dạng `{"type": "table", "content": markdown}` để Frontend vẽ bằng `MarkdownTable.jsx`.
- **Hình ảnh (Figures / Images):**
  - PDF: `attach_question_images()` (`import_parser_service.py:1087-1315`) dùng `PdfLayoutService.analyze()` (PyMuPDF) tìm khối ảnh/hình vẽ vector theo tọa độ từng câu, kết hợp kiểm tra lại vùng cắt (`figure_detection_service.py`), cắt ảnh PNG lưu qua `QuestionImageService` vào `/uploads/questions/q_img_<hex>.png` (hoặc R2), gắn ảnh chính vào `image_url` và ảnh phụ vào `segments`.
  - DOCX: Lấy ảnh từ `doc.part.rels` và gán tuần tự theo chỉ số (`inline_images[0]` cho câu 1, `inline_images[1]` cho câu 2...).
- **Công thức Toán học / Vật lý:**
  - DOCX: `omml_to_latex()` (`import_parser_service.py:109-166`) đệ quy chuyển `<m:f>` (`\frac`), `<m:sSup>`, `<m:sSub>`, `<m:rad>` (`\sqrt`), `<m:acc>` (`\vec`, `\hat`, `\bar`) sang LaTeX. **Không hỗ trợ MathType OLE/WMF**.
  - PDF: Vision LLM phiên âm trực tiếp sang LaTeX `$...$`; sau đó `validate_latex()` kiểm tra cân bằng ngoặc `{}`, `[]`, cặp `\begin`/`\end` và số lượng dấu `$` chẵn để tính `confidence_score` và cờ `needs_review`.
- **Phân loại 3 phần đề thi chuẩn 2025:**
  - DOCX: `split_sections()` khớp tiêu đề `PHẦN I` / `TRẮC NGHIỆM 4 LỰA CHỌN` (`MultipleChoice`), `PHẦN II` / `ĐÚNG SAI` (`TrueFalse`), `PHẦN III` / `TRẢ LỜI NGẮN` (`ShortAnswer`).
  - PDF: `exam_structure_service` nhận diện trước khung đề (`PartSpec`) rồi `relabel_by_layout()` ép cứng `part` và `question_type` theo tọa độ PDF để chống AI nhầm loại câu.

### 4. Các trường hợp có thể khiến bóc tách sai (Bằng chứng từ mã nguồn)

1. **Lệch hình ảnh ở tệp DOCX (`import_parser_service.py:1534-1537`):** Gán ảnh tuần tự 1-1 theo danh sách `doc.part.rels` nên nếu Câu 1 không có hình mà Câu 5 có hình, hình của Câu 5 bị gán nhầm vào Câu 1.
2. **Regex chuẩn hóa quá mạnh (`import_parser_service.py:242`):** Lệnh `re.sub(r'([a-zA-Z])(\d+)', r'\1^{\2}', text)` biến công thức hóa học (`H2O` $\rightarrow$ `H^{2}O`) hoặc mã đề (`A1` $\rightarrow$ `A^{1}`) thành lũy thừa.
3. **Thiếu độ phủ OMML trong DOCX:** Chưa xử lý ma trận (`<m:m>`), tích phân/tổng (`<m:nary>`), dấu ngoặc (`<m:d>`), giới hạn (`<m:limLow>`) và phương trình **MathType OLE**.
4. **Không hỗ trợ ảnh nằm trong từng đáp án A/B/C/D:** `attach_question_images()` (`lines 1240-1243`) chỉ gắn được ảnh cho câu hỏi chính, không gắn được vào từng phương án lựa chọn (chỉ đánh cờ `needs_review = True`).
5. **Giới hạn kích thước tệp cứng 1 MB (`exercises.py:319`):** Đề PDF scan nhiều trang rất dễ vượt 1 MB và bị từ chối (`413`).
6. **Chế độ "tất cả hoặc không có gì" ở DOCX (`_parse_local_document`, lines 756, 771):** Nếu chỉ 1 câu bị lỗi cấu trúc hoặc thiếu đáp án, luồng cục bộ có thể trả về danh sách rỗng `[]`.

---

## Phần II: Phân tích Chức năng Đánh giá Năng lực Học tập & Biểu đồ Radar

### 1. Thuật toán chấm điểm thực tế (`GradingService`, `grading_service.py`)

Hệ thống **đã cài đặt chính xác thang điểm tốt nghiệp THPT 2025 của Bộ GD&ĐT**:
- **Trọng số 3 phần (`line 17`):** `MultipleChoice: 3.0`, `TrueFalse: 4.0`, `ShortAnswer: 3.0`.
- **Điểm tối đa mỗi câu (`compute_max_points`, lines 22-35):** Tự động chuẩn hóa về thang 10 dựa trên các phần thực sự có mặt trong đề:
  $$\text{max\_points}(q) = \frac{10.0 \times W_t}{\left(\sum_{t': c_{t'} > 0} W_{t'}\right) \times c_t}$$
  *(Ví dụ đề đủ 12 MCQ + 4 TF + 6 ShortAnswer: $0.25$/MCQ, $1.0$/TF, $0.5$/ShortAnswer).*
- **Chấm Đúng/Sai từng phần (`lines 19, 124-166`):** Với câu có 4 ý `a, b, c, d`, áp dụng đúng bảng điểm `TF_PARTIAL = {0: 0.0, 1: 0.1, 2: 0.25, 3: 0.5, 4: 1.0}`.
- **Chấm Trả lời ngắn (`lines 38-45, 168-192`):** Chuyển dấu `,` thành `.`, so sánh số thực với sai số tương đối $10^{-6}$ (hoặc so sánh chuỗi không phân biệt hoa/thường), cộng điểm tự động nhưng vẫn đặt `pending_manual_grade = True` cho đến khi giáo viên xác nhận.

### 2. Thực trạng tính toán Biểu đồ Radar & Phân tích mức độ nhận thức (Trung thực tuyệt đối)

| Biểu đồ / Chỉ số | Vị trí trong code | Cơ chế tính toán thực tế | Đánh giá |
|---|---|---|---|
| **Radar 6 môn của GVCN** *(Lớp vs Khối)* | `learning_quality_service.py:20-194` $\rightarrow$ `RadarChart.jsx` | Truy vấn SQL `AVG(student_exercise_attempts.score)` theo 6 môn cố định (`Toán, Lý, Hóa, Anh, Sử, Tin`) của lớp chủ nhiệm so với toàn khối trong năm học hiện tại (loại bài xóa mềm & bài AI cá nhân). | **Dữ liệu thật 100%** |
| **Nhận xét so sánh lớp vs khối** | `learning_quality_service.py:196-304` | So sánh `class_avg - grade_avg` theo luật điều kiện (`if/else`) để sinh câu nhận xét tiếng Việt có sẵn khuôn mẫu. | **Rule-based (không dùng AI)** |
| **Radar 6 môn trên Dashboard Học sinh** | `student_dashboard.py:115-145` & `StudentDashboard.jsx:130` | Backend trả về mảng cứng `default_scores` (`toán: 8.5, lý: 7.8, hóa: 8.2...`); Radar "Bài tập tạo sinh" trên Frontend hardcode `[7.8, 8.5, 7.2, 8.0, 6.0, 8.5]`. | **Hardcoded / Mock** |
| **Radar 3 trục nhận thức của Học sinh** *(Nhận biết / Thông hiểu / Vận dụng)* | `StudentSubjectRadarDetailCard.jsx:510-580` | Lấy điểm trung bình thật `avg` của các bài học sinh đã làm trong môn đó, rồi **tạo giả 3 trục bằng hệ số nhân**: Nhận biết = `min(10, avg * 1.05)`, Thông hiểu = `avg`, Vận dụng = `max(0, avg * 0.95)`. | **Synthetic (nhân hệ số từ điểm TB)** |
| **Radar 3 trục trong Modal chi tiết HS của GV** | `StudentDetailModal.jsx:248-314` | Nhân hệ số cố định từ `baseScore`: `[min(9.8, s*1.02), s*0.98, s*0.94]`. | **Synthetic** |
| **Phân tích nhận thức theo bài (`CognitiveAnalysis`)** | `assignment_service.py:749-763` | **Phát hiện lỗi (Bug) trong code:** DB lưu `difficulty` là `"NhanBiet"`, `"ThongHieu"`, `"VanDung"` (viết liền), nhưng `get_question_level()` chỉ kiểm tra `"nhan_biet"`, `"nhận biết"`, `"nhan biet"` (thiếu bản viết liền). Do đó mọi câu hỏi rơi vào nhánh dự phòng chia đều theo chỉ số `idx % 3`. | **Có code nhưng đang lỗi mapping** |
| **Nhận xét từ AI & Đề xuất bài tập bổ trợ tự động** | `student_dashboard.py:147-163`, `GradingFeedbackModal.jsx:286-293` | Nhận xét trên Dashboard là 2 câu tĩnh cố định; nút "Gợi ý từ AI" của GV dùng `setTimeout` chuỗi cố định. Không có engine tự động đề xuất bài bổ trợ từ điểm yếu (học sinh phải tự chọn chương và tạo bài tập AI thủ công). | **Chưa triển khai AI** |

### 3. Phân biệt: Phân tích điểm số (Score Analysis) vs Đánh giá năng lực thực sự (Competency Assessment)

Khi bảo vệ trước Hội đồng, cần trình bày rạch ròi sự khác biệt này để thể hiện tư duy khoa học trung thực:
- **Phân tích điểm số (những gì hệ thống đang làm tốt hiện tại):** Tổng hợp điểm trung bình theo môn học, so sánh trung bình lớp với trung bình khối (`LearningQualityService`), thống kê tỷ lệ hoàn thành bài tập và phân phối điểm theo thang 10 của Bộ GD&ĐT.
- **Đánh giá năng lực thực sự (hướng hoàn thiện tiếp theo):** Đòi hỏi theo dõi chính xác **tỷ lệ đúng/sai theo từng chuyên đề kiến thức (knowledge tag/chapter)** và **từng mức độ nhận thức thực tế** (sau khi sửa lỗi mapping `"NhanBiet"` trong `assignment_service.py` và nối `CognitiveAnalysis` thật ra biểu đồ `TriangularRadar` thay cho hệ số nhân `1.05 / 1.0 / 0.95`), kết hợp với lịch sử tiến bộ theo thời gian (IRT / Elo / Bayesian Knowledge Tracing) để AI tự động sinh bộ câu hỏi bổ trợ trúng điểm yếu.
