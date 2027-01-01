# SmartRecruitment AI Service

Dịch vụ Python (FastAPI) cho phần AI của SmartRecruitment. Thay thế các file Python cũ (`main.py`, `requests.py`, `cv_generator.py`, ...).

## Cấu trúc
```
main.py                      các endpoint
config.py                    đọc biến môi trường
schemas/schemas.py           kiểu dữ liệu vào/ra (đổi tên từ requests.py)
services/preprocessing.py    che email/SĐT/URL, gộp khoảng trắng
services/text_extraction.py  đọc PDF/DOCX (DOCX có đọc cả bảng)
services/level_estimator.py  ước lượng level (ngày tháng -> số năm ghi sẵn -> mô hình dự phòng)
services/fallback.py         nạp mô hình dự phòng (tfidf hoặc distilbert)
services/skills.py           trích skill, giải thích CV khớp/thiếu skill nào so với JD
services/skills_lexicon.json danh sách 117 skill IT (làm tay, không đầy đủ)
models/embedding_model.py    embedding zero-shot (mặc định bge-small-en-v1.5, 384 chiều)
artifacts/                   nơi đặt mô hình đã train (xem bên dưới)
tests/                       31 bài kiểm thử tự động
```
Đã **bỏ** endpoint `/generate-cv` và `cv_generator.py` (tính năng sinh CV bằng Llama 2 không còn trong thiết kế). Không còn cần `httpx` ở bản chạy thật.

## Cài đặt (VS Code, Python 3.10+)
```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env
```

### Đặt mô hình đã train vào `artifacts/`
Từ Google Drive (`MyDrive/SmartRecruitment/models/`) tải về:
- `tfidf_lr.joblib`  ->  `artifacts/tfidf_lr.joblib`   (mô hình dự phòng mặc định, nhẹ)
- thư mục `level_distilbert/`  ->  `artifacts/level_distilbert/`   (tuỳ chọn, cần `pip install torch transformers` và `LEVEL_FALLBACK=distilbert`)

**Quan trọng:** `tfidf_lr.joblib` là file pickle của scikit-learn, nên phải cài **đúng phiên bản scikit-learn** như trên Colab lúc train. Trong Colab chạy `import sklearn; print(sklearn.__version__)` rồi cài cùng phiên bản: `pip install scikit-learn==<số phiên bản>`. Nếu không có file, dịch vụ vẫn chạy nhưng `/classify-level` trả `level = null` khi CV không có ngày tháng và không ghi số năm.

## Chạy
```bash
uvicorn main:app --reload
```
Mở http://localhost:8000/docs để thử các endpoint. Lần chạy đầu sẽ tải embedding model (khoảng 130 MB).

## Endpoint
| Endpoint | Việc làm |
|---|---|
| `GET /health` | kiểm tra dịch vụ (không cần API key) |
| `POST /extract-text` | upload file PDF/DOCX, trả `{text}` |
| `POST /generate-embedding` | `{text, scrub_pii=true}` -> `{embedding, model, dimension}` (đã chuẩn hoá độ dài 1) |
| `POST /classify-level` | `{text}` -> level ứng viên kèm bằng chứng |
| `POST /explain-match` | `{cv_text, jd_text}` -> skill khớp/thiếu/dư |

Ví dụ `POST /classify-level` với `{"text": "Software Engineer at Foo Jan 2018 - Mar 2021. Developer at Bar Apr 2021 - Present. ..."}`:
```json
{
  "level": "Senior", "level_id": 3, "method": "date_ranges", "years_estimate": 8.92,
  "mentioned_years": null,
  "date_ranges": [{"text": "Jan 2018 - Mar 2021", "years": 3.25, "present": false},
                  {"text": "Apr 2021 - Present", "years": 5.67, "present": true}],
  "excluded_ranges": 0, "probabilities": null, "near_boundary": false,
  "notes": ["Ongoing roles were counted up to today's date."], "present_anchor": "today"
}
```
`method` có 4 giá trị: `date_ranges` (cộng các khoảng thời gian làm việc, cần >=2 khoảng hợp lệ), `mentioned_years` (số năm CV tự ghi), `model` (mô hình dự phòng, có `probabilities`), `insufficient_information` (`level = null`). Giao diện nên hiển thị `years_estimate`, `date_ranges` và `notes` để nhà tuyển dụng tự kiểm tra, và cảnh báo khi `near_boundary = true` hoặc `method` là `model`.

Matching CV-JD: .NET tính cosine giữa hai vector từ `/generate-embedding` (vì vector đã chuẩn hoá nên cosine = tích vô hướng), rồi gọi `/explain-match` để hiển thị skill khớp/thiếu.

## Biến môi trường (xem `.env.example`)
`EMBEDDING_MODEL`, `LEVEL_FALLBACK` (tfidf|distilbert|none), `ARTIFACTS_DIR`, `PRESENT_ANCHOR` (today|cv_max_year), `AI_SERVICE_API_KEY`, `PRELOAD_MODELS`, `MAX_UPLOAD_MB`.
Khi deploy công khai **hãy đặt `AI_SERVICE_API_KEY`** và gửi header `X-API-Key` từ .NET, vì dịch vụ xử lý nội dung CV. Dịch vụ không ghi nội dung CV vào log.

## Gọi từ .NET (gợi ý)
```csharp
var http = new HttpClient { BaseAddress = new Uri("http://localhost:8000") };
http.DefaultRequestHeaders.Add("X-API-Key", apiKey);            // nếu đã đặt AI_SERVICE_API_KEY
var opts = new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower };   // .NET 8+
var res = await http.PostAsJsonAsync("/classify-level", new { text = cvText }, opts);
var level = await res.Content.ReadFromJsonAsync<ClassifyLevelResponse>(opts);
public record ClassifyLevelResponse(string? Level, int? LevelId, string Method, double? YearsEstimate, List<string> Notes);
```

## Chạy kiểm thử
```bash
pip install -r requirements-dev.txt
pytest
```

## Những điều cần biết (để ghi vào báo cáo)
- **Embedding đổi từ all-MiniLM-L6-v2 sang bge-small-en-v1.5** (cùng 384 chiều). Hai model cho vector khác nhau, nên nếu CSDL đã lưu vector cũ thì phải tạo lại. Muốn giữ model cũ: `EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2`. Chênh lệch giữa hai model trên dữ liệu thử nghiệm nằm trong sai số thống kê.
- **Số liệu của /classify-level** (notebook 03c, tập gold 172 CV từ một nguồn, nhãn do AI gán và có người rà soát): kết hợp ngày tháng + số năm + mô hình đạt accuracy 0.847 (khoảng tin cậy 0.79–0.90), macro-F1 0.643; luôn đoán "Senior" đạt 0.701. Gold chỉ có 4 CV Fresher/Intern và 14 CV Junior nên kết quả các lớp thấp chưa chắc chắn. Mô hình học máy đứng riêng (train trên Djinni) chỉ hơn mốc "luôn đoán Senior" một chút.
- **`PRESENT_ANCHOR`:** khi đánh giá, "Present/Current" được tính bằng năm lớn nhất trong CV (`cv_max_year`) vì CV trong gold là CV cũ. Với CV mới tải lên, dịch vụ mặc định dùng ngày hôm nay (`today`). **Cách này chưa được kiểm chứng trên dữ liệu có nhãn**, nên đừng trích số liệu độ chính xác ở trên cho chế độ `today`.
- **Chưa kiểm thử trên file thật:** đọc file PDF thật (chỉ kiểm thử DOCX và các trường hợp lỗi), nạp embedding model và mô hình DistilBERT (các bài kiểm thử dùng bản giả). Hãy thử bằng vài CV thật của bạn trước khi tích hợp.
- Bộ ước lượng là heuristic bằng quy tắc: dễ sai với CV scan (ảnh), CV không có ngày tháng, CV ghi ngày tháng theo kiểu lạ, và các khoảng thời gian không phải việc làm (dự án, tình nguyện). Danh sách skill không đầy đủ.
- Level chỉ là **gợi ý để nhà tuyển dụng tham khảo**, không nên dùng để tự động loại ứng viên.
