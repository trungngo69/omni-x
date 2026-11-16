# Các bounty make.fun đội đang chơi

> Cập nhật ngày 16/11/2026. Giải thưởng, hạn nộp và kết quả lấy từ trang chính thức của từng bounty — đối chiếu lại trước khi hành động vì nền tảng có thể đổi lịch. Đội KHÔNG đăng submission id hay claim code ở đây (đó là thông tin riêng của entrant).

| bounty | giải | hạn nộp | trạng thái |
| --- | --- | --- | --- |
| token-radar-01 — dashboard xếp hạng protocol chưa có token | $1.325 (hạng 1: $1.000) | 14/12/2026 10:00 UTC | đã nộp 16/11/2026, đang chờ chấm; kết quả dự kiến 28/12/2026 |
| free-model-aggregator-02 — server gộp các model free | $500 | 17/11/2026 10:30 VN | đã nộp 16/11/2026, đang chờ chấm; kết quả dự kiến 01/12/2026 |
| github-core-clone-01 — git forge tương thích GitHub (clone/push HTTP, REST, GraphQL, MCP) | $500 | 21/11/2026 13:30 VN | đã nộp 16/11/2026, đang chờ chấm |
| makefun-frontend-01 — frontend (harness program/v1, recordings) | $500 | 17/11/2026 19:30 VN | đang build |

## ghi chú từng bounty

- **token-radar-01:** entry dashboard xếp hạng protocol chưa có token từ snapshot DefiLlama, build mới hoàn toàn, transcript bundle bắt buộc. Check local trước khi nộp: 14/14 pass.
- **free-model-aggregator-02:** entry là một server chọn model free theo rating, có failover. Lưu ý: entry này cần key OpenRouter (tài khoản đã mua tối thiểu 10 credits) thì các model call mới chạy và mới được xếp hạng; đội quyết định không mua key nên entry giữ nguyên như đã nộp.
- **github-core-clone-01:** entry git forge viết mới hoàn toàn, Node 22 stdlib-only, deterministic. Grade-local trước khi nộp: 903/1000 (feature 600/600, agent 200/200, perf 103/200).
- **makefun-frontend-01:** bounty ít đối thủ nhất trong 4 bounty đội chơi. Yêu cầu recordings niêm phong và repo GitHub công khai — xem chi tiết trong kit của bounty.

## code nguồn mở khi nào

Code nguồn từng entry chỉ mở công khai sau khi hết hạn niêm phong của bounty đó. Xem ngày cụ thể trong [`ROADMAP.md`](../ROADMAP.md).
