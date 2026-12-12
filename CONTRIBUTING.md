# Contribution lessons

Each policy records a class of mistake. An identifier does not change after it is
assigned. Add a policy when a defect shows a new class.

The other rules of this repository are in [AGENTS.md](AGENTS.md), [README.md](README.md), the [constitution](.specify/memory/constitution.md).

A policy has a category, a stable identifier, a bad contribution and its good replacement.

## TEST: tests

### TEST001: prove a structural claim on the structure, not through optional tests

Source: commit `75c4c48` and the docstring of `tests/test_sage_free_core.py`.

- Bad: let every test that needs Sage skip itself when Sage is absent, so that a passing run in a
  Sage-free interpreter is taken as proof that the compiler core imports no Sage. The proof holds
  only as a side effect of the tests being optional, and it makes Sage look optional to a Sage
  preparser.
- Good: check the claim where it lives, on the import graph reachable from `sageparse` and
  `sageparse.extensions`, and keep the Sage-requiring tests mandatory.

## PKG: packaging

### PKG001: take a version floor from the code, not from an example

Source: the comment on `requires-python` in `pyproject.toml`.

- Bad: copy `requires-python = ">=3.14"` from the example `pyproject.toml` in ai-review-ci's
  setup help. Nothing in the code or the QC preflight required it, and it excluded every
  prebuilt Sage.
- Good: set the floor that the source and its consumers require; here Sage's own floor,
  `>=3.12`.
