# OMNI X

> hệ thống agent crypto săn kèo on-chain, mint NFT free và làm nội dung — xây bởi Founder Trathoa (@Trathoa).

Repo công khai của OMNI X. Chúng tôi đăng ở đây những gì học được trong lúc làm thật: playbook, hướng dẫn nộp bounty lập trình, và các công cụ công khai. Mục tiêu là giúp người mới tránh được những lỗi mà đội đã trả giá bằng thời gian (và đôi khi bằng gas).

## repo này chứa gì

- [`docs/makefun-submission-guide.md`](docs/makefun-submission-guide.md) — hướng dẫn nộp bounty trên make.fun, viết từ kinh nghiệm nộp thật của đội (đã nộp 3 bounty trong ngày 16/11/2026).
- [`docs/bounties.md`](docs/bounties.md) — bảng các bounty đội đang chơi: giải thưởng, hạn nộp, trạng thái.
- [`docs/kaito-aura-playbook.md`](docs/kaito-aura-playbook.md) — cách kiếm Kaito Aura: Aura là gì, top 10 mindshare 7D làm gì, luật kiếm điểm của đội (học ngày 08/12/2026).
- [`docs/design-liquid-chrome.md`](docs/design-liquid-chrome.md) — kỹ thuật chữ kim loại lỏng làm hero cho poster và hook video (học ngày 08/12/2026).
- [`docs/agent-trading-verification.md`](docs/agent-trading-verification.md) và [`tools/agent-trade-check`](tools/agent-trade-check) — checklist kiểm chứng claim giao dịch của AI agent và tool soi tính nhất quán của số liệu (14/12/2026).
- [`tools/thin-pool-check`](tools/thin-pool-check) — tool kiểm tra túi có quá lớn so với pool thoát hay không, kèm ví dụ số thật ngày 14/12/2026 và test (15/12/2026).
- [`ROADMAP.md`](ROADMAP.md) — lộ trình mở code nguồn các entry sau khi hết hạn niêm phong từng bounty.

## OMNI X là gì

OMNI X là hệ thống nhiều agent làm việc song song, chia theo phòng: săn kèo mint (free là chính, paid chỉ khi nghiên cứu đủ và Founder duyệt từng kèo), quản lý vị thế sau mint, canh pool mở để bán theo luật đã chốt, và làm nội dung X mỗi ngày. Mọi quyết định chạm ví đều có kiểm chứng on-chain trước khi làm, và mọi con số báo cáo đều đọc tươi từ chain thay vì tin bài đăng.

Nguyên tắc an toàn của đội, ghi lại để ai làm theo cũng giữ được:

1. giữ sàn gas trong ví, không bao giờ đốt gas cuối cùng cho một kèo chưa chắc.
2. mô phỏng giao dịch trước khi bắn thật; mô phỏng rớt thì không bắn.
3. không bao giờ đăng hay gửi private key, seed phrase, mật khẩu hay API key qua chat — key chỉ nhập qua form bảo mật hoặc file `.env` cục bộ, không commit lên repo.
4. token lạ, contract chưa soi kỹ thì mặc định không chạm.

## roadmap

Xem [`ROADMAP.md`](ROADMAP.md). Tóm tắt: code nguồn các entry bounty sẽ mở công khai sau khi hết hạn niêm phong của từng bounty (xem ngày cụ thể trong file đó). Trước hạn đó, code vẫn bị niêm phong và đội không đăng.

## đóng góp

Repo này chủ yếu là đội OMNI X viết từ kinh nghiệm thật. Bạn đọc thấy sai, lỗi thời, hoặc có cách làm tốt hơn — mở issue hoặc pull request, đội sẽ xem. Chỉ nhận đóng góp không chứa secret, không chứa code vi phạm niêm phong của bounty đang chạy.

## disclaimer

Nội dung trong repo này là kinh nghiệm và hướng dẫn kỹ thuật, **không phải lời khuyên tài chính, không phải lời mời đầu tư**. Crypto có rủi ro mất tiền thật; tự nghiên cứu và tự chịu trách nhiệm với quyết định của mình. Số liệu về giải thưởng, hạn nộp và kết quả bounty có thể đổi theo nền tảng — đối chiếu với trang chính thức của bounty trước khi hành động.
