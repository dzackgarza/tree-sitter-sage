# tree-sitter-sage Constitution

This repository supplies the Sage (SageMath) grammar for Tree-sitter, its native-language bindings,
and `sageparse`, a tree-driven replacement for Sage's regular-expression preparser. This document
is the permanent authority of the repository. The README, `AGENTS.md`, `ARCHITECTURE.md` and the
documents under `docs/` describe the product and the review standard and point here for rules.
Where one of them disagrees with an article, the article holds and the document is corrected.

The shared policy in [dzackgarza/ai `AGENTS.global.md`](https://github.com/dzackgarza/ai/blob/main/AGENTS.global.md)
and the [constitution defaults of the shared Spec Kit runbook](https://github.com/dzackgarza/ai/blob/main/spec-kit/workflows/README.md#constitution-defaults)
apply here and are not repeated. The engineering defaults below state only how they bind in this
repository.

Sources cited by identifier:

| ID | Source |
| --- | --- |
| [RM] | `README.md` on `main` |
| [GM] | `README.md` section "Grammar maintenance" on `main` |
| [AR] | `ARCHITECTURE.md` on `main` (source revision `6789be5`) |
| [JF] | `justfile` on `main` |
| [L14] | issue #14, repository ledger (ordered work) |
| [I7] | issue #7, exact parents for bare numeric expressions |
| [I19] | issue #19, one lowering traversal for mapped and text-only compilation |

## Core Principles

### S1. The grammar is Python plus exactly the Sage delta

The grammar is a dialect fork of tree-sitter-python. It adds the Sage syntax delta listed in [RM]
(generator assignments, symbolic function assignments, generator access `R.0`, ellipsis spans,
raw literals, the empty subscript `QQ[]`, `^` as right-associative exponentiation and `^^`/`^^=`
as xor, attribute calls on numeric literals, and the external `float` token) and nothing else.
Ordinary Python syntax is inherited from upstream and kept unpatched: a general Python fix belongs
in tree-sitter-python and arrives here by merging upstream. The full upstream corpus passes
unchanged ([RM]). Numeric syntax that is valid Python but means something else in Sage is handled
by the compiler, not the grammar ([GM]).

### S2. Optional syntax is a self-contained feature module

The base grammar is Sage's default preparser surface. Syntax that is optional in Sage itself
(implicit multiplication, postfix factorial, matrix literals, version literals) lives in a module
under `features/`, each a self-contained set of rules and choice-rule extensions with its own
corpus file `test/corpus/<feature>.txt` ([RM] "Feature modules"; [AR] `project.features`).
`SAGE_FEATURES` selects modules at generation time: unset or `all` selects every module, `core`
selects none, and a comma-separated list selects the named modules ([GM]). Every module can be
generated and corpus-tested alone. The shipped artifacts (`src/`, bindings, WASM) are always the
full composition ([RM]).

### S3. Generated parser artifacts are committed and fresh

`src/parser.c`, `src/grammar.json`, `src/node-types.json` and `tree-sitter.json` are checked-in
generated source. They match a fresh `tree-sitter generate` of the full composition at every
commit; the commit gate refuses a stale parser ([JF] `test-commit`). The external scanner
`src/scanner.c` is handwritten and owns indentation, string state and the zero-width
juxtaposition token ([AR] `project.scanner`; [GM]). Parser CI pins Tree-sitter 0.26.9 to match the
committed generated output ([GM]). The committed WASM blob is a generated distribution asset built
from the same composition ([AR] "Grammar generation and native loading").

### S4. Three layers, three dependencies

The grammar recognizes; `sageparse` lowers with no Sage import at all; `sageparse.preparser` is
the only part that touches a Sage session ([RM] "`.sage` as library source"). No module reachable
from `sageparse` or `sageparse.extensions` imports `sage`; only `sageparse.runtime` and
`sageparse.preparser` may ([AR]; `tests/test_sage_free_core.py`). Editors and language servers use
the lowering layer without a Sage installation. The claim is checked on the import graph, and the
Sage-requiring tests stay mandatory rather than skipping themselves (CONTRIBUTING `TEST001`).

### S5. Lowering is textual, node-driven, and decides only what source text decides

Lowering dispatches on parse-tree node types and emits ordinary Python text that CPython parses
and compiles ([RM] "sageparse — the preparser"; [AR] "Sage-free lowering"). A rule decides only
what it can decide from source text alone: `^` lowers to `**`, and what `R**n` then means is the
parent's `__pow__`; CPython re-parses the text and supplies the grouping, so the compiler never
reassociates around implicit products by hand ([RM]). The compiler never imports a module to
learn its exports: a file with a wildcard import keeps ordinary indexing throughout, and implicit
generator declarations are recognized only when the file's binding scan finds neither generator
bound ([RM]). Semantics-only notation (no new syntax) ships as a compiler extension rule table,
never as grammar ([RM] "Feature modules").

### S6. Errors reach CPython as the author wrote them

Error and missing-node regions pass through unlowered so that CPython diagnoses the author's
syntax ([AR] "Sage-free lowering"). Disallowed juxtaposition is left verbatim, so Python reports
the author's text instead of generated `Integer(2)x`; with implicit multiplication off, a
juxtaposition reaches CPython as written and fails there ([RM]; [GM]). A rule never fires over a
subtree that contains an error (commit `ca2ae04`). Empty generator spans are refused at declaration
time because they would produce an invalid empty assignment ([GM]).

### S7. Positions are preserved

Lowering preserves line geometry: multi-line constructs keep their line count, and a statement
after a collapsing construct keeps its line, so a traceback names the `.sage` file and the
author's line ([RM]; `tests/test_line_geometry.py`). `LoweredSource` carries a `SourceMap` whose
exact segments map one-to-one and whose rebuilt segments anchor to the start of their source
construct, translating UTF-8 byte offsets and line positions in both directions ([AR]
`project.positions`). Comment extras are never spliced into single-line rewrites ([GM]).

### S8. The preparser is a complete replacement installed by one import

Importing `sageparse.preparser` installs `preparse`, `preparse_file`, and the `time`,
`sage:`/`>>>`, `...` and `load`/`attach` line protocols over `sage.repl.preparse` and
`sage.repl.interpreter`, with no other code ([RM]). It adapts to the installed Sage function
signatures ([AR] `project.preparser`). Implicit multiplication uses Sage's native session setting
`implicit_multiplication(level=None)`; owned callers select a named strategy with
`sageparse.preparser.set_products`, which returns the previous strategy ([RM]). The live preparser
uses the text-only lowering path, which allocates no source map ([I19]).

### S9. `.sage` files are library source

The importer installed by `sageparse.preparser.importer` overrides only `source_to_code`; Python
keeps `ModuleSpec`, `sys.modules`, packages via `__init__.sage`, relative imports, cycles,
`reload` and `__pycache__`, and a `.py` module takes precedence over a `.sage` source of the same
name ([RM]; [AR] `project.importer`). The ahead-of-time frontend `sageparse.build.lower_tree`
writes `.py` artifacts that import only the runtime names their own lowering emitted, so a built
module depends on the Sage libraries it uses and not on this compiler, the preparser or the REPL
layer ([RM]; [AR] `project.ahead`). Neither frontend provides `sage.all` ([RM]).

### S10. Non-standard notation is an optional extension

Each extension is one rule table under `sageparse.extensions` plus the module under
`sageparse.preparser` that registers it into a live session ([RM]). The rule table stays
Sage-free; the activation module owns the Sage bindings ([AR] "Research notation").
`sageparse.extensions.research` is the catch-all for notation migrated out of research use ([RM]).
The public lowering table maps node types to functions returning replacement text or `None`; an
extension may replace a core lowering wholesale; runtime names emitted by core lowerings are
treated as defined by resolution-based tools ([GM]).

## Engineering defaults particular to this repository

### E1. Test tiers

The focused loop is specified in `specs/000-feedback-loop/spec.md`, the only specification that
states timing. Tier 1 is the required core behavioural acceptance: the tests named as the
Independent Test of each P1 user story in `specs/001-sage-dialect-toolchain/spec.md`. Every other
test in `test/corpus/` and `tests/` is a higher tier. The parsing of the numpy, django, flask and
CPython example trees in CI is a corpus scan and never runs in the focused loop.

### E2. Environment

Python tests run inside Sage in the shared math container `ghcr.io/dzackgarza/sage:develop`
(`AGENTS.md`). CI provisions the checkout into the job's Sage image with
`just ci-provision-sage` ([JF]). Grammar work needs the Tree-sitter CLI at the pinned version of
S3.

### E3. Consumers are refreshed explicitly

`just refresh-local` reinstalls the checkout into the `sage-research` container and the sibling
`sage-lsp-server` environment and copies the WASM asset into `jupyterlab-sage-syntax`. These are
developer actions defined by the recipe, not runtime behaviour of the compiler ([AR] "State,
processes and build ownership").

## Roles

- Zack Garza owns the product, the grammar's scope, and the numeric semantics decided in [I7].
- Agents implement under this constitution and the specifications under `specs/`, and do not
  change syntax or mathematical output except through a specification or an issue that decides it.

## Work order

[L14] orders the work. Open decisions recorded in issues are not settled by specifications here;
a specification links them as open.

## Governance

This constitution is amended by a commit that states the change and its source. Versions follow
semantic versioning: a removed or redefined principle is a major change, a new principle or a
materially expanded rule is a minor change, a clarification is a patch.

**Version**: 1.0.0 | **Ratified**: 2026-12-12 | **Last Amended**: 2026-12-12
