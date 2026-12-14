# AI Trading Agents: Verification Checklist

**Date:** 2026-12-14
**Scope:** public X posts reviewed on 2026-12-14, including one guide that disclosed simulated numbers.

Viral agent-trading posts often share a template: a young genius, a team of agents, perfect rug avoidance, and a balance up 30x overnight. The architecture can be useful. The profit claims usually are not verified.

## Red flags

- No public wallet, transaction history, fees, slippage, or drawdown
- Internal math that does not reconcile
- Perfect exits and rugs avoided every time
- Simulated results reposted as real performance
- A dashboard image used as profit proof

## Safe architecture

```text
scanner -> skeptic (veto) -> risk -> executor -> logger
                     |
                     +-> default: NO TRADE
```

- Separate scanner, skeptic, risk, executor, and logger roles
- Give the skeptic veto power
- Cap daily loss and add a kill switch
- Paper trade first and publish the full ledger

## Verification standard

Publish the wallet before the run, every transaction, fees, slippage, drawdown, and a benchmark. Without that, treat the post as marketing, not evidence.

> ChatGPT and Grok cannot trade alone. Connecting them to an API key or wallet is where beginners lose real money: leaked keys, hallucinated orders, prompt injection, and slippage.
