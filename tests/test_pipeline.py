"""Pipeline tests. Run: python -m unittest discover -s tests

Intent, not letter: the validator must recover exactly the defects the generator planted,
reading only what Galewick's systems hold; and the whole pipeline must be byte-stable.
"""

import csv
import re
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ["roll_parameters.py", "render_rules.py", "generate_universe.py", "validate.py", "bound_check.py",
           "build_site_data.py", "build_readme.py"]
ARTIFACTS = sorted([*ROOT.glob("data/*.csv"), ROOT / "rules" / "parameters.json",
                    ROOT / "rules" / "galewick-program-rules.md", ROOT / "build" / "results.json",
                    ROOT / "build" / "bound_check.json", ROOT / "web" / "src" / "lib" / "data" / "summary.json",
                    ROOT / "web" / "src" / "lib" / "data" / "rules.html", ROOT / "web" / "static" / "data" / "flagged.json",
                    ROOT / "README.md"])


def run_script(s):
    r = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / s)], capture_output=True, text=True, cwd=ROOT)
    if r.returncode:
        raise AssertionError(f"{s} failed:\n{r.stdout}\n{r.stderr}")


def run_pipeline():
    for s in SCRIPTS:
        run_script(s)


def digest():
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in ARTIFACTS}


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run_pipeline()
        cls.first = digest()
        run_pipeline()
        cls.second = digest()
        cls.results = json.loads((ROOT / "build" / "results.json").read_text(encoding="utf-8"))

    def test_byte_identical_rebuild(self):
        self.assertEqual(self.first, self.second)

    def test_validator_never_reads_planted_truth(self):
        """Behavioural: with the planted truth file absent, the validator's output is byte-identical."""
        planted = ROOT / "data" / "planted.csv"
        hidden = ROOT / "data" / "planted.csv.hidden"
        results = ROOT / "build" / "results.json"
        before = results.read_bytes()
        planted.rename(hidden)
        try:
            run_script("validate.py")
            after = results.read_bytes()
        finally:
            hidden.rename(planted)
            run_script("validate.py")
        self.assertEqual(before, after)

    def test_validator_recovers_every_planted_defect_exactly(self):
        got = {f["record_id"]: ";".join(map(str, f["classes"])) for f in self.results["flagged"]}
        with open(ROOT / "data" / "planted.csv", encoding="utf-8", newline="") as f:
            want = {r["record_id"]: r["classes"] for r in csv.DictReader(f)}
        self.assertEqual(got, want)

    def test_every_class_is_planted_except_19(self):
        # Class 19 is checked, never planted (owner, 2026-12-18): ValidatorEdgeCases covers it.
        present = {c["class"] for c in self.results["classes"] if c["present_count"] > 0}
        self.assertEqual(present, set(range(1, 19)))
        self.assertEqual({c["class"] for c in self.results["classes"]}, set(range(1, 20)))

    def test_primary_dollars_sum_to_verdict(self):
        v, cls = self.results["verdict"], self.results["classes"]
        self.assertEqual(sum(c["over_cents"] for c in cls), v["over_cents"])
        self.assertEqual(sum(c["under_cents"] for c in cls), v["under_cents"])
        self.assertEqual(sum(f["delta_cents"] for f in self.results["flagged"] if f["delta_cents"] > 0),
                         v["over_cents"])

    def test_rule_trail_agrees_with_the_verdict(self):
        """Each flagged record's trail fails exactly its defect classes, first failure = primary class."""
        steps = self.results["trail_steps"]
        for f in self.results["flagged"]:
            trail = f["trail"]
            self.assertEqual(len(trail), len(steps[f["record_type"]]), f["record_id"])
            self.assertTrue(all(s["status"] in ("pass", "fail", "na", "result") and s["text"] for s in trail))
            fails = [s for s in trail if s["status"] == "fail"]
            self.assertEqual(sorted(s["class"] for s in fails), f["classes"], f["record_id"])
            self.assertEqual(fails[0]["class"], f["primary"], f["record_id"])
            self.assertFalse(any("class" in s for s in trail if s["status"] != "fail"), f["record_id"])
            # The last step states the result, with the same paid and earned as the record.
            self.assertIn(trail[-1]["status"], ("result", "fail"))

    def test_site_trail_matches_validator(self):
        flagged = json.loads((ROOT / "web" / "static" / "data" / "flagged.json").read_text(encoding="utf-8"))
        code = {"pass": "p", "fail": "f", "na": "n", "result": "r"}
        by_id = {f["record_id"]: f for f in self.results["flagged"]}
        for f in flagged:
            want = [[s["rule"], code[s["status"]], s["text"]] for s in by_id[f["id"]]["trail"]]
            self.assertEqual(f["tr"], want, f["id"])

    def test_class_counts_split_by_direction(self):
        for c in self.results["classes"]:
            self.assertEqual(c["over_count"] + c["under_count"], c["primary_count"], c["class"])
            self.assertEqual(c["over_count"] > 0, c["over_cents"] > 0, c["class"])
            self.assertEqual(c["under_count"] > 0, c["under_cents"] > 0, c["class"])

    def test_program_heading_still_holds(self):
        """The page heading says more decisions start with members and more dollars with Galewick."""
        s = json.loads((ROOT / "web" / "src" / "lib" / "data" / "summary.json").read_text(encoding="utf-8"))
        tot = {o: [sum(c["primary_count"] for c in s["classes"] if c["origin"] == o),
                   sum(c["over_cents"] + c["under_cents"] for c in s["classes"] if c["origin"] == o)]
               for o in ("submitted", "calculated")}
        self.assertGreater(tot["submitted"][0], tot["calculated"][0])
        self.assertGreater(tot["calculated"][1], tot["submitted"][1])

    def test_over_and_under_are_never_netted(self):
        v = self.results["verdict"]
        self.assertGreater(v["over_cents"], 0)
        self.assertGreater(v["under_cents"], 0)
        self.assertNotIn("net_cents", v)

    def test_no_floats_in_results(self):
        def walk(x):
            if isinstance(x, float):
                raise AssertionError(f"float in results: {x}")
            if isinstance(x, dict):
                for y in x.values():
                    walk(y)
            if isinstance(x, list):
                for y in x:
                    walk(y)
        walk(self.results)

    def test_primary_class_direction_matches_rulebook(self):
        over_only = {1, 2, 4, 5, 6, 7, 8, 10, 14, 16, 19}
        under_only = {3, 11, 17}
        for f in self.results["flagged"]:
            if f["primary"] in over_only:
                self.assertGreater(f["delta_cents"], 0, f["record_id"])
            if f["primary"] in under_only:
                self.assertLess(f["delta_cents"], 0, f["record_id"])

    def test_distributor_sell_in_covers_contractor_claims(self):
        bought = {}
        with open(ROOT / "data" / "purchase_lines.csv", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                k = (r["distributor_id"], r["sku"])
                bought[k] = bought.get(k, 0) + int(r["units"])
        claimed = {}
        with open(ROOT / "data" / "claims.csv", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["invoice_model"]:
                    k = (r["distributor_id"], r["invoice_model"])
                    claimed[k] = claimed.get(k, 0) + 1
        over = {k: (v, bought.get(k, 0)) for k, v in claimed.items() if v > bought.get(k, 0)}
        self.assertEqual(over, {})

    def test_no_claim_received_outside_program_operation(self):
        with open(ROOT / "data" / "claims.csv", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertTrue(all("2025-01-01" < r["received_date"] <= self.results["universe"]["as_of"] for r in rows))

    def test_site_data_matches_validator(self):
        s = json.loads((ROOT / "web" / "src" / "lib" / "data" / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(s["verdict"], self.results["verdict"])
        flagged = json.loads((ROOT / "web" / "static" / "data" / "flagged.json").read_text(encoding="utf-8"))
        self.assertEqual(len(flagged), self.results["verdict"]["flagged_records"])
        self.assertEqual(sum(f["d"] for f in flagged if f["d"] > 0), self.results["verdict"]["over_cents"])

    def test_readme_has_no_hand_entered_numbers(self):
        """Every digit in README.md sits inside a generated block (scripts/build_readme.py)."""
        import re
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        blocks = re.findall(r"<!-- generated:(\w+):begin -->", text)
        self.assertEqual(sorted(blocks), ["findings", "stack"])
        outside = re.sub(r"<!-- generated:(\w+):begin -->.*?<!-- generated:\1:end -->", "", text, flags=re.S)
        self.assertEqual(re.findall(r"\d", outside), [])

    def test_readme_verdict_matches_results(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        v = self.results["verdict"]
        for cents in (v["over_cents"], v["under_cents"], v["approved_cents"]):
            amount = re.escape(f"${round(cents / 100):,}")
            self.assertRegex(text, rf"(?<![\d,]){amount}(?![\d,])")

    def test_rulebook_has_no_unrendered_placeholder(self):
        self.assertNotIn("{{", (ROOT / "rules" / "galewick-program-rules.md").read_text(encoding="utf-8"))


class RuleArithmetic(unittest.TestCase):
    """Golden values computed by hand from rulebook v1.1 (rules/galewick-program-rules.md), not from code.

    The validator borrows its rule arithmetic from the generator, so exact recovery of planted defects
    cannot catch a bug in that shared arithmetic. These values are the independent oracle. If a re-roll
    changes a rulebook parameter, re-derive them from the rendered rulebook.
    """

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "scripts"))
        import generate_universe as g
        cls.g = g

    def test_rulebook_parameters_are_the_ones_these_values_assume(self):
        tiers = [(t["threshold_usd"], t["rate_pct"]) for t in self.g.TIERS]
        self.assertEqual(tiers, [(0, 0.0), (50700, 1.75), (163800, 3.25), (327600, 5.25)])
        self.assertEqual((self.g.PARAMS["growth_threshold_pct"], self.g.PARAMS["growth_bonus_pct"]), (113, 0.75))

    def test_b4_1_threshold_is_equal_to_or_greater_than(self):
        self.assertEqual(self.g.tier_for(5_069_999), 1)
        self.assertEqual(self.g.tier_for(5_070_000), 2)    # exactly $50,700 reaches Tier 2
        self.assertEqual(self.g.tier_for(16_380_000), 3)
        self.assertEqual(self.g.tier_for(32_760_000), 4)

    def test_b4_tier_rebates(self):
        self.assertEqual(self.g.correct_rebate(5_070_000, 2), 88_725)        # $50,700 x 1.75% = $887.25
        self.assertEqual(self.g.correct_rebate(16_380_000, 3), 532_350)      # $163,800 x 3.25% = $5,323.50
        # Tier 4: 3.25% on the first $327,600 ($10,647.00) + 5.25% on $72,400 above it ($3,801.00)
        self.assertEqual(self.g.correct_rebate(40_000_000, 4), 1_444_800)

    def test_b5_growth_bonus_at_exactly_the_threshold(self):
        self.assertEqual(self.g.growth_cents(11_300_000, 10_000_000), 84_750)   # 113% earns 0.75% = $847.50
        self.assertEqual(self.g.growth_cents(11_299_999, 10_000_000), 0)
        self.assertEqual(self.g.growth_cents(11_300_000, None), 0)               # no baseline, no bonus

    def test_a2_2_spring_rate_is_cooling_only_and_ends_april_30(self):
        from datetime import date
        self.assertEqual(self.g.amount_cents("GW-AC17", date(2025, 4, 30)), 18_000)
        self.assertEqual(self.g.amount_cents("GW-AC17", date(2025, 5, 1)), 12_000)
        self.assertEqual(self.g.amount_cents("GW-FG96", date(2025, 3, 15)), 9_000)   # furnaces: no spring rate

    def test_b4_tier_upper_edges(self):
        # One cent under a threshold stays in the lower tier and earns the lower tier's rate.
        self.assertEqual(self.g.tier_for(16_379_999), 2)
        self.assertEqual(self.g.correct_rebate(16_379_999, 2), 286_649)     # $163,799.99 x 1.75% = $2,866.49
        self.assertEqual(self.g.tier_for(32_759_999), 3)
        self.assertEqual(self.g.correct_rebate(32_759_999, 3), 1_064_699)   # $327,599.99 x 3.25% = $10,646.99
        # Exactly $327,600 is Tier 4 with nothing above the threshold: 3.25% x $327,600 = $10,647.00
        self.assertEqual(self.g.correct_rebate(32_760_000, 4), 1_064_700)

    def test_b4_zero_and_negative_volume_earn_nothing(self):
        # Returns can exceed a quarter's purchases (B3.2), so qualifying volume can be zero or negative.
        for volume in (0, -150_000):
            self.assertEqual(self.g.tier_for(volume), 1)
            self.assertEqual(self.g.correct_rebate(volume, 1), 0)
            self.assertEqual(self.g.growth_cents(volume, 10_000_000), 0)
        # B5.2: a baseline of zero or less counts as no baseline, so no growth bonus (DECISIONS 2026-12-12).
        self.assertEqual(self.g.growth_cents(11_300_000, 0), 0)
        self.assertEqual(self.g.growth_cents(11_300_000, -150_000), 0)

    def test_b5_2_rulebook_states_the_zero_baseline_rule_the_code_applies(self):
        # The published rulebook must say what growth_cents does, so the guard is rule, not code policy.
        for path in (ROOT / "rules" / "galewick-program-rules.md", ROOT / "web" / "static" / "rules" / "galewick-program-rules.md"):
            text = path.read_text(encoding="utf-8")
            start = text.index("B5.2 The **baseline**")
            b5_2 = text[start:text.index("### B6.", start)]
            self.assertIn("A baseline of zero or less counts as no baseline.", " ".join(b5_2.split()), path.name)
        html = (ROOT / "web" / "src" / "lib" / "data" / "rules.html").read_text(encoding="utf-8")
        self.assertIn("A baseline of zero or less counts as no baseline.", " ".join(html.split()))

    def test_b6_3_each_amount_rounds_down_to_the_cent(self):
        self.assertEqual(self.g.correct_rebate(5_070_099, 2), 88_726)       # $50,700.99 x 1.75% = $887.267...
        self.assertEqual(self.g.growth_cents(11_300_099, 10_000_000), 84_750)  # $113,000.99 x 0.75% = $847.507...

    def test_a8_partial_is_a_quarter_of_the_bonus(self):
        self.assertEqual(self.g.PARTIAL_PCT, 25)
        self.assertEqual(self.g.amount_cents("GW-AC17", date_(2025, 6, 2)) * self.g.PARTIAL_PCT // 100, 3_000)


def date_(y, m, d):
    from datetime import date
    return date(y, m, d)


class ValidatorEdgeCases(unittest.TestCase):
    """The validator on tiny hand-built ledgers: zero, negative, returned and tier-boundary records.

    Points validate.DATA at a temporary folder, so the committed data is never read or written.
    """

    STATEMENT_COLS = ["distributor_id", "quarter", "volume_basis_cents", "tier_applied", "method_applied",
                      "baseline_used_cents", "rebate_paid_cents", "growth_paid_cents", "total_paid_cents"]
    CLAIM_COLS = ["claim_id", "contractor_id", "distributor_id", "serial", "invoice_serial", "ordered_model",
                  "invoice_model", "claim_model", "install_date", "received_date", "invoice_doc_date",
                  "registration_doc_date", "status", "denial_reason", "paid_cents"]

    @classmethod
    def setUpClass(cls):
        import tempfile
        sys.path.insert(0, str(ROOT / "scripts"))
        import validate
        cls.v = validate
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.real_data = validate.DATA
        validate.DATA = Path(cls.tmp.name)
        cls.addClassCleanup(setattr, validate, "DATA", cls.real_data)
        d = Path(cls.tmp.name)

        def write(name, cols, rows):
            with open(d / name, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(cols)
                w.writerows(rows)

        write("distributors.csv", ["distributor_id", "name", "enrollment_date"],
              [[f"D90{i}", f"Fixture {i}", "2020-01-01"] for i in range(1, 6)]
              + [["D906", "Fixture 6", "2025-01-02"], ["D907", "Fixture 7", "2025-01-01"]])
        write("purchase_lines.csv", ["distributor_id", "invoice_date", "sku", "units", "amount_cents"], [
            ["D901", "2025-01-10", "GW-AC15", 1, 5_100_000],   # returns pull this under the Tier 2 threshold
            ["D902", "2025-01-10", "GW-AC15", 1, 5_100_000],
            ["D903", "2025-01-10", "GW-AC15", 1, 100_000],     # returns exceed purchases
            ["D904", "2025-01-10", "GW-AC15", 1, 5_070_000],   # exactly the Tier 2 threshold
            ["D905", "2025-01-10", "GW-AC15", 1, 4_000_000],   # Q1 Tier 1 ...
            ["D905", "2025-04-10", "GW-AC15", 1, 5_070_000],   # ... Q2 exactly Tier 2
            ["D906", "2025-01-10", "GW-AC15", 1, 5_070_000],   # enrolled the day after Q1 began
            ["D906", "2025-04-10", "GW-AC15", 1, 5_070_000],
            ["D907", "2025-01-10", "GW-AC15", 1, 5_070_000],   # enrolled the day Q1 began
        ])
        write("return_credits.csv", ["distributor_id", "credit_date", "sku", "units", "amount_cents"], [
            ["D901", "2025-02-10", "GW-AC15", 1, 30_001],
            ["D902", "2025-02-10", "GW-AC15", 1, 30_001],
            ["D903", "2025-02-10", "GW-AC15", 1, 300_000],
        ])
        write("baselines_2024.csv", ["distributor_id", "quarter", "qualifying_volume_cents"],
              [["D903", 1, 1_000_000]])
        write("rebate_statements.csv", cls.STATEMENT_COLS, [
            ["D901", 1, 5_069_999, 1, "none", "", 0, 0, 0],                 # correct: Tier 1 after returns
            ["D902", 1, 5_100_000, 2, "retroactive", "", 89_250, 0, 89_250],  # returns ignored
            ["D903", 1, -200_000, 1, "none", 1_000_000, 0, 0, 0],           # correct: negative volume, $0
            ["D904", 1, 5_070_000, 1, "none", "", 0, 0, 0],                 # boundary paid as Tier 1
            ["D905", 1, 4_000_000, 1, "none", "", 0, 0, 0],                 # correct
            ["D905", 2, 5_070_000, 1, "none", "", 0, 0, 0],                 # Q1 tier carried into Q2
            ["D906", 1, 5_070_000, 2, "retroactive", "", 88_725, 0, 88_725],  # paid for a part quarter
            ["D906", 2, 5_070_000, 2, "retroactive", "", 88_725, 0, 88_725],  # correct: full quarter
            ["D907", 1, 5_070_000, 2, "retroactive", "", 88_725, 0, 88_725],  # correct: full quarter
        ])
        write("contractors.csv", ["contractor_id", "name", "enrollment_date", "end_date", "home_distributor_id"],
              [["C9001", "Fixture Heating", "2020-01-01", "", "D901"]])
        write("serial_collisions.csv", ["serial", "model", "distributor_id"], [])
        write("claims.csv", cls.CLAIM_COLS, [
            # correct denial: ineligible model, paid $0, owed $0
            ["X1", "C9001", "D901", "S1", "S1", "GW-AC13", "GW-AC13", "GW-AC13", "2025-06-02", "2025-06-20",
             "2025-06-05", "2025-06-05", "denied", "Ineligible model", 0],
            # last spring day paid the standard rate: $120 paid, $180 owed
            ["X2", "C9001", "D901", "S2", "S2", "GW-AC17", "GW-AC17", "GW-AC17", "2025-04-30", "2025-05-10",
             "2025-05-01", "2025-05-01", "paid", "", 12_000],
            # registration 69 days after install (9 past the deadline), inside the A8 grace: 25% of $120 paid, correct
            ["X3", "C9001", "D901", "S3", "S3", "GW-AC17", "GW-AC17", "GW-AC17", "2025-06-02", "2025-07-15",
             "2025-06-05", "2025-08-10", "paid", "", 3_000],
            # the same late registration, paid the full $120: $30 owed
            ["X4", "C9001", "D901", "S4", "S4", "GW-AC17", "GW-AC17", "GW-AC17", "2025-06-02", "2025-07-15",
             "2025-06-05", "2025-08-10", "paid", "", 12_000],
            # X3's serial filed again, also late and paid in full: a duplicate, not class 19
            ["X5", "C9001", "D901", "S3", "S3", "GW-AC17", "GW-AC17", "GW-AC17", "2025-06-02", "2025-07-16",
             "2025-06-05", "2025-08-10", "paid", "", 12_000],
        ])
        try:
            stmts, _, cls.n_statements = validate.validate_statements()
            claims, _, cls.n_claims, _, _ = validate.validate_claims()
        except SystemExit as e:   # the validator aborts on an unexplained difference; report, don't exit
            raise AssertionError(f"validator aborted on a fixture: {e}") from None
        cls.statements = {f["record_id"]: f for f in stmts}
        cls.claims = {f["record_id"]: f for f in claims}

    def test_every_fixture_row_was_read_and_only_the_expected_ones_flagged(self):
        self.assertEqual((self.n_statements, self.n_claims), (9, 5))
        self.assertEqual(set(self.statements), {"D902-Q1", "D904-Q1", "D905-Q2", "D906-Q1"})
        self.assertEqual(set(self.claims), {"X2", "X4", "X5"})

    def test_rule_trail_on_the_fixtures(self):
        """Classes never planted in the committed ledger (19) still fail on the right step."""
        for f in [*self.statements.values(), *self.claims.values()]:
            fails = [s for s in f["trail"] if s["status"] == "fail"]
            self.assertEqual(sorted(s["class"] for s in fails), f["classes"], f["record_id"])
        rule = lambda f, c: next(s["rule"] for s in f["trail"] if s.get("class") == c)  # noqa: E731
        self.assertEqual(rule(self.statements["D906-Q1"], 19), "B1.1")
        self.assertEqual(rule(self.claims["X4"], 19), "A8.2")
        self.assertEqual(rule(self.statements["D905-Q2"], 17), "B4.2")
        self.assertIn("earns $0.00", self.statements["D906-Q1"]["trail"][-1]["text"])

    def test_part_quarter_enrollment_paid_is_class_19(self):
        f = self.statements["D906-Q1"]
        self.assertEqual(f["classes"], [19])
        self.assertEqual((f["earned_cents"], f["delta_cents"]), (0, 88_725))

    def test_late_document_paid_in_full_is_class_19(self):
        f = self.claims["X4"]
        self.assertEqual(f["classes"], [19])
        self.assertEqual((f["earned_cents"], f["delta_cents"]), (3_000, 9_000))

    def test_duplicate_with_a_late_document_stays_a_duplicate(self):
        self.assertEqual(self.claims["X5"]["classes"], [1])

    def test_returns_that_drop_volume_under_a_threshold_earn_nothing(self):
        self.assertNotIn("D901-Q1", self.statements)

    def test_ignored_returns_are_class_14_and_fully_overpaid(self):
        f = self.statements["D902-Q1"]
        self.assertEqual(f["classes"], [14])
        self.assertEqual((f["paid_cents"], f["earned_cents"], f["delta_cents"]), (89_250, 0, 89_250))

    def test_negative_qualifying_volume_paid_zero_is_not_flagged(self):
        self.assertNotIn("D903-Q1", self.statements)

    def test_exact_threshold_paid_at_tier_1_is_underpaid(self):
        f = self.statements["D904-Q1"]
        self.assertEqual(f["classes"], [12])
        self.assertEqual((f["earned_cents"], f["delta_cents"]), (88_725, -88_725))

    def test_prior_quarter_tier_carried_forward_is_class_17(self):
        f = self.statements["D905-Q2"]
        self.assertEqual(f["classes"], [17])
        self.assertEqual((f["earned_cents"], f["delta_cents"]), (88_725, -88_725))

    def test_correct_zero_payment_is_not_flagged(self):
        self.assertNotIn("X1", self.claims)

    def test_spring_boundary_paid_standard_rate_is_class_9_underpaid(self):
        f = self.claims["X2"]
        self.assertEqual(f["classes"], [9])
        self.assertEqual(f["delta_cents"], -6_000)

    def test_rule_based_partial_payment_is_not_flagged(self):
        self.assertNotIn("X3", self.claims)


if __name__ == "__main__":
    unittest.main()
