# Tools index

Generated 2026-12-31 by [tools-index](../tools/tools-index/) from the known repository tree. 16 tools. An entry whose directory leaves the tree, or a tool directory with no entry, refuses generation instead of drifting.

## On-chain checks

| Tool | Added | What it does |
| --- | --- | --- |
| [agent-trade-check](../tools/agent-trade-check/) | 2026-12-14 | Checks whether viral AI trading claims reconcile internally before anyone repeats the numbers. |
| [constant-product-exit](../tools/constant-product-exit/) | 2026-12-26 | Estimates what a sale into a constant-product pool actually returns, splitting fee and curve price impact exactly. |
| [contract-address-validator](../tools/contract-address-validator/) | 2026-12-19 | Refuses a bad or truncated EVM contract address, with EIP-55 checksum validation, before anyone acts on it. |
| [holder-concentration](../tools/holder-concentration/) | 2026-12-27 | Turns a holder list into top-N share, HHI, Gini and Nakamoto coefficient on an explicit supply basis. |
| [mint-progress-scale](../tools/mint-progress-scale/) | 2026-12-20 | Pins down the scale of a mint-progress getter, raw versus scaled versus per-mint divisor, before recording the count. |
| [rpc-error-classifier](../tools/rpc-error-classifier/) | 2026-12-21 | Separates RPC transport failures from on-chain reverts, with multi-endpoint consensus, before either enters a log. |
| [thin-pool-check](../tools/thin-pool-check/) | 2026-12-15 | Compares a bag with the pool it would sell into and checks top-10 holder concentration before planning an exit. |

## Campaign operations

| Tool | Added | What it does |
| --- | --- | --- |
| [bounty-evidence-pack](../tools/bounty-evidence-pack/) | 2026-12-25 | Checks a bounty submission pack so every claim is tied to openable evidence of the types the brief requires. |
| [campaign-deadline](../tools/campaign-deadline/) | 2026-12-23 | Converts a stated campaign deadline to Asia/Bangkok or refuses when the timezone is missing or ambiguous. |
| [campaign-tag-checker](../tools/campaign-tag-checker/) | 2026-12-16 | Checks a campaign draft against the brief and reports exactly which required handles, hashtags and links are missing. |

## Content quality

| Tool | Added | What it does |
| --- | --- | --- |
| [media-qc-checklist](../tools/media-qc-checklist/) | 2026-12-22 | Gates a campaign image or video on recorded evidence only, with versioned filenames and reused-name refusal. |
| [x-article-coverage](../tools/x-article-coverage/) | 2026-12-17 | Stops a false 'never posted about this' claim by requiring an angle log across three surfaces before concluding. |

## Reporting and indexes

| Tool | Added | What it does |
| --- | --- | --- |
| [changelog-entry](../tools/changelog-entry/) | 2026-12-28 | Generates one dated, source-linked changelog entry or inserts it into an existing changelog in the right place. |
| [commit-message-check](../tools/commit-message-check/) | 2026-12-31 | Checks a commit message before pushing, refusing secret material and full wallet addresses outright. |
| [tools-index](../tools/tools-index/) | 2026-12-30 | Generates this tools index from the known repository tree, refusing dead links and silent omissions alike. |
| [weekly-index](../tools/weekly-index/) | 2026-12-29 | Generates a weekly index of shipped work, refusing out-of-week entries and any link that is dead. |
