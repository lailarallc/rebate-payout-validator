# FAILURES

What did not work, and why, so it is not repeated. Newest last.

- **2026-12-11 — A validator abort inside a test fixture ended the whole test run.** A mutation check (return netting removed from `validate.py`) made `ValidatorEdgeCases.setUpClass` hit `SystemExit("unexplained difference ...")`. unittest catches only `Exception` there, so the process exited and every later test was skipped. Fixed in 4b43619: the fixture converts `SystemExit` to `AssertionError`.
- **2026-12-11 — `python -I -m unittest tests.test_pipeline.<Class>` errors with an import failure.** `-I` drops the current directory from `sys.path`, so `tests` is not importable as a package. Use `python -I -m unittest discover -s tests -k <Class>` instead.
