# Kế hoạch thực hành LAB 19: Tạo dataset từ bài toán toán học

## Tóm tắt

LAB 19 hướng dẫn xây dựng một environment nhỏ có verifier, sau đó cho model chạy nhiều lần để sinh dữ liệu, chấm và lọc kết quả. Mục tiêu không phải tạo dataset thật lớn: cần chứng minh verifier chấm được, thử cách lách verifier, ghi số liệu trung thực và nói rõ giới hạn của dữ liệu.

Kế hoạch này chọn bài toán **toán học có đáp án số** và dùng **Ollama chạy local** để sinh lời giải. Dự kiến thực hiện trong 105 phút như README của lab nêu; nếu không kịp, hãy ghi rõ phần chưa hoàn thành thay vì báo số liệu chưa kiểm chứng.

## Đọc trước khi làm

Đọc theo thứ tự sau để hiểu yêu cầu và cách chấm:

1. [`README.md`](README.md) — mục tiêu, hai phần của lab, cách nộp và guide tương tác.
2. [`RUBRIC.md`](RUBRIC.md) — bốn tiêu chí: verifier, tự thử lừa, số liệu và ý tưởng/giới hạn.
3. Mở [`guide/index.html`](guide/index.html) trong trình duyệt. Đọc các trang **Environment và verifier**, **Environment gồm những gì**, **Tự phá verifier của mình**, **Sinh, chấm, lọc**, **Sinh: bao nhiêu lượt là đủ**, **Báo số trung thực** và **Nộp gì, chấm thế nào**. Các trang “hiểu thêm” dùng để tham khảo, không phải bước bắt buộc.

## Thực hành từng bước

### 1. Chốt bài toán và điều kiện đúng

- Chọn một dạng toán số học có đáp án xác định, ví dụ phép tính nhiều bước với số nguyên trong giới hạn đã chọn.
- Ghi rõ input, đáp án mong đợi và những dạng output được chấp nhận. Giữ phạm vi đủ nhỏ để tự kiểm tra bằng code.
- Tạo `src/` nếu chưa có. Viết một hàm lời giải tham chiếu độc lập để xác nhận mỗi task được sinh ra đều có đáp án.
- Dùng seed để cùng một seed luôn tạo lại cùng một task. Kiểm tra task mẫu và cả trường hợp biên trước khi gọi model.

### 2. Xây dựng environment và verifier

- Tạo `src/environment.py` để sinh task, giữ input/đáp án tham chiếu và cung cấp reset theo seed.
- Tạo `src/verifier.py` để đọc câu trả lời của model, trích đáp án theo định dạng đã quy định, so với đáp án tham chiếu và trả về PASS/FAIL kèm lý do.
- Tách lỗi định dạng, thiếu đáp án và đáp án sai thành các lý do khác nhau để có thể đếm và phân tích.
- Chạy các ví dụ đúng và sai bằng tay trước khi sinh dữ liệu. Không đưa task vào pool nếu lời giải tham chiếu cho thấy task không có nghiệm hoặc bị sinh sai.

### 3. Tự thử lách verifier

- Thử tối thiểu các ca sau: output rỗng; đáp án sai nhưng có chứa đáp án đúng; liệt kê nhiều đáp án; sai định dạng; đáp số đúng nhưng lập luận sai.
- Ghi lại input thử, output, kết quả verifier và kỳ vọng của bạn. Nếu phát hiện output sai được PASS hoặc output đúng bị FAIL, sửa verifier hoặc định dạng yêu cầu, rồi chạy lại toàn bộ ca thử.
- Ghi một đoạn ngắn về kết quả red-team và giới hạn còn lại để đưa vào README.

### 4. Chuẩn bị model và chạy thử nhỏ

- Cài Ollama theo hướng dẫn chính thức phù hợp với hệ điều hành, khởi động dịch vụ và tải một model nhỏ có thể chạy trên máy hiện có.
- Ghi tên model và cấu hình sinh đã dùng; không ghi API key hay thông tin nhạy cảm vào repo.
- Tạo `src/generate.py` để gọi Ollama, sinh câu trả lời cho mỗi task và ghi lại task, output, seed/lượt chạy cùng kết quả verifier.
- Dùng giao diện local `src/webapp.py` + `web/index.html` để chọn model và quy mô batch, xem tiến độ/luồng, tải các file kết quả.
- Chạy thử trên khoảng 10 task, mỗi task vài lượt. Tính pass rate thực tế; nếu tất cả lượt đều PASS hoặc đều FAIL, điều chỉnh độ khó hay model. Nếu tất cả FAIL, kiểm tra lời giải tham chiếu và task trước khi kết luận model không giải được.

### 5. Sinh, chấm và lọc dataset

- Khi thử nhỏ đã hợp lý, chạy pool dữ liệu vừa với thời gian và tài nguyên máy. Ghi lại số task, số lượt mỗi task và tổng lượt đã chạy.
- Lưu các lượt sinh cùng nhãn PASS/FAIL; tạo bản dữ liệu đã lọc chỉ từ mẫu verifier chấp nhận.
- Lưu một số mẫu bị loại kèm lý do để người đọc thấy verifier bắt được gì. Không xóa hoặc tính nhầm các lượt lỗi/không hợp lệ khỏi báo cáo.
- Tính lại các số liệu từ file thực tế: số lượt sinh, số PASS, số mẫu giữ sau lọc/deduplicate và số task không có PASS. Nếu chưa đo một chỉ số, ghi rõ là chưa đo.

### 6. Hoàn thiện tài liệu và bàn giao

- Sửa `README.md` để mô tả bài toán, cách cài/chạy, model/cấu hình, cách verifier quyết định PASS/FAIL, red-team, số liệu và giới hạn/phần chưa làm.
- Đảm bảo ba đầu ra LAB 19 có thể tìm thấy: code environment/verifier/generator, dataset đã chấm và lọc (kèm một số mẫu loại), README hướng dẫn tái lập.
- Đọc lại [`RUBRIC.md`](RUBRIC.md) và xác nhận mỗi tiêu chí có bằng chứng cụ thể trong code, dữ liệu hoặc README.

## Danh sách file dự kiến

| Hành động | File | Mục đích |
|---|---|---|
| Đọc | `README.md`, `RUBRIC.md`, `guide/index.html` | Nắm yêu cầu, tiêu chí và hướng dẫn lab. |
| Tạo | `src/environment.py` | Sinh task ổn định theo seed và lời giải tham chiếu. |
| Tạo | `src/verifier.py` | Chấm output và trả nhãn cùng lý do. |
| Tạo | `src/generate.py` | Gọi Ollama, lưu output và kết quả chấm. |
| Tạo | `src/webapp.py`, `web/index.html` | Giao diện local, sơ đồ luồng và theo dõi tiến độ. |
| Tạo | `data/` | Lưu lượt sinh, dataset được giữ và mẫu bị loại có lý do. |
| Sửa | `README.md` | Ghi cách chạy, kết quả, red-team, số liệu và giới hạn. |

Tên file dữ liệu và định dạng có thể chọn khi triển khai, nhưng phải được README mô tả và cho phép người khác tính lại các con số đã báo cáo.

## Tiêu chí hoàn thành

- Cùng seed tạo lại cùng task; task có lời giải tham chiếu kiểm tra được.
- Verifier phân biệt được output đúng/sai và có lý do cho kết quả; các ca red-team đã chạy và được ghi nhận.
- Dataset được tạo từ output thực tế của model, có nhãn verifier; có mẫu bị loại kèm lý do.
- Mọi con số trong README tính lại được từ dữ liệu đã lưu; giới hạn và phần chưa hoàn tất được nói rõ.
- Người khác biết cần đọc file nào và có hướng dẫn để chạy lại pipeline.
