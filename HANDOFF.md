# HANDOFF — rebate-payout-validator (Payout Math)

**Phase:** LIVE. **Max's audit signed off 2026-10-27:** the arithmetic is exact, the bounds are disclosed honestly, and his three audit fixes (68d2275: three-lane footer, engagement section, per-page canonicals) are verified live. The repo has been public since 2026-11-02.

**Live:** https://payoutmath.lailarallc.com (also https://payoutmath.pages.dev)

## 2026-12-18 12:08

**What changed:** A 19th rule, "Paid in full when less was earned": a distributor paid for a part quarter (B1.1), or a late-document claim paid in full (A8.2).

**Why:** Either one made the validator abort. Owner ruling, 2026-12-18: check for it, plant no examples.

**State:** 129 defects, 18 planted classes and every dollar are unchanged. Tests 33 → 36. Page checked at 1440 and 375.

**Next:** Needs-you items 1 and 2 of 2026-12-11 are closed. Next review 2027-01-08.

---

## 2026-12-12 NEEDS-YOU pass
- 2026-12-12 — #103 DONE: rulebook B5.2 says a baseline of zero or less counts as no baseline (matches `growth_cents`); validator output byte-identical; tests 32 → 33.
- 2026-12-12 — #104 DONE (no change): FAILURES.md kept per owner ruling.

## 2026-12-11 improvement pass (batch run)

- **Branch:** `claude/improve-2026-12-11`, worktree `C:\Users\mssha\projects\active\rebate-payout-validator-improve-2026-12-11`. Local commits only. Not pushed or merged.
- **Done:** payout edge-case tests (zero, negative, returned, tier-boundary, carried-forward tier), 5 code-review fixes, and `FAILURES.md`. `python -I -m unittest discover -s tests -v` now runs 32 tests (was 20), all passing. Generated artifacts are unchanged. gitleaks found no leaks in history or the tree.
- **Next:** owner reviews Needs you. The branch is test- and doc-only, so it can merge once reviewed. Next review 2027-01-08.
- **Needs you:**
  1. A distributor paid for a quarter it was not fully enrolled in (B1) has no defect class, and the validator aborts on it. 0 cases today. Add a 19th class, or leave it?
  2. A full payment on an A8 partial claim has no class, and the validator aborts (carried from 2026-11-02). 0 cases.
  3. Rulebook B5.2 is silent on a zero baseline. The code treats zero as no baseline. Add a clause to the rulebook template, or leave it? No figure moves.
  4. `FAILURES.md` was created under the batch brief, against the 2026-11-02 "wait for the owner's word". Keep it?
- **Left alone:** the shared checkout is on `main` at c1283ed, 3 commits behind origin/main. Also left alone: worktree `rebate-payout-validator-mobile-tables` (`fix/mobile-tables-stack`) and the remote branch `fix/voice-dashes`, both other sessions' work.
- **Lower-priority review items not done:** fixture IDs as named constants; `sys.path` cleanup in `ValidatorEdgeCases`; claim edges at A8 grace day 75/76, the first spring day and the filing deadline; a validator-level growth-bonus case.

## Where it stands (2026-10-22, ccdcea3)

- **Universe** (owner-approved channel; DECISIONS):
  - 42 contractors, a 1,100-claim rate base, and 20 distributors × 4 quarters.
  - Tier thresholds are T2 $50,700 / T3 $163,800 / T4 $327,600. The rates are unchanged original draws.
  - **Payout $521,804**: $401,971 of rebates plus $119,833 of install bonuses.
  - Sell-in is $13.99M, and the effective rebate rate is 2.87%.
  - 0 distributors earn $0, and the largest distributor is 10.5% of sell-in.
- **Validator:** recovers all 129 planted defects exactly. All 18 classes exist; 9 are ranked on the page and 9 are grouped as "Other", by program. `python -I -m unittest discover -s tests` passes all 12 tests.
- **Bounds:** the claim-share bound passes (11.0%). The overpaid-dollar bound fails (3.4% against 10–15%); that is disclosed and was not re-tuned.
- **Realism reviews** (`docs/realism-review.md`): five passes. The fourth and fifth were PASS WITH FINDINGS; every finding is fixed or recorded as accepted (U6 and V2 accepted, V4 noted).
- **Deploy:** live at https://payoutmath.lailarallc.com, with all four CI jobs green. The OG card is live.

## Open

1. ~~Max audits the live site~~: **signed off 2026-10-27.**
2. **Pre-flip items, done 2026-10-27:**
   - Name screen: CLEAR WITH NEAR-MISSES (`docs/name-screen.md`). Galewick is clear. "Pennridge HVAC" was renamed **"Alvandale HVAC"** (owner ruling, 2026-11-02). The replacement screened clear. Brenwyn is a LOW near-miss and is kept.
   - Real README: done. Numbers are artifact-fed, enforced by tests and CI.
   - Pre-ship: READY. A fresh clone runs the full pipeline with zero diff, all 14 tests pass, `npm ci` and the build succeed, no secrets appear in tracked files or history, and `.gitignore` covers secrets.
3. **Public flip: done 2026-11-02.** The owner confirmed at the `/publish` prompt. https://github.com/lailarallc/rebate-payout-validator is PUBLIC.

## Pipeline

```
python -I scripts/roll_parameters.py
python -I scripts/render_rules.py
python -I scripts/generate_universe.py
python -I scripts/validate.py
python -I scripts/bound_check.py
python -I scripts/build_site_data.py
npm --prefix web run build
```

Commit the regenerated artifacts. CI refuses to deploy if they are stale.

## 2026-12-21 13:43

**What changed:** SvelteKit moved to 2.70.4 and the other build tools updated within their major versions; cookie held at 0.7.2 or later by an npm override.

**Why:** OPEN-ITEMS #75: Dependabot and code-scan alerts.

**State:** The new build matches the old one pixel for pixel at 1440 and 375. 36 tests pass. Nothing visitors see changed. Four SvelteKit alerts stay open: their only fix is version 3, and they concern server features this static site does not use.

**Next:** Nothing open from this change.

---

## 2026-12-23 2027 refresh

**What changed:** Frame 1.6.0 (2027 colors, Source Serif 4, shared tab icon), a header link to the write-up, voice v3 copy, a rule trail on every wrong decision, links from each number to its rows, a closing section on how to check the figures, and a one-page summary at `/summary`.

**Why:** First tool of the 2027 refresh (plan: "Lailara 2027 plan, version 3").

**State:** 129 decisions and every dollar unchanged. Tests 36 → 41. Checked at 1440 and 375: nothing scrolls sideways, and the summary prints on one page.

**Next:** New screenshot, video and share image, redone once and last (consistency rule 1). Owner rulings wanted on the rulebook page's long dashes and builder words, and on naming the bound sources.

---

## 2026-12-23 (Claude chat session): rulebook plain words, no vendor names

Owner rulings 2026-12-23. The rulebook template and renderer lose every long dash and the builder words ("seeded draw", "seed-locked", "distance by construction"); the 1.1 changelog says "a second, separate realism review". The two bound sources no longer name a vendor ("a rebate-audit vendor, in 2026"; "a 2013 vendor press release quoting Forrester on high-tech manufacturers"). Both bounds stay and stay disclosed: no bound, figure, parameter or data row changed. Pipeline re-run in order; 41 tests pass; only the rulebook, its copies, bound_check.json and summary.json differ. Left alone: `docs/anchors-research.md` still names the vendors as research sources with links; it is a research record, not page copy.
