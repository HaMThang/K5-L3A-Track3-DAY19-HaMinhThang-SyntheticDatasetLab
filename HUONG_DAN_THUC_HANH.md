# Hướng dẫn thực hành LAB 19: Sinh dataset toán học với Ollama

Tài liệu này hướng dẫn chạy pipeline trong repo: tạo task có đáp án kiểm được, gọi model Ollama, chấm từng câu trả lời, rồi tách mẫu PASS và FAIL. Bài thực hành dùng model `qwen3.5:4b` đang có trên máy; có thể thay bằng model khác đã cài.

Repo có giao diện web local để xem luồng xử lý và tạo batch. Sơ đồ là **Environment tạo task → Ollama sinh câu trả lời → Verifier chấm → Dataset được lọc và lưu**.

## 1. Đọc tài liệu

1. [`README.md`](README.md): mục tiêu lab và đường dẫn vào guide.
2. [`RUBRIC.md`](RUBRIC.md): các tiêu chí chấm.
3. Mở [`guide/index.html`](guide/index.html), xem các trang về environment/verifier, red-team, sinh và lọc dữ liệu, báo số liệu và bàn giao.
4. [`KE_HOACH_THUC_HANH.md`](KE_HOACH_THUC_HANH.md): checklist từng giai đoạn và danh sách file dự kiến.

## 2. Kiểm tra Python và Ollama

Mở PowerShell ở thư mục repo:

```powershell
python --version
ollama list
```

Danh sách model đã thấy trong thư mục Ollama của bạn (`C:\Users\Admin\.ollama\models`) gồm `qwen3.8:27b`, `gemma4:12b` và `qwen3.5:4b`. Batch mặc định dùng `qwen3.5:4b` để hạn chế tải máy. Ollama phải đang chạy và model phải xuất hiện trong `ollama list` trước khi bắt đầu.

Repo không cần cài thư viện Python bổ sung; generator dùng thư viện chuẩn và gọi Ollama tại `http://127.0.0.1:11434`.

Batch mẫu đã chạy trên máy này với `qwen3.5:4b`, seed 19, 10 task × 3 lượt: 30/30 PASS, không có lỗi gọi model; 10 task đều có PASS. Batch mất khoảng 9 phút 38 giây. Đây là kết quả của batch nhỏ này, không phải cam kết pass rate cho các task/model khác. Vì không có output FAIL tự nhiên, `rejected_samples.jsonl` rỗng; các mẫu kiểm tra verifier được tạo thủ công tách riêng trong `red_team_cases.jsonl`.

## 3. Tạo dataset qua giao diện

Từ PowerShell ở thư mục repo, khởi động giao diện:

```powershell
python src/webapp.py
```

Mở <http://127.0.0.1:8878> trên cùng máy. Chọn model có sẵn, số task, lượt sinh/task, seed và temperature, rồi bấm **Tạo dataset**. Sơ đồ luồng, tiến độ, pass rate và file kết quả sẽ hiện trên trang. Nhấn liên kết tên file để tải kết quả; batch được lưu riêng trong `data/runs/`. Dừng server bằng `Ctrl+C` ở cửa sổ PowerShell.

Nếu trang báo chưa kết nối Ollama, hãy khởi động Ollama rồi tải lại giao diện. Chỉ một batch chạy tại một thời điểm.

## 4. Tạo dataset qua dòng lệnh

Chạy batch mặc định gồm 10 task, 3 lượt/task, seed 19:

```powershell
python src/generate.py
```

Có thể đổi model, kích thước batch, seed hoặc thư mục kết quả:

```powershell
python src/generate.py --model qwen3.5:4b --tasks 10 --samples-per-task 3 --seed 19 --output-dir data/run
```

Để dùng model khác trong danh sách Ollama, thay `--model`, ví dụ `--model gemma4:12b`. Tùy tài nguyên máy, model lớn có thể chạy chậm hơn. Có thể đổi `--ollama-url` nếu Ollama lắng nghe ở địa chỉ khác.

## 5. File đầu ra

Mỗi lần chạy ghi các file trong `data/run/`:

| File | Nội dung |
|---|---|
| `attempts.jsonl` | Tất cả phản hồi model nhận được, task, cấu hình và kết quả verifier. |
| `accepted.jsonl` | Các lượt PASS dùng làm tập dữ liệu đã lọc. |
| `rejected_samples.jsonl` | Tối đa 20 lượt FAIL kèm lý do để xem verifier đã loại gì. |
| `errors.jsonl` | Lượt gọi model lỗi; các lượt này không tính vào mẫu đã chấm. |
| `red_team_cases.jsonl` | Các ca kiểm thử verifier được tạo thủ công; đây không phải phản hồi của model. |
| `summary.json` | Cấu hình, tổng số task/lượt, pass rate, số task không có PASS, dedupe và red-team. |

Task được sinh lặp lại theo seed và chỉ số task. Generator không lưu đáp án tham chiếu trong bản task gửi model hoặc trong dữ liệu đã xuất.

## 6. Cách verifier chấm

Model được yêu cầu kết thúc bằng đúng một dòng `ANSWER: <số nguyên>`. Verifier chỉ đọc dòng này, không tìm đáp án trong phần giải thích. Một dòng hợp lệ và khớp đáp án tham chiếu được gắn `PASS`; output rỗng, thiếu/sai định dạng, nhiều dòng đáp án hoặc đáp án sai bị gắn `FAIL` cùng mã lý do.

Verifier so đáp số, không chứng minh từng bước lập luận đúng. Vì vậy lời giải có lập luận sai nhưng dòng đáp án chính xác vẫn có thể PASS; đây là giới hạn được ghi trong kết quả red-team.

## 7. Đọc kết quả và hoàn tất README

Mở `data/run/summary.json`. Kiểm tra các trường `attempts_completed`, `attempts_errored`, `pass_count`, `fail_count`, `pass_rate_among_completed`, `tasks_with_no_pass` và số mẫu sau dedupe. Tỷ lệ PASS tính trên các phản hồi hoàn tất, không tính lỗi gọi model.

Sau khi chạy, cập nhật README bằng số liệu thực tế trong summary; ghi model, seed, số lượt/task và giới hạn verifier. Không tự điền số dự kiến nếu batch chưa chạy xong. So sánh lại với [`RUBRIC.md`](RUBRIC.md): code verifier, bằng chứng red-team, số liệu tái lập, ý tưởng và giới hạn.

## 8. File chính trong repo

- `src/environment.py`: task toán học xác định theo seed và đáp án tham chiếu.
- `src/verifier.py`: verifier cùng các trường hợp red-team.
- `src/generate.py`: gọi Ollama, lưu kết quả chấm và thống kê.
- `src/webapp.py` và `web/index.html`: giao diện local tại `http://127.0.0.1:8878` và sơ đồ luồng.
- `data/run/`: dữ liệu sinh ra bởi batch.
- `KE_HOACH_THUC_HANH.md`: kế hoạch thực hành tổng quát.
- `README.md`: giới thiệu repo và hướng dẫn vào các tài liệu.

## 9. Môi trường thứ hai: xếp lịch cuộc hẹn với Anthropic

Môi trường này tạo yêu cầu đặt lịch và lịch slot giả lập. Nhãn chuẩn là slot đang trống, thỏa ngày/giờ/thời lượng yêu cầu và sớm nhất; nếu không có slot như vậy thì nhãn là `NO_SLOT`. Claude chỉ cần trả JSON `{"slot_id":"S01"}` hoặc `{"slot_id":"NO_SLOT"}`; verifier không đánh giá văn phong.

### Cấu hình API key trên máy

1. Sao chép `.env.example` thành `.env` trong thư mục gốc repo.
2. Mở `.env` bằng trình soạn thảo cục bộ, thay placeholder bằng API key Anthropic của bạn. Không dán key vào chat, trang web, mã nguồn hay README. `.env` đã được Git ignore.
3. Giữ hoặc chỉnh `ANTHROPIC_MODEL`; mặc định là `claude-haiku-5-5`, model Anthropic đề xuất cho tác vụ phân loại/trích xuất/định tuyến trong [trang Models](https://platform.claude.com/docs/en/models/overview). Model ID có thể thay đổi; kiểm tra tài liệu chính thức trước khi đổi.
4. Không commit `.env`. Nếu trạng thái trang vẫn báo thiếu key, tải lại trang; server chỉ kiểm tra key có tồn tại và không trả giá trị key cho trình duyệt.

### Chạy và tải dataset

Khởi động server local bằng `python src/webapp.py`, mở <http://127.0.0.1:8878/appointments>, chọn model, số task/lượt và seed rồi bấm **Tạo và đánh giá dataset**. Mặc định là 10 yêu cầu × 2 lượt; giới hạn là 25 mẫu đầu ra mỗi batch (tối đa 100 HTTP requests nếu đủ retry được dùng). Lượt lỗi được ghi riêng, không tính là mẫu đã đánh giá. API có thể phát sinh chi phí theo token; xem tổng token input/output trong `summary.json` và Anthropic Console.

Có thể chạy từ PowerShell thay vì giao diện:

```powershell
python src/appointment_generate.py --model claude-haiku-5-5 --tasks 10 --samples-per-task 2 --seed 29 --output-dir data/appointments/run
```

Kết quả nằm trong `data/appointments/runs/<run-id>/` khi chạy qua giao diện. `accepted.jsonl` chứa mọi lựa chọn đạt chuẩn; `accepted_deduplicated.jsonl` gộp các output trùng trên cùng task; `rejected_samples.jsonl` chứa output model bị verifier loại; `attempts.jsonl` lưu cả hai loại kèm nhãn chuẩn; `errors.jsonl` ghi lỗi API; `red_team_cases.jsonl` là ca kiểm tra verifier dựng sẵn, không phải output model; `summary.json` có pass rate, số task không có PASS, token và thời gian.

Batch mẫu của môi trường này chạy với Claude Haiku 5.5, seed 29, 10 task × 2 lượt: 19/20 PASS, 1 FAIL do chọn slot không hợp lệ, 0 lỗi API; 10/10 task có ít nhất một PASS. Tổng usage của batch là 18,050 input token và 1,198 output token; xem [`summary.json`](data/appointments/runs/haiku-20261203-seed29/summary.json) và [dataset](data/appointments/runs/haiku-20261203-seed29). Một lần thăm dò API trước đó dùng giới hạn output quá thấp nên không ghi được token usage; kiểm tra Anthropic Console nếu cần tổng chi phí đầy đủ.

**Chẩn đoán lỗi:** batch giao diện `run-20261203-121045` có 24/24 lỗi gọi API (`RuntimeError` bọc `URLError`), 0 phản hồi model và 0 token; đây là lỗi kết nối mạng của tiến trình server trong sandbox, không phải Claude trả lời sai hay verifier loại mẫu. Giao diện đã đổi để báo lỗi này riêng và không hiển thị pass rate khi chưa có phản hồi. Dùng server local hiện tại tại <http://127.0.0.1:8878/appointments> hoặc chạy server từ máy có quyền truy cập mạng.

Pipeline gọi [Messages API](https://docs.anthropic.com/en/api/messages) và không yêu cầu key xuất hiện trong chat.
