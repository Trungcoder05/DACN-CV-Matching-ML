# CV–JD GNN — Đồ án chuyên ngành

## Chạy bản mã nguồn tải từ GitHub

Trong repository `Trungcoder05/DACN-CV-Matching-ML`, mã nguồn này nằm trong `cvjd_gnn/`. Các đường dẫn và kết quả thực nghiệm bên dưới mô tả máy phát triển; bản GitHub không kèm CV cá nhân, Excel/PDF chứa dữ liệu gốc, checkpoint riêng, môi trường Python hoặc cache.

Mở PowerShell trong `cvjd_gnn`, cài `uv`, rồi chạy:

```powershell
.\scripts\setup.ps1 -WithOcr
.\.venv\Scripts\python.exe -m cvjd_gnn make-demo --output data/demo --cvs 60
.\.venv\Scripts\python.exe -m cvjd_gnn train --data data/demo --output runs/demo --config configs/train.json
.\.venv\Scripts\python.exe -X utf8 -m cvjd_gnn web --port 8000
```

Mở http://127.0.0.1:8000. Chỉ tạo dữ liệu/run demo khi thư mục đích chưa tồn tại. Demo dùng dữ liệu giả lập để chạy thử; muốn suy luận GNN với dữ liệu thực, chuẩn bị ba CSV theo `docs/DATA_FORMAT.md` và huấn luyện một run riêng. Khi chưa có checkpoint thực, chế độ tìm tin sử dụng đối chiếu kỹ năng và hiển thị cảnh báo. Các script xuất báo cáo/Excel cần dữ liệu và kết quả chạy tương ứng trên máy của bạn. OCR dùng trọng số có sẵn; cài OCR không đồng nghĩa huấn luyện lại GNN.

Dự án Python phân tích mức phù hợp giữa CV và vị trí thực tập CNTT bằng **GNN GraphSAGE trên đồ thị nhiều loại nút**, triển khai trực tiếp bằng PyTorch. Code chạy trên CPU, tự huấn luyện mô hình, không gọi API AI. Có pipeline dữ liệu, mô hình đối chứng, lưu checkpoint, đánh giá và chấm CV mới.

**Trạng thái 22/11/2026:** web đọc CV PDF/DOCX/ảnh, nhận diện kỹ năng và lấy tin tuyển dụng công khai. Có GNN `team_weak_v1` học trên 3.674 CV / 11.022 cặp từ file nhóm bằng nhãn heuristic; chưa có kiểm chứng bằng nhãn chuyên gia. Macro-F1 test 0,460, thấp hơn quy tắc kỹ năng 0,645. Đây là bản thử nghiệm, chưa phải hệ thống tư vấn tuyển dụng đã xác nhận chất lượng. Xem [báo cáo cập nhật](reports/real_cv_update.md).

## Chạy lại web sau khi tắt máy

**Cập nhật 28/11/2026:** đã thử ảnh CV IT thực tế qua trình duyệt: nhận 42 kỹ năng (trước sửa: 15), nhận ra mục dự án khi tiêu đề OCR bị lỗi. Bổ sung Rails, Next.js, công cụ kiểm thử, cloud và các tên viết khác nhau; lọc tin HR/cơ khí và bỏ kết quả không có kỹ năng chuyên môn trùng. Kỹ năng chưa nằm trong danh mục GNN được ghi rõ, vẫn dùng để đối chiếu tin. Bộ kiểm thử đạt 60/60; kiểm tra upload ảnh, hai cách xếp hạng và giao diện mobile đều đạt. Xem [minh chứng không chứa nguyên văn CV](reports/real_image_cv_fixed_20261128.json). Đây là sửa bộ nhận diện/quy tắc lọc, chưa huấn luyện lại hoặc chứng minh chất lượng GNN trên CV thật.

Nhấp đúp `start_web.cmd`, hoặc chạy trong PowerShell tại thư mục dự án:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m cvjd_gnn web --port 8000
```

Mở **http://127.0.0.1:8000**, chọn **CV thật · Tìm tin đang tuyển**, tải tệp rồi kiểm tra văn bản đã đọc và bấm **Phân tích CV**. Không cần huấn luyện lại sau mỗi lần khởi động. Giữ cửa sổ chạy web mở; Ctrl+C để dừng. Nếu web đang chạy sẵn, chỉ cần mở lại địa chỉ và Ctrl+F5.

- PDF có lớp văn bản, DOCX, PNG/JPG, TXT/JSON; tối đa 8 MB và 15 trang PDF. Ảnh dùng **Tesseract LSTM Việt–Anh** với mô hình `tessdata_best` đã huấn luyện sẵn. Không tự thay chữ theo CV mẫu. OCR có thể còn sai dấu/tên riêng; người dùng kiểm tra và sửa trước khi phân tích. PDF scan cần xuất ảnh để OCR. DOC cũ cần lưu thành DOCX.
- CV tải lên xử lý trong bộ nhớ, không tự lưu hoặc dùng lại để train. Nội dung CV không gửi tới nguồn tuyển dụng. OCR chạy cục bộ; giao diện cho sửa nội dung trước khi phân tích.
- Việt Nam: tối đa 40 tin CNTT từ 200 tin gần nhất của Bosch trên SmartRecruiters; quốc tế: một trang tin Arbeitnow, chủ yếu châu Âu. Nguồn không bao phủ mọi công ty. Bộ lọc thực tập/junior dựa trên tên tin và metadata, không xác nhận tất cả điều kiện ứng tuyển.
- Tải tin khi có yêu cầu, cache 15 phút; ghi giờ tải, nguồn và link gốc. Khi nguồn lỗi, báo rõ dữ liệu cũ hoặc không có tin; không tạo tin giả. Đây là cập nhật định kỳ theo yêu cầu, không phải dữ liệu tức thời bảo đảm còn hạn.
- Mặc định xếp theo số kỹ năng trùng; có tùy chọn GNN thử nghiệm cho JD mới. Tỷ lệ kỹ năng và điểm GNN là hai đại lượng riêng. Bộ demo không chấm tin tuyển dụng thật.
- Web hiện phục vụ trên máy này (`127.0.0.1`); chưa triển khai tên miền/HTTPS cho người ngoài truy cập.

### Cài OCR tiếng Việt trên máy khác

```powershell
.\scripts\setup.ps1 -WithOcr
```

Hoặc cài riêng trên môi trường đã có:

```powershell
uv pip install --python .venv\Scripts\python.exe tesserocr==2.13.0 pillow==13.0.0
.\.venv\Scripts\python.exe -X utf8 scripts\setup_ocr.py
```

Khởi động lại web sau khi cài. Bộ nhận dạng và trọng số chạy tại máy, không gửi ảnh CV ra ngoài. Lần cài đầu tải khoảng 28 MB trọng số từ [tessdata_best](https://github.com/tesseract-ocr/tessdata_best), có revision và SHA-256 trong `models/ocr/provenance.json`; script kiểm tra hash trước khi sử dụng tệp tải về. Nếu đặt mô hình ở nơi khác, cấu hình `CVJD_OCR_DATA` tới thư mục chứa `vie.traineddata` và `eng.traineddata`. Máy Windows chưa cài bộ này dùng Windows OCR dự phòng và hiển thị cảnh báo rõ ngôn ngữ.

Đây là **tích hợp mô hình OCR đã huấn luyện sẵn**, chưa fine-tune OCR hoặc GNN trên ảnh CV của người dùng. Đo thêm nhiều CV có bản chép đúng và tập test độc lập trước khi quyết định fine-tune. Minh chứng thử ảnh hiện tại: [vietnamese_ocr_check_20261128.json](reports/vietnamese_ocr_check_20261128.json); số cụm đúng chỉ tính trên các cụm được chọn để kiểm tra, không phải độ chính xác toàn bộ CV.

## Nguồn dataset mới

Đã tải [VietJobs của VinNLP](https://github.com/VinNLP/VietJobs): 48.092 JD đa ngành, giai đoạn 7–10/2025. Trong đó 1.906 bản ghi ngành CNTT, còn 1.857 JD khác nhau sau loại trùng tiêu đề+nội dung. Đây là dữ liệu JD lịch sử, **không phải 48.092 CV hay cặp CV–JD có nhãn**. Chưa ghép hoặc tạo nhãn giả để gọi là dữ liệu huấn luyện hoàn chỉnh.

- Gốc và thông tin nguồn/checksum: `data/raw/vietjobs/`.
- Bảng `jobs.csv` theo schema dự án: `data/reference/vietjobs_it/`.
- Tái tạo: `.\.venv\Scripts\python.exe -X utf8 scripts/fetch_vietjobs.py` (tải bản cố định theo revision nếu chưa có).
- Dataset nhóm dùng train thử: `data/processed/team_weak_v1/`; checkpoint và đối chứng: `runs/team_weak_v1/`. File tổng hợp gốc không bị sửa.

## Mở và chạy trên máy này

Mở PowerShell tại `D:\DACN-CNPM`. Môi trường `.venv` đã được tạo. Không bắt buộc kích hoạt môi trường:

```powershell
.\.venv\Scripts\python.exe -m cvjd_gnn --help
```

Một bộ demo và run thử đã được tạo tại `data/demo` và `runs/demo`. Xem dự đoán của run đó:

```powershell
.\.venv\Scripts\python.exe -m cvjd_gnn predict --run runs/demo --cv-json data/demo/sample_cv.json --top-k 3
```

Để chạy lại từ đầu, dùng thư mục mới; code không ghi đè dataset/run đã có:

```powershell
.\.venv\Scripts\python.exe -m cvjd_gnn make-demo --output data/demo_new --cvs 60
.\.venv\Scripts\python.exe -m cvjd_gnn validate --data data/demo_new --for-training
.\.venv\Scripts\python.exe -m cvjd_gnn train --data data/demo_new --output runs/demo_new --config configs/train.json
.\.venv\Scripts\python.exe -m cvjd_gnn evaluate --run runs/demo_new --data data/demo_new
.\.venv\Scripts\python.exe -m cvjd_gnn predict --run runs/demo_new --cv-json data/demo_new/sample_cv.json --output runs/demo_new/prediction.csv
```

## Khi có dữ liệu hoàn chỉnh

Có hai cách đưa dữ liệu vào.

**Cách 1 — Ba bảng CSV chuẩn.** Lấy tiêu đề cột từ `data/templates/`, điền dữ liệu và lưu thành:

```text
data/raw/final/
  cvs.csv
  jobs.csv
  pairs.csv
```

Quy cách cột và nhãn được mô tả trong [docs/DATA_FORMAT.md](docs/DATA_FORMAT.md). Nếu chưa chia tập, để trống toàn bộ cột `split`; lệnh `prepare` sẽ chia khoảng 70/15/15 theo nhóm nội dung CV. Nếu đã chia, điền đầy đủ `train`, `validation`, `test`.

```powershell
.\.venv\Scripts\python.exe -m cvjd_gnn prepare --data data/raw/final --output data/processed/final
.\.venv\Scripts\python.exe -m cvjd_gnn validate --data data/processed/final --for-training
.\.venv\Scripts\python.exe -m cvjd_gnn train --data data/processed/final --output runs/final_v1 --config configs/train.json
.\.venv\Scripts\python.exe -m cvjd_gnn evaluate --run runs/final_v1 --data data/processed/final
```

**Cách 2 — CSV tổng hợp giống file của nhóm.** Adapter đọc các cột `cv_id`, `cv_text`, `cv_skills_extracted`, `jd_id`, `jd_description`, `jd_required_skills`, `human_label`; dùng thêm `data_split` và thông tin nguồn nếu có.

```powershell
.\.venv\Scripts\python.exe -m cvjd_gnn import-wide --input 'C:\duong-dan\dataset_hoan_chinh.csv' --output data/processed/final
.\.venv\Scripts\python.exe -m cvjd_gnn validate --data data/processed/final --for-training
.\.venv\Scripts\python.exe -m cvjd_gnn train --data data/processed/final --output runs/final_v1 --config configs/train.json
```

Mặc định chỉ lấy `human_label`; ô trống được giữ trống. Code không tự đổi nhãn heuristic thành nhãn người. Có thể thay `--label-column` nếu tên cột của nhóm khác.

Nếu cần **thử nghiệm riêng với nhãn yếu**, phải khai báo rõ ở cả bước nhập và huấn luyện:

```powershell
.\.venv\Scripts\python.exe -m cvjd_gnn import-wide --input 'C:\duong-dan\dataset.csv' --output data/processed/weak_v1 --label-column heuristic_label --label-source heuristic
.\.venv\Scripts\python.exe -m cvjd_gnn train --data data/processed/weak_v1 --output runs/weak_v1 --allow-weak-labels --config configs/train.json
```

Nhãn yếu được ghi rõ trong metrics và run manifest. Không dùng kết quả học nhãn quy tắc để khẳng định độ chính xác với đánh giá chuyên gia. Pipeline không tự nhân bản mẫu để đạt 3.000; cần thống nhất với giảng viên số lượng CV, JD hoặc cặp được yêu cầu và tính số hợp lệ sau làm sạch.

## Dự đoán cho CV mới

Tạo JSON UTF-8 như sau:

```json
{
  "cv_text": "Nội dung CV đầy đủ...",
  "cv_skills": ["Python", "SQL", "Git"]
}
```

```powershell
.\.venv\Scripts\python.exe -m cvjd_gnn predict --run runs/final_v1 --cv-json data/raw/cv_moi.json --top-k 5 --output runs/final_v1/prediction_001.csv
```

Cũng nhận file văn bản qua `--cv-text data/raw/cv_moi.txt`; khi không có danh sách kỹ năng, CLI dùng từ điển kỹ năng đã biết để tìm từ khóa. Để tải PDF/DOCX/ảnh và xem bản trích xuất, dùng web như hướng dẫn đầu trang.

Kết quả gồm vị trí, lớp dự đoán, điểm xếp hạng 0–100 và kỹ năng trùng/thiếu. Điểm bằng `100 × (0.5 × p_medium + p_high)`, không phải xác suất được tuyển. Danh sách kỹ năng trùng/thiếu là đối chiếu kỹ năng, không phải giải thích nhân quả của GNN.

## Mô hình và cách đánh giá

- Nút: CV, JD, kỹ năng. Cạnh: CV ↔ kỹ năng, JD ↔ kỹ năng. Không dùng nhãn phù hợp làm cạnh đầu vào.
- Đặc trưng văn bản: TF-IDF, chỉ fit trên CV train, danh mục JD đã biết và kỹ năng trong ngữ cảnh đó. Không fit trên CV validation/test. Chuẩn hóa một số tên như ReactJS → React, NodeJS → Node.js.
- Mô hình: chiếu đặc trưng → hai lớp GraphSAGE theo từng loại quan hệ → bộ phân loại cặp CV–JD ba lớp. Với mỗi quan hệ, lấy trung bình đặc trưng hàng xóm, biến đổi tuyến tính và cộng với biến đổi của nút đích. Các tham số ở `configs/train.json`. Dùng toàn bộ hàng xóm trong đồ thị, chưa có neighbor sampling.
- Giao thức: **CV mới, danh mục JD đã biết**. CV validation/test được thêm dưới dạng nút chỉ nhận thông tin từ kỹ năng, không gửi ngược vào đồ thị ngữ cảnh. Các CV truy vấn không ảnh hưởng lẫn nhau. Chưa đánh giá JD hoàn toàn mới.
- Huấn luyện: cross entropy có trọng số theo lớp của train, AdamW, dừng sớm và chọn checkpoint theo macro-F1 validation; dùng validation loss để phân xử khi hòa. Chỉ chấm test sau khi chọn checkpoint.
- Đối chứng: luôn đoán lớp phổ biến nhất của train; quy tắc trùng kỹ năng; TF-IDF cosine + logistic regression học trên train.
- Đánh giá: accuracy, macro-F1, precision/recall/F1 theo lớp, ma trận nhầm lẫn. Có xếp hạng khi suy luận; chưa báo cáo Recall@K/NDCG vì cần tập ứng viên có nhãn đủ để đánh giá xếp hạng.

TF-IDF là biểu diễn khởi đầu để pipeline gọn và chạy CPU. Từ vựng gồm unigram/bigram; `idf = log((1 + số tài liệu)/(1 + số tài liệu chứa từ)) + 1`, `tf = 1 + log(số lần xuất hiện)`, sau đó chuẩn hóa L2. Các phép tính này và logistic regression đối chứng dùng thư viện chuẩn/PyTorch. Không cần NumPy, SciPy, scikit-learn hay PyTorch Geometric cho bản triển khai này.

Dữ liệu khác ngôn ngữ hoặc nhiều cách diễn đạt có thể cần encoder đa ngôn ngữ sau này. Code không bảo đảm GNN tốt hơn mô hình đối chứng; cần đo bằng dữ liệu thật và tập nhãn độc lập.

## Kết quả của mỗi lần chạy

```text
runs/<ten-run>/
  model.pt               # trọng số checkpoint tốt nhất
  text_encoder.json      # từ vựng + IDF, phục hồi không fit lại
  graph_context.pt       # đồ thị ngữ cảnh của train + JD đã biết
  graph_metadata.json    # ánh xạ node
  job_catalog.json       # danh mục công việc để suy luận
  run.json               # config, phiên bản thư viện, nguồn nhãn, hash dữ liệu
  metrics.json           # GNN và các đối chứng
  history.csv            # loss và macro-F1 qua từng epoch
  test_predictions.csv   # dự đoán từng cặp test
```

`evaluate` kiểm tra hash để không vô tình đánh giá một checkpoint với dataset đã thay đổi. Dùng dataset thay đổi thì tạo run mới. Run vẫn chứa đặc trưng xuất phát từ dữ liệu; `data/raw`, `data/processed`, `.venv` và `runs` được loại khỏi Git mặc định.

## Cài lại trên máy khác

Cần `uv`. Đã cố định Python 3.12 và thư viện trong `uv.lock`; mặc định tải PyTorch CPU, không cần GPU:

```powershell
.\scripts\setup.ps1
```

Lệnh trên cài vào `.venv`, đặt Python tải về trong `.python` và cache trong `.cache`. Nếu dùng GPU, cần chủ động đổi bản PyTorch, tạo lại lock và kiểm thử môi trường trước khi đặt `device` thành `cuda`.

## Kiểm thử và cấu trúc code

```powershell
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
.\.venv\Scripts\ruff.exe check src tests
```

| File | Vai trò |
|---|---|
| `src/cvjd_gnn/data.py` | Schema, chuẩn hóa, chia tập, nhập CSV và kiểm tra |
| `src/cvjd_gnn/features.py` | TF-IDF và lưu/tải bộ mã hóa |
| `src/cvjd_gnn/graph.py` | Dựng đồ thị và gắn CV mới |
| `src/cvjd_gnn/model.py` | GNN GraphSAGE và phân loại cặp |
| `src/cvjd_gnn/training.py` | Huấn luyện, chọn checkpoint, ghi kết quả |
| `src/cvjd_gnn/metrics.py` | Chỉ số và các mô hình đối chứng |
| `src/cvjd_gnn/predict.py` | Dự đoán CV mới và đánh giá lại |
| `src/cvjd_gnn/cli.py` | Các lệnh sử dụng |
| `scripts/audit_dataset.py` | Script kiểm tra CSV tổng hợp ở bước trước |
| `reports/dataset_audit_vi.md` | Nhận xét bộ dữ liệu nhóm đã gửi |

Tham khảo thuật toán: [bài báo GraphSAGE — Hamilton, Ying, Leskovec](https://arxiv.org/abs/1706.02216). Phép tổng hợp hàng xóm dùng [PyTorch Tensor.index_add_](https://docs.pytorch.org/docs/stable/generated/torch.Tensor.index_add_.html).
