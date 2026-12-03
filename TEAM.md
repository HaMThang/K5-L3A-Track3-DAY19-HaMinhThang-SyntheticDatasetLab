# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `HaMinhThang`
- Lớp: `L3A`
- Nơi nộp: repo hiện tại, gồm mã trong `src/`, dữ liệu trong `data/` và hướng dẫn trong `README.md`.
- Hai task được triển khai:
  1. **Môi trường 1 — phép tính:** model giải biểu thức số học và kết thúc bằng một dòng `ANSWER: <số nguyên>`. Generator chạy model local qua **Ollama**.
  2. **Môi trường 2 — xếp lịch hẹn:** model chọn slot khả dụng sớm nhất thỏa ràng buộc hoặc `NO_SLOT`. Generator gọi **Claude Haiku 5.5** qua Anthropic API.

## Thành viên

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Hà Minh Thắng |2A202603676     | Environment, verifier, sinh và lọc dataset |
|   2 |           |      |     |
|   3 |           |      |     |

## Cá nhân

## HaMinhThang

### Phần việc phụ trách

Phần 1 và 2: xây dựng hai environment, verifier và generator; ghi hướng dẫn và thống kê kết quả.

### Đóng góp cụ thể

**Môi trường 1 — phép tính, Ollama:** `src/environment.py` sinh biểu thức xác định theo seed với đáp án tham chiếu; `src/verifier.py` kiểm đúng một dòng đáp án số, từ chối đáp án sai hoặc sai định dạng. Generator `src/generate.py` chạy model local `qwen3.5:4b` và `gemma4:12b`. Qua `data/run/` và `data/runs/`, tổng cộng có 233 phản hồi, 229 PASS, 4 FAIL, 0 lỗi gọi model; sau gộp output trùng còn 183 mẫu. Bốn mẫu bị loại: 3 output rỗng và 1 dòng đáp án sai định dạng. Có 39 task, tất cả đều có ít nhất một PASS. Ca red-team đạt kỳ vọng: 6/6 cho mỗi lần chạy.

**Môi trường 2 — xếp lịch hẹn, Claude Haiku 5.5:** `src/appointment_environment.py` sinh yêu cầu và lịch slot xác định theo seed. `src/appointment_verifier.py` kiểm JSON đúng cấu trúc, slot tồn tại và khả dụng, thỏa ràng buộc, đồng thời là slot hợp lệ sớm nhất; `NO_SLOT` chỉ PASS khi không có lựa chọn phù hợp. Generator `src/appointment_generate.py` gọi Anthropic API. Tổng hợp các run trong `data/appointments/runs/`: 41 phản hồi được chấm, gồm 38 PASS và 3 FAIL; thêm 65 lượt gọi lỗi API được lưu riêng, không tính vào pass rate. Có 38 dòng PASS trước khi gộp và 19 cặp task/output duy nhất khi gộp trên các run. Các FAIL gồm slot không hợp lệ (`slot_unavailable_or_ineligible`) và slot hợp lệ nhưng muộn hơn lựa chọn sớm nhất (`not_earliest_feasible_slot`). Ba run thành công có PASS là `haiku-20261203-seed29`, `run-20261203-121833` và `run-20261203-122104`.

Red-team môi trường phép tính thử output rỗng, đáp án sai có nhắc đáp án đúng, nhiều dòng đáp án, sai định dạng, đáp án đúng với lập luận sai và đáp án đúng định dạng; cả 6/6 ca cho verdict kỳ vọng. Môi trường xếp lịch thử slot đúng/muộn/bận/không tồn tại, JSON sai/thiếu/thừa trường và hai trường hợp `NO_SLOT`; cả 9/9 ca đạt kỳ vọng. AI coding assistant được dùng để tổng hợp số liệu và biên tập báo cáo này; số liệu được đối chiếu với các tệp run đã lưu.

### Bằng chứng

- Môi trường 1: `src/environment.py`, `src/verifier.py`, `src/generate.py`; batch chính ở `data/run/summary.json`, các batch khác trong `data/runs/`. Mẫu bị loại và ca red-team nằm cạnh summary từng run.
- Môi trường 2: `src/appointment_environment.py`, `src/appointment_verifier.py`, `src/appointment_generate.py`; các summary, mẫu bị loại và ca red-team nằm trong `data/appointments/runs/`.
- Tái tính số liệu môi trường 1: cộng thống kê trong `data/run/summary.json` và các `summary.json` dưới `data/runs/`; gộp các cặp task/output trong `accepted.jsonl` cho 183 mẫu duy nhất. Tái tính môi trường 2: cộng summary dưới `data/appointments/runs/`, rồi gộp cặp task/output trong `accepted.jsonl` cho 19 mẫu duy nhất. Không tính các thư mục `connectivity_probe`.
- Giới hạn: môi trường 1 chỉ xác minh đáp số, không kiểm tra lập luận; môi trường 2 có 65 lượt gọi API lỗi không tạo phản hồi để chấm và dữ liệu có task lặp giữa các run.
