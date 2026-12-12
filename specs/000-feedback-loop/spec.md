# Feature Specification: Feedback loop for work on tree-sitter-sage

**Feature Branch**: `000-feedback-loop`

**Created**: 2026-12-12

**Status**: Baseline (describes the loop implemented at `2a18dde` and the shared Sage profile of
`dzackgarza/ai-review-ci` at `19ecd59`; requirements marked "Current state: not met" are not yet
implemented)

**Input**: Constitution E1 and the global constitution default "Feedback-loop specification":
one specification per Spec Kit setup states what the focused loop runs, its process bound, how
each run records its timing, and the triage of a loop that gets slow. This is the only
specification in this repository that states timing.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Run one Python test file or one case (Priority: P1)

A contributor changes `sageparse` (compiler, extensions, preparser, importer or build frontend)
and runs only the test file, or the single case, that covers the change.

**Why this priority**: Every change to the lowering and Sage-integration layers is checked this
way before a commit. Full suites run in CI.

**Independent Test**: In a prepared checkout, `just test-file tests/test_compiler.py
test_error_regions_pass_through_unlowered` runs that one case inside Sage and exits with the
case's pytest status.

**Acceptance Scenarios**:

1. **Given** a prepared checkout, **When** the contributor runs `just test-file <file>` with
   `<file>` a `.py` or `.sage` file under the repository, **Then** pytest runs that file inside
   the Sage interpreter through the shared Sage profile with the plugins `qc_sage_session`,
   `qc_xfail_issues` and `qc_test_history`, and reports the 20 slowest durations.
2. **Given** a case name, **When** the contributor runs `just test-file <file> <case>`, **Then**
   only `<file>::<case>` runs.
3. **Given** a path outside the repository, a `.sage.py` preparse product, or any other
   extension, **When** the contributor runs `just test-file`, **Then** the recipe exits with
   status 2 and runs nothing.
4. **Given** a run that has not finished 60 seconds after it started, **When** the bound expires,
   **Then** the run is interrupted and killed 5 seconds later. The 60 seconds include any wait for
   the machine-wide heavy-gate slot that the Sage pytest runner acquires before starting.

### User Story 2 - Run one grammar corpus case (Priority: P1)

A contributor changes the grammar, a feature module, the scanner or a query, regenerates the
parser once, and runs only the corpus case or corpus file that covers the change.

**Why this priority**: Grammar changes are checked against the corpus before a commit, and the
commit gate refuses a parser that does not match a fresh generation (constitution S3).

**Independent Test**: After `tree-sitter generate`, `tree-sitter test -i '<case name>'` runs the
named corpus case from `test/corpus/` and exits non-zero if its tree differs.

**Acceptance Scenarios**:

1. **Given** a grammar change, **When** the contributor runs `tree-sitter generate`, **Then**
   the parser tables are prepared once; this is preparation, not part of the focused run.
2. **Given** a prepared parser, **When** the contributor runs the focused corpus command for one
   case or one corpus file, **Then** only that case or file runs.
3. **Given** a reduced build `SAGE_FEATURES=<names> tree-sitter generate`, **When** the
   contributor runs the corpus, **Then** the absent features' cases are excluded with
   `tree-sitter test -e '<feature name>'` (README "Feature modules").
4. **Given** a focused corpus run, **When** it exceeds 60 seconds, **Then** it is killed and the
   run is recorded. *Current state: not met.* No recipe wraps the corpus command, so it has no
   process bound and writes no timing record.

### User Story 3 - Read the timing of earlier runs (Priority: P1)

A contributor who suspects that a test or the loop got slower compares the recorded durations of
that test across commits.

**Why this priority**: A slow loop is found from the records, not from a hunch (global default
"Timing history").

**Independent Test**: After two focused Python runs of the same file at different commits, the
shared reader `just -f ~/ai-review-ci/justfiles/sage.just -d . sage-pytest-history <substring>`
lists the per-test durations of both runs, labelled by commit.

**Acceptance Scenarios**:

1. **Given** any run through `just test-file` or the shared Sage pytest recipes, **When** the run
   ends, **Then** a new JSONL file `<UTC start>-<commit>.jsonl` exists under
   `.ai-review-ci/sage/pytest-history/` holding the commit, whether the work tree was dirty, the
   pytest arguments, the exit status, and the outcome and setup + call + teardown duration of
   every test. Earlier files are never overwritten.
2. **Given** a CI run of the shared workflows, **When** its tests have run, **Then** the same
   records are published as a GitHub Actions artifact named
   `RUN_ID-RUN_ATTEMPT-TIER-sage-sage-pytest-history`, with a requested retention of 90 days.
3. **Given** a pre-commit or pre-push hook run, **When** it ends, **Then** one JSON line with the
   hook name, start time, duration in milliseconds, exit code and work tree is appended to
   `<git-common-dir>/ai-review-ci/timing/hooks.jsonl`.
4. **Given** a `tree-sitter generate`, a corpus run or a binding build, **When** it ends, **Then**
   its duration is recorded with its revision. *Current state: not met.* None of these steps is
   recorded by any recorder.

### User Story 4 - Triage a slow loop (Priority: P2)

A contributor whose focused run approaches or hits the 60-second bound, or whose commit hook
gets slow, measures before changing anything.

**Independent Test**: The triage table described in FR-008 exists in the owning issue before any
optimization commit for a slow loop.

**Acceptance Scenarios**:

1. **Given** a focused run that was killed at the bound, **When** the contributor investigates,
   **Then** the recorded durations are read first, the cost of starting Sage and of importing
   `sageparse.preparser` is measured separately from the test bodies, and the triage table is
   filled before a remedy is chosen.

### Edge Cases

- A focused run that waits for the heavy-gate slot held by another repository's gate can be
  killed by the 60-second bound without having started pytest. The record then holds no test
  entries; the run is a wait, not a slow test.
- `tests/test_sage_free_core.py` checks an import graph and needs no Sage objects, but it runs
  through the same Sage-profile recipe as every other test file.
- The CI parse of the numpy, django, flask and CPython example trees is a corpus scan. It runs in
  the parser CI workflow only.
- `just refresh-local` reinstalls the checkout into consumers (constitution E3). It is not part of
  any focused run.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The focused loop for Python tests is `just test-file <file> [case]`, delegated to
  the `test-file` recipe of the shared Sage profile. It accepts exactly one existing `.py` or
  `.sage` file inside the repository and an optional case name.
- **FR-002**: The process bound of the focused Python loop is 60 seconds, enforced by
  `timeout --kill-after=5s 60s`. The bound includes the heavy-gate slot wait and Sage startup.
- **FR-003**: The focused loop for grammar work is one corpus case or one corpus file run after
  an explicit `tree-sitter generate`, with the same 60-second bound and a timing record.
  *Current state: not met.* The repository has no recipe for it; contributors run the
  Tree-sitter CLI directly.
- **FR-004**: Builds, installs, parser generation, full suites and corpus scans stay out of the
  focused loops and out of the commit and push hooks (global default "Feedback cadence").
  *Current state: not met.* The repository's `test-commit` recipe runs `tree-sitter generate`
  (a build) and the full `tree-sitter test` corpus before the shared staged-blob parse, and its
  `test-push` recipe runs the full corpus and then `just refresh-local`, which reinstalls the
  checkout into the `sage-research` container and the `sage-lsp-server` environment and copies
  the WASM asset. The stale-parser check of constitution S3 needs a generation; keeping it while
  meeting this requirement is a decision for the owning issue.
- **FR-005**: Every pytest run through the shared Sage recipes records its timing with
  `qc_test_history` as described in User Story 3. The repository adds no second recorder for
  pytest.
- **FR-006**: Records written locally stay in the ignored `.ai-review-ci/sage/pytest-history/`
  directory of the checkout that ran them, and hook records in
  `<git-common-dir>/ai-review-ci/timing/hooks.jsonl`; CI records are GitHub Actions artifacts. The
  global constitution default says timing records ship with the repository, and central QC keeps
  them out of Git. Until dzackgarza/ai#84 decides the rule, this repository follows central QC and
  commits no timing records.
- **FR-007**: Parser generation, corpus runs and binding builds record their duration with the
  revision they ran on (global default "Timing history"). *Current state: not met* (User Story 2,
  scenario 4; User Story 3, scenario 4).
- **FR-008**: A slow loop is triaged with a table kept in the owning issue before any
  optimization: operation, cost per call, multiplicative factors, aggregate cost, priority,
  proposed remedy, remaining measured cost (global default "Timing triage").

### Key Entities

- **Focused run**: one `just test-file` invocation, or one corpus case or file run.
- **Timing record**: one JSONL file per pytest run, written by `qc_test_history`; one JSON line
  per hook run in `hooks.jsonl`.
- **Heavy-gate slot**: the machine-wide advisory lock that serializes heavy QC gates across
  repositories (`ai-review-ci/tool-artifacts/scripts/heavy-gate-lock.sh`).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every test file in `tests/` can be selected by `just test-file` without any other
  command.
- **SC-002**: Every focused Python run leaves one new timing record whose test entries name the
  commit and dirty state of the tree it ran on.
- **SC-003**: Every corpus case in `test/corpus/` can be selected alone by one command.
- **SC-004**: No number in this specification other than the 60-second bound, the 5-second kill
  grace and the 90-day artifact retention, each taken from the shared Sage profile.

## Assumptions

- The checkout has been prepared (installed into Sage's Python, as `just ci-provision-sage` does
  in CI) and the shared `ai-review-ci` checkout is at `~/ai-review-ci`, as the justfile's
  delegation lines require.
- Python tests run in the shared math container `ghcr.io/dzackgarza/sage:develop` (constitution
  E2).
