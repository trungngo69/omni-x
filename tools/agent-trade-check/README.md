# agent-trade-check

Tiny CLI for checking whether viral AI trading claims reconcile internally.

```bash
python3 check_claim.py --markets-per-hour 13 --avg-profit 839 --daily-profit 3621
```

Output flags claims whose implied daily profit does not match the claimed daily profit.
