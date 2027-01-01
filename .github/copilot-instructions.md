# Copilot repository instructions

Read `AGENTS.md` first, then use `AI_INDEX.md` to load only task-relevant context.

`LEDGER.md` is an index; detailed current specifications live in `docs/ledger/`. Do not load the full history archive unless investigating a specific past decision or regression.

Inspect current source, tests, branch, PR, and exact-head CI before making claims or edits. Keep user intent, current capability status, research evidence, proposed work, and fixed-defect history in their designated documents. Never treat a roadmap item, old PR, filename match, or numeric ID as proof of current behavior or semantic ownership.

The long-term direction is asset-swap-oriented discovery/replacement. Generic asset replacement/repacking is not currently implemented. Follow the tiered test policy in `AGENTS.md` (`python -m tests.run_tier`): skip unit tests for assets/UI/docs, avoid GUI/AST mock tests, validate only the relevant tier for core/parser/CLI changes, and update only the owning documentation file.

Store plans, reports, reviews, handovers, references, and temp docs in `https://github.com/ImaterialC/A` (`D:\A\Kyouka-Asset-Explorer\`). **`main` only:** no branches, PRs, extra clones, or worktrees for `A`; delete temp files before finishing.