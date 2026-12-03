# LAB 19 · Dataset từ environment của bạn

**Dựng một environment nhỏ có verifier, rồi dùng nó để sinh và lọc một dataset của riêng bạn.**

Đề tài, công cụ, model, ngôn ngữ, cách làm: bạn chọn. Không có starter pack, không có bước bắt buộc.
Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

![Task, environment, model, verifier, dataset; thử lừa verifier trước](assets/lab19-loop.svg)

## Hai phần

1. **Environment.** Một chỗ để model làm việc, và code biết thế nào là đúng.
   Tự hỏi: code chấm được không? Model có lúc đúng lúc sai không? Lừa được verifier không?
2. **Dataset.** Cho model chạy trong đó nhiều lần, giữ những gì verifier chấp nhận.

![Nhiều lượt chạy qua verifier; giữ một phần, phần bị loại có lý do](assets/lab19-funnel.svg)

### Vì sao chọn độ khó ở giữa

Task mà model luôn đúng hoặc luôn sai cho cùng một kết quả ở mọi lượt, nên verifier không phân biệt được gì.
Hình dưới tính tỉ lệ task có cả PASS lẫn FAIL theo pass rate *p* và số lượt *k*: `1 − pᵏ − (1 − p)ᵏ`.

![Tỉ lệ task có cả PASS lẫn FAIL theo pass rate và số lượt](assets/lab19-passrate.svg)

## Nộp ba thứ, kể cả những gì không chạy

![Ba thứ cần nộp: code, dataset, README](assets/lab19-deliverables.svg)

Miễn phí, máy chấm được, đo trung thực. Không cộng điểm cho dataset lớn. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Guide tương tác

Mở [`guide/index.html`](guide/index.html) trong trình duyệt (chạy offline): định hướng hai phần, vài trang
"hiểu thêm" có tương tác, công cụ, cách nộp, **24 tài liệu đọc thêm** và hỏi đáp.

[![Guide tương tác LAB 19](assets/guide-preview.png)](guide/index.html)

## Thực hành trong repo này

- [Kế hoạch thực hành](KE_HOACH_THUC_HANH.md): các bước và tiêu chí hoàn thành.
- [Hướng dẫn thực hành](HUONG_DAN_THUC_HANH.md): chạy pipeline hoặc giao diện local để sinh, chấm và lọc dataset bằng Ollama.
- Môi trường thứ hai: xếp lịch cuộc hẹn bằng Claude API tại [giao diện riêng](http://127.0.0.1:8878/appointments); cấu hình key và hướng dẫn ở mục 9 của [hướng dẫn thực hành](HUONG_DAN_THUC_HANH.md).

Mã thực hành nằm trong `src/`; dữ liệu và thống kê được lưu trong `data/run/` sau khi chạy `python src/generate.py`, hoặc trong `data/runs/` khi chạy `python src/webapp.py` và tạo batch từ giao diện.

Batch mẫu đã chạy với `qwen3.5:4b` (seed 19, 10 task × 3 lượt): 30/30 PASS, 0 lỗi gọi model, 10/10 task có ít nhất một PASS; thời gian chạy khoảng 9 phút 38 giây. Kết quả nằm ở [`data/run/summary.json`](data/run/summary.json). Batch này không sinh mẫu FAIL tự nhiên; các ca verifier mô phỏng được lưu riêng ở `data/run/red_team_cases.jsonl`, không tính là dữ liệu do model sinh.

Batch xếp lịch đã chạy với Claude Haiku 5.5 (seed 29, 10 task × 2 lượt): 19/20 PASS, 1 FAIL do chọn slot không hợp lệ, 0 lỗi API; cả 10 task đều có ít nhất một PASS. Batch dùng 18,050 input token và 1,198 output token. Dataset nằm trong [`data/appointments/runs/haiku-20261203-seed29`](data/appointments/runs/haiku-20261203-seed29); file đã gộp output trùng trong cùng task có 10 dòng.

AI coding assistant được dùng để tổng hợp số liệu và biên tập báo cáo nhóm trong `TEAM.md`; các số liệu được đối chiếu với file kết quả đã lưu.
