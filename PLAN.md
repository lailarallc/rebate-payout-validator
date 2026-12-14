# PLAN — rebate-payout-validator (Payout Math)

Tier: Heavy.

## Goal

_Confirmed by owner 2026-10-15 via /clarify. Full record: [docs/clarify-log.md](docs/clarify-log.md); anchors: [docs/anchors-research.md](docs/anchors-research.md)._

- **What:** Payout Math (payoutmath.lailarallc.com) audits one program year of an invented HVAC manufacturer's incentive payouts against its own published rules. It is the flagship receipt for Lailara's rebate & incentive lane. Repo name stays `rebate-payout-validator`.
- **Verdict:** leads with overpaid — "$X of $Y approved for payout should never have been approved." Gross underpaid is the second number on the page: full size, same grain, never netted, not a co-headline.
- **Universe:** Galewick / Galewick Climate Systems (invented; trademark check before launch). Manufacturer → distributors → installing contractors. Two families: contractor SPIFF (42 contractors, 1,100-claim rate base) and tiered volume rebate (20 distributors × 4 quarters = 80 member-periods). Program-year payout is $500K–$1M (owner-sourced resize, 2026-10-22, DECISIONS). Seasonal. No element may mirror any real program operator or client the owner has worked with.
- **Defects:** 18 classes. Existence = PRACTITIONER anchor (owner's judgment). Rates: C 2.0% / O 0.75% / R 0.2%, applied uniformly; vendor aggregate leakage is a sanity bound only. Owner calls (P) and Claude's accepted guesses (A) labeled separately. Rejection-rate caveat recorded.
- **Validator rules:** multi-defect claims expected; one primary class per claim by fixed precedence eligibility → evidence → math (stated on page); per class "primary on M / present on N" (N informational); multi-defect count at full size; rule-based partial payments pass, ad-hoc partials are class #18; any displayed class under 5 groups into "other."
- **Out:** Cinderhaven entanglement, net-only verdict, tuning rates for drama, servers (static precompute).
- **Done:** criteria pinned → universe generated → dollar bound checked (no re-tuning) → ~~owner eyeballs 20 sampled claims~~ independent adversarial realism reviews (replaced, DECISIONS 2026-10-16) → three views (verdict, claims, program) on Lailara frame, checked at 1440 + 375 → deploy → flip public. ~2–2.5 weeks.

## Next

Items 1–4 of the original arc are done: rulebook (v1.1), generator, bound check, and realism gates (five adversarial reviews). The tool is live, Max's audit is signed off (2026-10-27), and the code review (2026-11-02) is done.

1. ~~Public flip~~: done 2026-11-02.
2. Then stable maintenance only: re-run `/improve` on the next-review date in the Improvement History below.

## Arc: improvement pass 2026-12-11 (payout edge-case tests)

- **Goal:** Improvement pass: pin the payout math at its edges (zero, negative, returned, tier-boundary) with tests that do not borrow the code's own arithmetic, and close the workflow-file gap.
- **Why this arc, why now:** Scheduled review, overdue since 2026-11-30 (batch run, no owner interview). Open owner items: `FAILURES.md` missing; two latent validator gaps from the 2026-11-02 review. Audit found: golden values covered only the lower side of each threshold; the validator had no fixture-level test of returns, negative volume, boundary pay or a carried-forward tier.
- **Tasks:**
  - [x] Golden values: one cent under T3 and T4, exactly T4, zero and negative volume, B6.3 round-down.
  - [x] `ValidatorEdgeCases`: the validator on a hand-built temp ledger (returns under a threshold, ignored returns #14, negative volume, exact threshold paid Tier 1 #12, carried-forward tier #17, correct $0 denial, last spring day #9, rule-based A8 partial).
  - [x] Code-review fixes (5 commits) and `FAILURES.md`.
- **Out of scope:** a defect class for a not-enrolled distributor paid (B1) and for a full payment on an A8 partial; the rulebook's silence on a zero baseline. All three are owner rulings (HANDOFF, Needs you). Web build not re-run: no web file changed.
- **Definition of done:** `python -I -m unittest discover -s tests -v` passes 32 tests; a mutation removing return netting fails `ValidatorEdgeCases`; committed artifacts unchanged (`git diff --exit-code` on the generated paths).

## Improvement History

### 2026-11-02 — Improvement pass
- **Trigger:** user-initiated, before publication.
- **What was reviewed:** workflow files, code organization, tests, dependencies, docs, and git hygiene. Deep reviews were covered by the same-day nine-reviewer `/ce:code-review`, security included (DECISIONS 2026-11-02).
- **What was fixed:**
  - `PLAN.md` "Next" brought up to date. It had listed four finished items and a gate that was replaced.
  - Project `CLAUDE.md` added: pipeline order, the generated files never to hand-edit, and the repo's integrity rules.
- **Deferred:**
  - `FAILURES.md` is not created yet. Global rules require confirming before a state file is created, so it waits for the owner's word.
  - Latent risks from the code review are recorded in DECISIONS: A8 full-paid has no class, and stacked #13/#15 statements could net within a record.
- **Next review:** 2026-11-30.

### 2026-12-11 — Improvement pass
- **Trigger:** scheduled review (overdue since 2026-11-30), batch run without an owner interview.
- **What was reviewed:** workflow files, code, tests, dependencies, docs, git hygiene, secrets (gitleaks history + tree), a hand security pass, a data review of the payout math, and a five-reviewer `ce-code-review`.
- **What was fixed:**
  - 3 golden-value tests (tier upper edges, zero/negative volume, B6.3 round-down) and 9 `ValidatorEdgeCases` tests on a temp ledger. Tests: 20 to 32.
  - Review fixes: validator abort reported as a test error; class 17 case; positive "only these flagged" assertion; zero-baseline check labelled as code policy; `unittest.main` guard moved to the end.
  - `FAILURES.md` created.
- **Deferred:** B1 not-enrolled and A8 full-paid have no defect class (validator aborts loudly; 0 cases today); rulebook silent on a zero baseline. Owner rulings.
- **Next review:** 2027-01-08.
