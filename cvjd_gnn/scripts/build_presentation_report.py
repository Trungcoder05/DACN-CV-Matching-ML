"""Build a local, evidence-based presentation and its review bundle.

HTML is rendered to PDF by render_presentation.cjs. A separate --finalize step
embeds the Excel dataset and reproducible source bundle, then verifies them.
"""
import argparse
import base64
import csv
import hashlib
import html
import json
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cvjd_gnn.data import normalize_skills
from pypdf import PdfReader, PdfWriter

OUT = ROOT / "reports/presentation_2026-11-28"
FINAL = ROOT / "reports/BAO_CAO_TONG_HOP_CV_JD_GNN.pdf"
EXCEL = ROOT / "data/exports/TOAN_BO_DATASET_DA_DUNG_TRAIN_GNN.xlsx"
ZIP = OUT / "MA_NGUON_DU_LIEU_VA_MO_HINH.zip"
RUN = ROOT / "runs/team_weak_v1"


def readj(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def readcsv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def esc(value):
    return html.escape(str(value), quote=True)


def table(headers, rows, cls=""):
    return '<table class="' + cls + '"><thead><tr>' + ''.join('<th>' + esc(x) + '</th>' for x in headers) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join('<td>' + esc(v) + '</td>' for v in row) + '</tr>' for row in rows) + '</tbody></table>'


def cards(items):
    return '<div class="cards">' + ''.join(f'<article class="card"><h3>{title}</h3><p>{text}</p></article>' for title, text in items) + '</div>'


def callout(text, kind="note"):
    return f'<div class="callout {kind}">{text}</div>'


def shot(name, x, y, width, height, scale):
    encoded = base64.b64encode((ROOT / 'reports' / name).read_bytes()).decode()
    native = int.from_bytes((ROOT / 'reports' / name).read_bytes()[16:20], 'big')
    return f'<div class="shot" style="width:{width*scale}px;height:{height*scale}px"><img alt="Ảnh giao diện đã kiểm thử; xem ngày trong chú thích" src="data:image/png;base64,{encoded}" style="width:{native*scale}px;left:{-x*scale}px;top:{-y*scale}px"></div>'


def build_bundle():
    selected = set()
    for folder in ["src", "configs", "docs", "tests", "data/processed/team_weak_v1", "data/demo", "data/templates", "data/reference/vietjobs_it", "runs/team_weak_v1", "runs/demo", "runs/demo_try_01"]:
        selected.update(p for p in (ROOT / folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix not in {'.pyc', '.pyo'})
    for name in ["README.md", "pyproject.toml", "uv.lock", ".python-version", ".gitignore", "start_web.cmd",
                 "scripts/setup.ps1", "scripts/audit_dataset.py", "scripts/fetch_vietjobs.py",
                 "data/raw/vietjobs/provenance.json", "reports/dataset_audit.json", "reports/dataset_audit_vi.md",
                 "reports/real_cv_update.md", "reports/browser_smoke.json", "reports/live_smoke.json",
                 "reports/web_desktop.png", "reports/web_mobile.png",
                 "reports/real_image_cv_fixed_20261128.json", "reports/real_image_cv_fixed_results_20261128.png",
                 "scripts/check_it_cv_image.cjs"]:
        selected.add(ROOT / name)
    evidence = {"review_date": "2026-11-28", "pytest": {"passed": 60, "failed": 0, "seconds": 2.83},
                "ruff": "All checks passed: src tests", "browser_and_live_snapshot_date": "2026-11-28",
                "training_run_date": "2026-11-22", "note": "No retraining performed for this presentation."}
    (OUT / 'verification_evidence.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    selected.add(OUT / 'verification_evidence.json')
    manifest = []
    with zipfile.ZipFile(ZIP, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(selected):
            relative = path.relative_to(ROOT).as_posix()
            archive.write(path, 'CVJD_GNN/' + relative)
            manifest.append({'path': relative, 'bytes': path.stat().st_size, 'sha256': sha(path)})
        archive.writestr('CVJD_GNN/HUONG_DAN_GOI.txt',
            'GOI MINH CHUNG DO AN CV-JD GNN - 28/11/2026\n\n'
            'Giai nen thu muc CVJD_GNN. Ma nguon, CSV dau vao va checkpoint da luu deu co trong goi.\n'
            'Windows: cai uv, mo PowerShell trong thu muc va chay .\\scripts\\setup.ps1; sau do mo start_web.cmd.\n'
            'Can Internet de cai thu vien lan dau; OCR anh dung Windows OCR. Python 3.12, PyTorch CPU.\n'
            'Khong can train lai de dung checkpoint co san. README.md co lenh train/evaluate/predict.\n'
            'Bo Team dung nhan heuristic; bo Demo la du lieu gia lap. Khong coi metric nay la danh gia chuyen gia.\n'
            'CV goc chua xac minh nguon va quyen su dung; goi nay chua nguyen van du lieu da dung.\n'
            'Khong dong goi .venv, .python, cache, tai lieu don may hoac VietJobs.csv 103 MB chua dung train.\n'
            'Co 1857 JD tham khao va provenance; tai lai corpus VietJobs bang scripts/fetch_vietjobs.py neu can.\n'
            'Tep Excel di kem PDF la ban xem du lieu; chuong trinh train doc cac CSV trong data/.\n'
            'Anh web cu ngay 22/11; real_image_cv_fixed ngay 28/11/2026. Kiem tra han ung tuyen o tin goc.\n'
            'CV anh that chi dung test; khong kem anh goc, van ban OCR hay them vao dataset train.\n'
            'scripts/check_it_cv_image.cjs can npm install --prefix .cache/browser-qa playwright va Chrome.\n')
        archive.writestr('CVJD_GNN/FILE_MANIFEST.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    with zipfile.ZipFile(ZIP) as archive:
        if archive.testzip() is not None:
            raise ValueError('Corrupt review bundle')
    return manifest


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    run = readj(RUN / 'run.json')
    metrics = readj(RUN / 'metrics.json')
    graph = readj(RUN / 'graph_metadata.json')
    for filename, digest in run['data_sha256'].items():
        if sha(ROOT / 'data/processed/team_weak_v1' / filename) != digest:
            raise ValueError('Input no longer matches training record')
    cvs = readcsv(ROOT / 'data/processed/team_weak_v1/cvs.csv')
    jobs = readcsv(ROOT / 'data/processed/team_weak_v1/jobs.csv')
    train_ids = set(graph['cv_ids'])
    cv_edges = sum(len(normalize_skills(r['cv_skills'])) for r in cvs if r['cv_id'] in train_ids)
    jd_edges = sum(len(normalize_skills(r['jd_skills'])) for r in jobs)
    manifest = build_bundle()
    pages = []

    def page(label, title, body, source=''):
        index = len(pages) + 1
        pages.append(f'<section class="page" id="p{index}"><div class="topline">CVMatch · Đồ án chuyên ngành CNPM<span>28 / 11 / 2026</span></div><div class="content"><div class="eyebrow">{label}</div><h1>{title}</h1>{body}</div><footer><span>{source or "CV–JD GNN · Báo cáo tiến độ và minh chứng thực hiện"}</span><b>{index:02d}</b></footer></section>')

    page('01 · Tổng quan', 'Phân tích CV và gợi ý công việc<br>với mạng nơ-ron đồ thị GNN',
         '<p class="lead">Ứng dụng Python đọc hồ sơ, đối chiếu kỹ năng và xếp hạng mức phù hợp CV–JD; giao diện web hỗ trợ tìm tin tuyển dụng có nguồn.</p>'
         + '<div class="stats"><div><strong>3.674</strong><span>CV trong bộ chính</span></div><div><strong>11.022</strong><span>cặp CV–JD có nhãn yếu</span></div><div><strong>GraphSAGE</strong><span>tự huấn luyện bằng PyTorch</span></div></div>'
         + cards([('Đã thực hiện', 'Pipeline dữ liệu, GNN, mô hình đối chứng, lưu checkpoint và giao diện đọc CV.'), ('Đã kiểm chứng', 'Hash dữ liệu khớp lần train; 60 kiểm thử Python đạt, Ruff đạt; thử ảnh CV IT thực tế.'), ('Cần hoàn thiện', 'Xác minh nguồn CV, bổ sung nhãn người đánh giá và đo khả năng xử lý CV/JD mới.')])
         + callout('<b>Trạng thái nghiên cứu:</b> đã có mô hình và sản phẩm thử nghiệm. Nhãn hiện do quy tắc tạo; GNN chưa vượt đối chứng trùng kỹ năng.', 'warning'))

    page('02 · Bài toán & phạm vi', 'Đầu ra cần giải quyết cho người dùng',
         '<div class="cols"><div><h2>Đầu vào</h2><p>CV dạng PDF có văn bản, DOCX, TXT/JSON hoặc ảnh PNG/JPG. Người dùng kiểm tra và sửa văn bản trích xuất trước khi phân tích.</p><h2>Đầu ra</h2><ul><li>Các kỹ năng đã nhận diện, kỹ năng trùng và thiếu.</li><li>Dấu hiệu các mục học vấn, kinh nghiệm, dự án.</li><li>Danh sách vị trí, công ty, địa điểm và đường dẫn tin gốc.</li><li>Điểm GNN thử nghiệm cho mức phù hợp CV–JD.</li></ul></div><div>'
         + table(['Yêu cầu chuyên ngành', 'Phần đã triển khai'], [('Có ML/DL thực sự', 'Huấn luyện và đánh giá GNN bằng Python/PyTorch'), ('Bắt buộc dùng GNN', 'Đồ thị CV–kỹ năng–JD; lớp GraphSAGE có trọng số học'), ('Dataset vài nghìn mẫu', '3.674 CV riêng biệt; 2.589 CV thuộc tập train'), ('Không chỉ web gọi API AI', 'Mô hình chạy cục bộ; API ngoài chỉ lấy tin tuyển dụng')])
         + '</div></div>' + callout('Phạm vi thử nghiệm: thực tập/CNTT và các vị trí liên quan. Đây là hỗ trợ tìm hiểu mức phù hợp, không thay thế quyết định của nhà tuyển dụng.'))

    split_rows = [(s, run['dataset']['splits'][s]['cvs'], run['dataset']['splits'][s]['labelled_pairs'], purpose) for s, purpose in [('train', 'Cập nhật trọng số'), ('validation', 'Chọn checkpoint / dừng sớm'), ('test', 'Đánh giá sau khi chọn mô hình')]]
    page('03 · Dữ liệu thực tế', 'Phân biệt dữ liệu đã train và dữ liệu tham khảo',
         table(['Bộ dữ liệu', 'Quy mô', 'Vai trò / trạng thái'], [('Bộ nhóm · team_weak_v1', '3.674 CV · 21 JD · 11.022 cặp', 'Đã dùng trong huấn luyện và đánh giá; nhãn heuristic'), ('Demo', '60 CV giả lập · 3 JD · 180 cặp', 'Kiểm thử luồng; không dùng làm kết quả nghiên cứu'), ('VietJobs', '48.092 JD gốc; 1.857 JD CNTT sau lọc', 'Dữ liệu lịch sử; chưa dùng train run hiện tại [2]')])
         + '<h2>Bộ chính được chia theo CV</h2>' + table(['Tập', 'CV', 'Cặp CV–JD', 'Mục đích'], split_rows)
         + callout('11.022 là số <b>cặp</b>, không phải 11.022 CV. Số CV trực tiếp dùng cập nhật trọng số là 2.589. Không cộng JD tham khảo hoặc mẫu demo vào quy mô train chính.'),
         'Nguồn: run.json · manifest dữ liệu · nguồn VietJobs [2]')

    page('04 · Chất lượng dữ liệu', 'Các nhãn hiện tại là nhãn yếu',
         '<div class="cols"><div><h2>Nguồn nhãn</h2><p>File nhóm gán mức Thấp / Trung bình / Cao theo tỷ lệ kỹ năng trùng. Pipeline giữ nhãn với <code>label_source=heuristic</code>.</p>'
         + table(['Mức nhãn trong file gốc', 'Ngưỡng tỷ lệ trùng'], [('Thấp', 'Dưới 40%'), ('Trung bình', 'Từ 40% đến dưới 60%'), ('Cao', 'Từ 60% trở lên')])
         + '<p class="small">Các quy tắc chuẩn hóa kỹ năng của mô hình đối chứng có thể khác cách nhóm sinh nhãn, nên đối chứng không nhất thiết đạt 100%.</p></div><div><h2>Kiểm tra đã có</h2><ul><li>3.674 văn bản CV khác nhau theo kiểm tra chuẩn hóa.</li><li>Không trùng cặp CV–JD; mỗi CV có 3 cặp.</li><li>Không có CV đi qua nhiều tập train/validation/test.</li><li>Hash các CSV khớp dữ liệu được ghi ở lần train.</li></ul><h2>Chưa xác minh</h2><p>Nguồn CV gốc, danh tính thật, quyền sử dụng và mức phù hợp thực tập. Cột nhãn do con người đánh giá hiện còn trống.</p></div></div>'
         + callout('Kết quả hiện đo khả năng học lại nhãn quy tắc. Chưa đủ để kết luận mô hình phân tích CV thực tế chính xác.', 'warning'), 'Nguồn: reports/dataset_audit.json · runs/team_weak_v1/run.json')

    diagram = '''<svg viewBox="0 0 900 230" class="graph" aria-label="Đồ thị ba loại nút"><defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto-start-reverse"><path d="M0,0 L8,4 L0,8 z" fill="#408c7c"/></marker></defs><path d="M235 105 L365 105 M535 105 L665 105" stroke="#408c7c" stroke-width="3" marker-start="url(#arrow)" marker-end="url(#arrow)"/><rect x="30" y="45" width="205" height="120" rx="16" fill="#e8f2ef"/><rect x="365" y="45" width="170" height="120" rx="16" fill="#0b5b49"/><rect x="665" y="45" width="205" height="120" rx="16" fill="#e8f2ef"/><g text-anchor="middle" font-family="Arial"><text x="132" y="90" font-size="22" fill="#183d36">CV train</text><text x="132" y="126" font-size="27" fill="#183d36">2.589 nút</text><text x="450" y="90" font-size="22" fill="white">Kỹ năng</text><text x="450" y="126" font-size="27" fill="white">90 nút</text><text x="768" y="90" font-size="22" fill="#183d36">JD đã biết</text><text x="768" y="126" font-size="27" fill="#183d36">21 nút</text><text x="300" y="191" font-size="16" fill="#526762">có kỹ năng</text><text x="600" y="191" font-size="16" fill="#526762">yêu cầu kỹ năng</text></g></svg>'''
    diagram = diagram.replace('d="M235 105 L365 105 M535 105 L665 105"', 'd="M235 105 L365 105"')
    diagram = diagram.replace('<rect x="30"', '<path d="M535 105 L665 105" stroke="#408c7c" stroke-width="3" marker-start="url(#arrow)" marker-end="url(#arrow)"/><rect x="30"')
    page('05 · Thiết kế đồ thị', 'GNN học quan hệ CV – kỹ năng – JD', diagram
         + cards([('Đồ thị ngữ cảnh', f'{cv_edges:,} quan hệ CV–Skill và {jd_edges} quan hệ JD–Skill; thêm cạnh ngược cho các loại nút trong ngữ cảnh.'.replace(',', '.')), ('Đặc trưng nút', 'TF-IDF của văn bản CV, JD và tên kỹ năng; chỉ fit trên CV train và danh mục JD đã biết.'), ('CV chưa gặp', 'Chỉ nhận thông tin từ kỹ năng. CV validation/test không gửi thông tin ngược vào đồ thị train.')])
         + callout('Nhãn phù hợp CV–JD là <b>mục tiêu dự đoán</b>; không thêm nhãn vào cạnh hay đặc trưng đầu vào. Cách tổng hợp lấy cảm hứng từ GraphSAGE [1].'), 'Nguồn: graph.py · graph_metadata.json · GraphSAGE [1]')

    code = '''neighbors.index_add_(0, edges[1], source[edges[0]])
degree.index_add_(0, edges[1],
                  destination.new_ones((edges.shape[1], 1)))
neighbors = neighbors / degree.clamp_min(1)
return self.neighbor(neighbors) + self.root(destination)'''
    page('06 · Mô hình học', 'Mean GraphSAGE được cài đặt bằng PyTorch',
         '<div class="pipeline"><span>TF-IDF</span><b>→</b><span>Chiếu 64 chiều</span><b>→</b><span>2 lớp GraphSAGE</span><b>→</b><span>Phân loại 3 mức</span></div>'
         + '<div class="cols"><div><h2>Phần tổng hợp hàng xóm trong code</h2><pre>' + esc(code) + '</pre><p>Lấy trung bình đặc trưng hàng xóm; biến đổi tuyến tính thông tin hàng xóm và nút đích. Các trọng số được học khi train.</p></div><div><h2>Phân loại cặp</h2><p>Ghép biểu diễn CV và JD, chênh lệch tuyệt đối và tích từng phần tử:</p><pre>[CV, JD, |CV − JD|, CV × JD]</pre><p>Đưa qua MLP để dự đoán <b>low / medium / high</b>. Mô hình không dùng dịch vụ AI bên ngoài.</p><p class="small">Triển khai mean aggregation trên toàn bộ hàng xóm; chưa dùng neighbor sampling và không tuyên bố tái tạo toàn bộ thí nghiệm của bài báo gốc.</p></div></div>', 'Nguồn: src/cvjd_gnn/model.py · GraphSAGE [1]')

    cfg = run['config']
    page('07 · Huấn luyện', 'Thiết lập và cách chọn checkpoint',
         '<div class="cols"><div>' + table(['Tham số', 'Giá trị'], [('Python / PyTorch', '3.12 / 2.7.1+cpu'), ('Thiết bị', 'CPU · 2 luồng PyTorch'), ('Đặc trưng tối đa', cfg['max_features']), ('Hidden / số lớp / dropout', '64 / 2 / 0,2'), ('Optimizer / learning rate', 'AdamW / 0,003'), ('Weight decay / seed', '0,0001 / 42'), ('Epoch tối đa / patience', '60 / 12')])
         + '</div><div><h2>Quy trình đánh giá</h2><ol><li>Fit bộ mã hóa trên ngữ cảnh train.</li><li>Học bằng cross entropy có trọng số lớp.</li><li>Chọn theo macro-F1 validation; dùng loss khi cần phân xử.</li><li>Chỉ chấm test sau khi chọn checkpoint.</li></ol><div class="stats smallstats"><div><strong>26</strong><span>epoch được chọn</span></div><div><strong>38</strong><span>epoch đã chạy</span></div></div><p class="small">Checkpoint, bộ mã hóa và đồ thị ngữ cảnh đều được lưu; không cần huấn luyện lại sau khi tắt máy.</p></div></div>', 'Nguồn: run.json · metrics.json · history.csv')

    tests = metrics['baselines']['test']
    results = [('GNN GraphSAGE', metrics['gnn']['test']), ('Luôn đoán lớp phổ biến', tests['majority']), ('Quy tắc trùng kỹ năng', tests['skill_overlap_rule']), ('TF-IDF cosine + logistic', tests['tfidf_cosine_logistic_regression'])]
    metric_rows = [(name, f"{v['accuracy']:.4f}".replace('.', ','), f"{v['macro_f1']:.4f}".replace('.', ',')) for name, v in results]
    page('08 · Kết quả test', 'GNN chưa vượt đối chứng trùng kỹ năng',
         table(['Phương pháp', 'Accuracy', 'Macro-F1'], metric_rows, 'results')
         + '<div class="cols"><div><h2>Vì sao ưu tiên macro-F1?</h2><p>Tập test có 1.404/1.593 cặp thuộc lớp low (88,1%). Luôn đoán low vẫn có accuracy cao, nhưng bỏ qua hai lớp còn lại.</p></div><div><h2>Diễn giải đúng kết quả</h2><p>GNN đạt macro-F1 <b>0,4600</b>, cao hơn majority và TF-IDF cosine trong lần chạy này; thấp hơn quy tắc kỹ năng <b>0,6446</b>.</p></div></div>'
         + callout('Các chỉ số được đo trên <b>nhãn heuristic</b>. Chưa có kết quả trên nhãn chuyên gia, chưa chứng minh khả năng tuyển dụng thực tế hoặc ưu thế trên CV tiếng Việt.', 'warning'), 'Nguồn: runs/team_weak_v1/metrics.json · test 1.593 cặp')

    # Additional presentation pages are appended below.
    append_product_pages(page, run, metrics, manifest)
    style = '''@page{size:A4 landscape;margin:0}*{box-sizing:border-box}html,body{margin:0;padding:0;background:#dce4e0;color:#1c3731;font-family:Arial,sans-serif;font-size:17px;line-height:1.48}body{-webkit-print-color-adjust:exact;print-color-adjust:exact}.page{width:297mm;height:210mm;background:#fffdf8;padding:14mm 18mm 12mm;position:relative;break-after:page;margin:0;overflow:hidden}.page:last-child{break-after:auto}.topline{font-size:11px;text-transform:uppercase;letter-spacing:1.4px;color:#678078;border-bottom:1px solid #d5e0da;padding-bottom:9px;margin-bottom:18px}.topline span{float:right}.content{height:160mm}.eyebrow{font-size:12px;font-weight:bold;letter-spacing:1px;color:#307e67;text-transform:uppercase;margin-bottom:5px}h1{font-size:31px;line-height:1.18;letter-spacing:-.7px;margin:0 0 20px;color:#153e34}h2{font-size:20px;margin:17px 0 9px}h3{font-size:18px;margin:0 0 8px}p{margin:10px 0}.lead{font-size:21px;max-width:900px;line-height:1.55}.small{font-size:14px;color:#526b62}.tiny{font-size:12px;color:#526b62}.stats{display:flex;gap:18px;margin:22px 0}.stats>div{flex:1;border-top:3px solid #b8cfb9;background:#f0f4eb;padding:16px 18px}.stats strong{display:block;font-size:35px;color:#0c654d;line-height:1.3}.stats span{font-size:15px}.smallstats strong{font-size:29px}.cards{display:flex;gap:16px;margin:18px 0}.card{flex:1;background:#f1f5f1;border:1px solid #dce6dc;border-radius:10px;padding:16px}.card p{font-size:16px;margin:0}.cols{display:flex;gap:26px;align-items:flex-start}.cols>div{flex:1;min-width:0}.callout{padding:13px 17px;border-left:4px solid #267960;background:#edf5ef;font-size:16px;margin:18px 0}.warning{border-color:#b0873a;background:#fbf3e3}.pipeline{display:flex;gap:12px;align-items:center;margin:20px 0 28px}.pipeline span{background:#e7f0e9;border:1px solid #cddccf;padding:14px 15px;border-radius:10px;flex:1;text-align:center;font-weight:bold}.pipeline b{color:#4d8c77}table{border-collapse:collapse;width:100%;margin:12px 0;font-size:16px}th{background:#165842;color:white;text-align:left;font-weight:600;padding:10px 12px}td{padding:10px 12px;border-bottom:1px solid #d7e1da;vertical-align:top}tbody tr:nth-child(even){background:#f0f4ed}.results td{font-size:20px;padding:16px}.results tr:first-child td{font-weight:bold;background:#e7f2e8}.graph{display:block;width:100%;height:214px;margin:0 0 12px}ul,ol{padding-left:23px;margin:12px 0}li{margin:8px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#163c32;color:#f0fff7;padding:17px;border-radius:10px;font-family:Consolas,monospace;font-size:13px;line-height:1.6}code{font-family:Consolas,monospace;font-size:.88em;overflow-wrap:anywhere}footer{position:absolute;left:18mm;right:18mm;bottom:8mm;border-top:1px solid #d5e0da;padding-top:7px;font-size:11px;color:#657a72;display:flex;justify-content:space-between}footer span{max-width:92%}footer b{font-size:14px;color:#1a614b}.shot{position:relative;overflow:hidden;flex-shrink:0;border:1px solid #dbe4db;border-radius:8px;background:white}.shot img{position:absolute;max-width:none}.screenshotrow{display:flex;gap:22px;align-items:flex-start}.screenshotrow .annotation{flex:1}.refs p{font-size:14px;margin:9px 0}a{color:#0b6c54;text-decoration:underline}.compact h2{margin-top:12px}.compact li{margin:5px 0}.compact p{margin:7px 0}@media screen{.page{margin:20px auto;box-shadow:0 2px 18px #77928344}}'''
    html_doc = '<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Báo cáo tổng hợp CV–JD GNN</title><style>' + style + '</style></head><body>' + ''.join(pages) + '</body></html>'
    (OUT / 'presentation.html').write_text(html_doc, encoding='utf-8')
    (OUT / 'pages.json').write_text(json.dumps({'pages': len(pages), 'titles': [p.split('<h1>')[1].split('</h1>')[0].replace('<br>', ' ') for p in pages]}, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'pages': len(pages), 'bundle_bytes': ZIP.stat().st_size, 'bundle_files': len(manifest), 'cv_skill_edges_train': cv_edges, 'jd_skill_edges': jd_edges}, ensure_ascii=False))


def append_product_pages(page, run, metrics, manifest):
    page('09 · Kiến trúc sản phẩm', 'Web là lớp thao tác; GNN xử lý tại máy',
         '<div class="pipeline"><span>Trình duyệt<br>tải CV</span><b>→</b><span>Python<br>đọc / OCR</span><b>→</b><span>Chuẩn hóa<br>kỹ năng</span><b>→</b><span>Đối chiếu /<br>GNN suy luận</span><b>→</b><span>Kết quả &amp;<br>link tin gốc</span></div>'
         + '<div class="cols"><div><h2>Nhánh mô hình cục bộ</h2><ul><li>Checkpoint <code>team_weak_v1</code>, TF-IDF và đồ thị đã lưu.</li><li>PyTorch dự đoán mức phù hợp CV–JD.</li><li>CV tải lên được xử lý trong bộ nhớ; không tự đưa lại vào train.</li><li>CV không được gửi sang API tuyển dụng.</li></ul></div><div><h2>Nhánh dữ liệu công việc</h2><ul><li>Việt Nam: tin công khai của Bosch qua SmartRecruiters [3].</li><li>Quốc tế: Arbeitnow, chủ yếu châu Âu [4].</li><li>Lấy tin khi người dùng phân tích; cache tối đa 15 phút.</li><li>Hiển thị nguồn, thời gian tải, lỗi và đường dẫn gốc.</li></ul></div></div>'
         + callout('Ứng dụng hiện chạy tại <b>http://127.0.0.1:8000</b>. Đây là địa chỉ trên máy trình bày; giảng viên ở máy khác không truy cập được bằng địa chỉ này.'),
         'Nguồn: web.py · ingestion.py · jobs.py · API tuyển dụng [3], [4]')

    page('10 · Minh chứng giao diện', 'Kiểm thử ảnh CV IT thực tế qua trình duyệt',
         '<div class="screenshotrow">' + shot('real_image_cv_fixed_results_20261128.png', 0, 0, 770, 805, .54)
         + '<div class="annotation"><h2>Kết quả sau sửa</h2><ul><li>42 kỹ năng nhận diện, trước sửa là 15.</li><li>Bổ sung Rails, Next.js, PHPUnit, Google Cloud và công cụ triển khai.</li><li>Nhận ra dấu hiệu dự án dù tiêu đề OCR sai.</li><li>Ghi rõ 30 kỹ năng chưa có trong danh mục GNN.</li></ul><p class="small">Ảnh kiểm thử 28/11/2026. Chỉ lưu vùng kết quả; không đưa ảnh gốc hoặc nguyên văn CV vào gói báo cáo/train.</p></div></div>'
         + callout('Cải thiện bộ nhận diện và quy tắc lọc; chưa huấn luyện lại GNN. Một CV kiểm thử chưa chứng minh chất lượng trên mọi CV thực tế.'),
         'Minh chứng: real_image_cv_fixed_20261128.json · real_image_cv_fixed_results_20261128.png')

    page('11 · Minh chứng kết quả', 'Kỹ năng phù hợp, điểm GNN và đường dẫn ứng tuyển',
         '<div class="screenshotrow">' + shot('real_image_cv_fixed_results_20261128.png', 0, 821, 770, 453, .75)
         + '<div class="annotation compact"><h2>Kết quả thử 28/11</h2><p>3 tin lập trình của Bosch có kỹ năng trùng. Loại tin HR/cơ khí và không thêm tin không trùng kỹ năng để đủ top-k.</p><h2>Hai cách xếp hạng</h2><p>Mặc định: số kỹ năng trùng.</p><p>Tùy chọn: điểm GNN thử nghiệm.</p><p class="small">Nguồn tin hạn chế; cần xem điều kiện và hạn ứng tuyển ở tin gốc.</p></div></div>'
         + '<div class="cols"><div><h2>Điểm xếp hạng GNN</h2><pre>100 × (0,5 × p_medium + p_high)</pre></div><div><h2>Ý nghĩa</h2><p>Điểm dự đoán mức phù hợp theo mô hình; <b>không phải xác suất được tuyển</b>. Kỹ năng trùng/thiếu là đối chiếu danh sách, không phải giải thích nhân quả của GNN.</p></div></div>',
         'Minh chứng: real_image_cv_fixed_20261128.json · quy tắc tính điểm trong predict.py')

    page('12 · Kiểm thử & khả năng tái hiện', 'Có bằng chứng kiểm tra và file để chạy lại',
         table(['Nội dung kiểm tra', 'Kết quả đã ghi nhận', 'Thời điểm'], [('Pytest', '60/60 kiểm thử đạt; thêm nhận diện IT và lọc nghề/tin', '28/11/2026'), ('Ruff', 'Không phát hiện lỗi theo cấu hình kiểm tra src/tests', '28/11/2026'), ('Đối chiếu dữ liệu', 'SHA-256 khớp CSV/manifest của lần train đã lưu', '28/11/2026'), ('Chrome desktop/mobile', 'Upload ảnh thật, OCR, hai cách xếp hạng; không lỗi JS/tràn trang', '28/11/2026'), ('Nguồn tuyển dụng', '3 tin lập trình sau lọc từ Bosch cho CV đã thử', '28/11/2026')])
         + '<div class="cols"><div><h2>Chạy lại web trên máy đã cài</h2><pre>.\\.venv\\Scripts\\python.exe -X utf8\n  -m cvjd_gnn web --port 8000</pre><p class="small">Gõ trên một dòng; hoặc nhấp đúp <code>start_web.cmd</code>.</p></div><div><h2>Chạy trên máy khác</h2><p>Giải nén gói đính kèm, cài <code>uv</code> và chạy <code>scripts/setup.ps1</code>. Môi trường thư viện cần được cài trước; checkpoint và dữ liệu đã có trong gói.</p></div></div>',
         'Nguồn: kiểm tra chạy lại 28/11 · real_image_cv_fixed_20261128.json')

    page('13 · Hạn chế & kế hoạch tiếp theo', 'Ưu tiên chất lượng dữ liệu trước khi mở rộng sản phẩm',
         table(['Hạn chế hiện tại', 'Hướng hoàn thiện đề xuất'], [('Nhãn từ quy tắc; nguồn CV chưa kiểm chứng', 'Xác minh nguồn và quyền sử dụng; xây dựng nhãn độc lập do người đánh giá'), ('Ít JD trong bộ chính: 21 vị trí', 'Bổ sung JD đa dạng, thiết kế đánh giá riêng cho JD chưa gặp'), ('Chưa đo chất lượng với CV Việt–Anh', 'Xây dựng tập kiểm thử theo ngôn ngữ; so sánh encoder đa ngôn ngữ'), ('OCR en-US; PDF scan chưa OCR trực tiếp', 'Bổ sung OCR tiếng Việt; đo lỗi đọc và hỗ trợ sửa nội dung'), ('Nguồn việc làm hạn chế; web chỉ chạy localhost', 'Mở rộng nguồn có kiểm soát; triển khai truy cập ngoài máy khi đủ điều kiện')])
         + callout('<b>Tiêu chí cho giai đoạn tiếp:</b> dữ liệu có nguồn rõ, nhãn người đánh giá và test độc lập; so sánh GNN với đối chứng trên cùng tập. Không lấy kết quả demo giả lập làm kết quả đồ án.')
         + '<p class="small">Cần thống nhất với giảng viên “3.000 dữ liệu” là số CV riêng biệt, số cặp, hay số mẫu thuộc riêng tập train. Bộ hiện có 3.674 CV tổng cộng nhưng tập train có 2.589 CV.</p>')

    page('14 · Trình bày online', 'Trình tự báo cáo gợi ý trong khoảng 8 phút',
         table(['Thời lượng', 'Nội dung', 'Trang nên mở'], [('1 phút', 'Bài toán và chức năng đã triển khai', '01–02'), ('2 phút', 'Dataset, nhãn yếu và đồ thị CV–Skill–JD', '03–05'), ('2 phút', 'Mô hình, cách train và kết quả so sánh', '06–08'), ('2 phút', 'Kiến trúc web, ảnh đọc CV và thẻ kết quả', '09–11'), ('1 phút', 'Kiểm thử, hạn chế và kế hoạch tiếp theo', '12–13')])
         + '<div class="cols compact"><div><h2>Nếu thầy hỏi “AI nằm ở đâu?”</h2><p>Chỉ vào lớp GraphSAGE trong <code>model.py</code>, quan hệ trong <code>graph.py</code> và checkpoint đã huấn luyện.</p><h2>Nếu hỏi “dữ liệu thật chưa?”</h2><p>Trình bày đúng: CV do nhóm tổng hợp chưa xác minh nguồn; nhãn hiện là heuristic, chưa phải chuyên gia.</p></div><div><h2>Nếu hỏi “GNN có tốt hơn không?”</h2><p>Chưa tốt hơn quy tắc kỹ năng trên bộ test hiện tại; cần nhãn độc lập để đánh giá công bằng hơn.</p><h2>Nếu cần demo trực tiếp</h2><p>Chia sẻ màn hình trình duyệt trên máy đang chạy web. PDF có sẵn ảnh để trình bày khi mạng hoặc nguồn tin lỗi.</p></div></div>')

    page('15 · Tài liệu trong một file', 'Dataset và mã nguồn được đính kèm trong PDF',
         table(['Tệp đính kèm', 'Nội dung'], [('TOAN_BO_DATASET_DA_DUNG_TRAIN_GNN.xlsx', 'Bộ Team và Demo; các tập train/validation/test riêng; nguồn và hash'), ('MA_NGUON_DU_LIEU_VA_MO_HINH.zip', f'{len(manifest)} tệp mã nguồn, CSV, cấu hình, kiểm thử, checkpoint và minh chứng')])
         + callout('Khi cần lấy tệp: mở PDF bằng trình đọc hỗ trợ <b>Attachments / Tệp đính kèm</b> (biểu tượng kẹp giấy), rồi lưu Excel hoặc ZIP. Một số trình xem PDF trong trình duyệt chỉ hiển thị các trang báo cáo.')
         + '<p class="small">Gói ZIP không kèm môi trường cài đặt/cache hay corpus VietJobs gốc chưa dùng train. Dataset có nguyên văn CV chưa xác minh nguồn; dùng để rà soát nội bộ, không coi là bộ dữ liệu công khai đã được cấp phép.</p>'
         + '<h2>Tài liệu tham khảo</h2><div class="refs">'
         + '<p>[1] Hamilton, Ying &amp; Leskovec. <a href="https://arxiv.org/abs/1706.02216">Inductive Representation Learning on Large Graphs (GraphSAGE)</a>, NeurIPS 2017.</p>'
         + '<p>[2] VinNLP. <a href="https://github.com/VinNLP/VietJobs">VietJobs — corpus mô tả công việc tiếng Việt</a>. Bản tải đã lưu revision và checksum trong dự án.</p>'
         + '<p>[3] SmartRecruiters. <a href="https://developers.smartrecruiters.com/docs/posting-api">Posting API</a> — tài liệu nguồn tin tuyển dụng.</p>'
         + '<p>[4] Arbeitnow. <a href="https://www.arbeitnow.com/blog/job-board-api">Job Board API</a> — tài liệu nguồn tin quốc tế.</p></div>',
         'Nguồn bên ngoài kiểm tra ngày 28/11/2026 · Số liệu thực nghiệm lấy từ các file trong dự án')


def finalize(output=None):
    destination = Path(output).resolve() if output else FINAL
    if destination.suffix.lower() != '.pdf':
        raise ValueError('Output must have a .pdf extension')
    reader = PdfReader(OUT / 'presentation_base.pdf', strict=True)
    info = readj(OUT / 'pages.json')
    if len(reader.pages) != info['pages']:
        raise ValueError(f"Expected {info['pages']} pages, got {len(reader.pages)}")
    writer = PdfWriter(clone_from=reader)
    writer.add_metadata({'/Title': 'Báo cáo tổng hợp CV–JD GNN', '/Subject': 'Báo cáo tiến độ ngày 28/11/2026; kèm dataset và mã nguồn', '/Author': 'CVMatch — Đồ án chuyên ngành'})
    for i, title in enumerate(info['titles']):
        writer.add_outline_item(title, i)
    attachments = [(EXCEL.name, EXCEL), (ZIP.name, ZIP)]
    for name, path in attachments:
        writer.add_attachment(name, path.read_bytes())
    # Write and validate bytes before replacing the PDF the reader may have open.
    # Never pass this binary file through a text editor or UTF-8 conversion.
    staged = destination.with_suffix('.pdf.pending')
    with staged.open('wb') as stream:
        writer.write(stream)
    check = PdfReader(staged, strict=True)
    if len(check.pages) != len(reader.pages):
        raise ValueError('Final page count changed')
    for index, (original, result) in enumerate(zip(reader.pages, check.pages), start=1):
        expected_text = original.extract_text() or ''
        actual_text = result.extract_text() or ''
        if not expected_text.strip() or actual_text != expected_text:
            raise ValueError(f'Blank or changed page: {index}')
    for name, path in attachments:
        if check.attachments[name][0] != path.read_bytes():
            raise ValueError('Attachment differs: ' + name)
    text = '\n'.join(p.extract_text() or '' for p in check.pages)
    for required in ['3.674', '11.022', '0,4600', '0,6446', '60/60', '42', 'VietJobs']:
        if required not in text:
            raise ValueError('Missing visible evidence: ' + required)
    staged.replace(destination)
    report = {'file': str(destination), 'pages': len(check.pages), 'bytes': destination.stat().st_size,
              'sha256': sha(destination), 'attachments': [{'name': name, 'bytes': path.stat().st_size, 'sha256': sha(path)} for name, path in attachments],
              'verified': ['strict PDF structure', 'all page text matches source', 'page count', 'key Vietnamese text', 'embedded Excel byte-for-byte', 'embedded source archive byte-for-byte'],
              'created_at': datetime.now(timezone(timedelta(hours=7))).isoformat()}
    (OUT / 'final_validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--finalize', action='store_true')
    parser.add_argument('--output', type=Path, help='Destination PDF for --finalize')
    args = parser.parse_args()
    finalize(args.output) if args.finalize else build()
