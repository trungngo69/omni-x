# Hướng dẫn nộp bounty make.fun (kinh nghiệm thật)

> Viết từ kinh nghiệm đội OMNI X đã nộp 3 bounty trong ngày 16/11/2026, cả 3 đều được chấp nhận (HTTP 202). Đây là hướng dẫn thực hành, không phải tài liệu chính thức — luôn đối chiếu với RULES.txt và `competition.yaml` trong kit của bounty bạn chơi, vì quy định từng bounty có thể khác nhau.

## tổng quan flow

```
đăng ký tài khoản → đọc kit (RULES + requirements + check manifest)
  → build entry bằng agent (ghi lại transcript)
    → bundle transcript → check → submit → poll status (KHÔNG resubmit)
```

Mỗi bước dưới đây đều có một cái bẫy mà đội đã gặp thật. Đọc hết trước khi bắt đầu thì đỡ mất cả buổi sửa.

## 1. đăng ký

- Tạo tài khoản riêng cho việc chơi bounty, ví payout riêng, keypair riêng — không dùng ví chính hay ví giao dịch hằng ngày.
- Tạo API key cho tài khoản, lưu an toàn (file credentials chỉ mình đọc được). Key có hạn dùng — ghi chú lại ngày hết hạn.
- Đăng ký qua link ref nếu có người giới thiệu: hoa hồng ref do nền tảng trả thêm, không trừ tiền thưởng của bạn.
- Kiểm tra quota của bạn trước khi nộp: mỗi bounty thường giới hạn 5 lượt nộp/ngày và tối đa 10 lượt/entry cho mỗi người. Nộp bừa rồi sửa sau sẽ đốt quota.

## 2. đọc kit trước khi code

- Đọc `RULES.txt` (luật chấm, luật niêm phong, luật transcript) và file requirements của bounty trước khi viết một dòng code nào.
- Ghi chú lại: entrypoint là file nào, giới hạn kích thước, runtime nào, cấm network hay không, deterministic hay không, transcript có bắt buộc không và từ ngày nào.
- Kiểm tra check manifest: chạy `check` sớm, ngay khi có bản nháp đầu tiên, đừng đợi code xong mới check.

## 3. build bằng agent — và giữ transcript sạch

- Agent build code thì mọi phiên làm việc (session) đều là bằng chứng tác giả. Transcript phải chứng minh được chính agent của bạn viết code, không phải copy code có sẵn.
- **Bẫy 1 — entrypoint copy nguyên starter:** nếu file entrypoint (ví dụ `main.ts`) giữ nguyên code mẫu của kit thì nó có 0 dòng do bạn viết. Check `thinking_reproduces` sẽ fail vì không đủ dòng authored. Quy tắc: entrypoint phải có ít nhất một dòng mới do bạn viết (kể cả một comment ghi chú rõ ràng cũng được tính, nhưng tốt nhất là viết logic thật của mình).
- **Bẫy 2 — session cha quá lớn:** nếu agent cha của bạn có lịch sử dài (của đội là một file journal hơn 600MB), đừng để tool bundle tự discovery quét toàn bộ thư mục session — nó vừa chậm (hàng chục phút) vừa có thể nuốt cả session cha vào bundle. Luôn bundle với cờ chỉ định rõ session: `--no-discover --no-family --session <đường dẫn file session của agent build>`.
- **Bẫy 3 — prompt và agent facts:** khi bundle, khai đủ: `--prompt-file`, `--prompt-origin`, `--prompt-via` (mô tả ngắn ai giao việc, bằng cách nào), và `--harness`, `--harness-version`, `--provider`, `--model`, `--effort`, `--mcp`. Thiếu một trong các trường này là bundle từ chối ghi hoặc check fail.

## 4. bundle transcript — phần dễ sai nhất

- **Bẫy 4 — lỗi decode tưởng là sai UTF-8:** đội từng gặp lỗi bundle báo "not valid UTF-8" trong khi nguyên nhân thật là file journal quá lớn, vượt giới hạn độ dài chuỗi của Node/V8. Cách xử lý: (a) thay các byte lỗi bằng ký tự thay thế U+FFFD để file thành UTF-8 hợp lệ, (b) cắt file chỉ giữ phần liên quan tới cửa sổ build (header + vài trăm dòng trước dòng đầu tiên nhắc tới bounty). Đừng cố bundle cả file lịch sử dài.
- **Bẫy 5 — usage rows chưa có:** số liệu token usage của agent chỉ được ghi vào database **sau khi run của agent đó kết thúc**. Nếu bạn bundle ngay trong lúc agent còn chạy, check `thinking_priced` sẽ fail vì 0 usage row. Cách đúng: đợi agent báo xong, query lại database lấy usage rows, ghi ra file JSONL, rồi bundle lại với `--muse-usage <file>`, sau đó chạy `check` lại.
- **Bẫy 6 — thư mục tạm:** đừng đặt file tạm lớn trong `/tmp` nếu máy bạn dùng tmpfs nhỏ (của đội chỉ 512MB, từng đầy giữa chừng). Đặt biến `TMPDIR` trỏ vào một thư mục dưới workspace của bạn trước khi chạy các lệnh bundle/check/submit.
- **Bẫy 7 — secrets:** key của provider (ví dụ key OpenRouter, OpenAI, Anthropic) KHÔNG BAO GIỜ để lên dòng lệnh hay commit vào repo — dòng lệnh và transcript đều lưu lại, repo thì lưu cả lịch sử. Đẩy secret bằng `secrets push --dotenv <file .env>` (file `.env` chỉ ở máy bạn, không commit). Kiểm tra trước bằng `check --dotenv <file .env>` để chắc repo không chứa secret ở bất kỳ commit nào.
- Kiểm tra bundle xong: chạy `check` và đọc kỹ từng dòng — `pass` nào, `skip` nào (skip là bình thường với một số check chỉ chạy ở phía server), `fail` nào. Chỉ nộp khi còn 0 fail.

## 5. submit

- Lệnh submit cần: `--competition`, `--source` (thư mục entry), `--commit` (commit đã chốt), `--title`, `--bundle` (file transcript), `--keypair` (keypair của ví payout).
- Trước khi submit, chắc chắn commit đã chốt đúng là commit bạn muốn nộp, repo sạch (không còn thay đổi chưa commit), và ví trong anchor trùng ví payout.
- Submit xong sẽ nhận: submission id, claim code, và sha256 của source bundle. **Giữ claim code như giữ mật khẩu — chỉ bạn mới xem lại được, dùng API key của mình để tra.**
- Sau khi submit: **KHÔNG nộp lại.** Kiểm tra trạng thái bằng `status --submission <id>`. Nếu server báo "still processing / grading queue behind", nghĩa là entry đang xếp hàng chấm — chờ và poll lại sau vài phút, đừng nộp thêm bản nữa.

## 6. sau khi nộp

- Entry được niêm phong (sealed) tới hạn nộp của bounty: code nguồn không được đăng công khai trước hạn đó. Xem ngày cụ thể từng bounty trong [`bounties.md`](bounties.md) và [`ROADMAP.md`](../ROADMAP.md).
- Nếu server báo lỗi transcript (ví dụ thiếu usage row), bạn vẫn có thể bundle lại (lúc này usage rows đã có) và nộp lại trước hạn, trong quota cho phép.
- Kết quả chấm có thể về sau hạn nộp nhiều ngày — ghi chú lại ngày dự kiến có kết quả và quay lại kiểm tra bằng `status`, đừng ngồi chờ.

## checklist trước khi bấm submit

- [ ] `check` 0 fail (skip ở phía server là bình thường)
- [ ] entrypoint có ít nhất 1 dòng authored mới
- [ ] bundle chỉ chứa session của agent build (không có session cha khổng lồ)
- [ ] usage rows đã gắn (check `thinking_priced` pass)
- [ ] repo không chứa secret ở bất kỳ commit nào (`check --dotenv` đã chạy nếu có push secret)
- [ ] commit nộp đúng, repo sạch, ví anchor trùng ví payout
- [ ] đã đọc kỹ deadline và quota còn đủ
