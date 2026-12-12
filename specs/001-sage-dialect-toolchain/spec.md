# Feature Specification: Sage dialect grammar, lowering compiler and preparser

**Feature Branch**: `001-sage-dialect-toolchain`

**Created**: 2026-12-12

**Status**: Baseline (describes the behaviour implemented at `2a18dde`; open decisions are linked
to their issues and not settled here)

**Input**: The product described in `README.md`, `ARCHITECTURE.md` (source revision `6789be5`),
`AGENTS.md`, the corpus under `test/corpus/` and the suites under `tests/`, under the constitution
of this repository. Detailed rules that the README section "Grammar maintenance" already states
are normative and are cited here rather than repeated.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Parse Sage source in an editor or tool (Priority: P1)

An editor, language server or other tool parses Sage source with the Tree-sitter grammar and gets
a tree whose node types name the Sage constructs, with ordinary Python parsed as upstream
tree-sitter-python parses it.

**Why this priority**: Every other surface (lowering, preparser, importer, highlighting) consumes
this tree.

**Independent Test**: `tree-sitter test -i` on the cases of `test/corpus/sage.txt`, plus the
parser CI's parse of the numpy, django, flask and CPython example trees with the listed
exclusions.

**Acceptance Scenarios**:

1. **Given** `R.<x, y> = QQ[]`, **When** it is parsed, **Then** the tree has a
   `sage_generator_assignment` whose right side is a `sage_empty_subscript`.
2. **Given** `f(x, y) = x^2 - y`, **When** it is parsed, **Then** the tree has a
   `sage_symbolic_function_assignment` and `^` is a right-associative power operator.
3. **Given** `[1..5]`, `[1, 3..9]`, `(a..b)` or `[1, .., n]`, **When** parsed, **Then** the
   ellipsis forms are `sage_ellipsis_span` / `sage_ellipsis` nodes, and `1.sqrt()`, `15.10.sqrt()`
   and `2.5r` lex as a literal followed by an attribute call or a raw suffix.
4. **Given** any Python file of the example trees other than the listed exclusions, **When**
   parsed, **Then** the tree has no error node.

### User Story 2 - Lower Sage source to Python without Sage (Priority: P1)

A tool lowers Sage source to ordinary Python with `sageparse.lower`, or `sageparse.lower_python`
when only text is needed, in an interpreter that has no Sage installed, and translates positions
between the Sage source and the generated Python.

**Why this priority**: The Sage-free compiler is the public surface for editors and language
servers, and the source of truth for every frontend below (constitution S4, S5).

**Independent Test**: `tests/test_compiler.py`, `tests/test_line_geometry.py`,
`tests/test_text_lowering.py` and `tests/test_sage_free_core.py`, each run with
`just test-file`.

**Acceptance Scenarios**:

1. **Given** Sage source, **When** `lower(source)` is called, **Then** it returns a
   `LoweredSource` whose `python` is ordinary Python and whose `source_map` translates UTF-8 byte
   offsets and line positions both ways; exact segments map one-to-one and rebuilt segments anchor
   to the start of their source construct.
2. **Given** the result of lowering an earlier revision passed as `previous`, **When** the edited
   source is lowered, **Then** the parse reuses the retained tree, the result is identical to a
   fresh `lower(source)`, and `previous` is consumed. A change of `numbers` or `products` falls
   back to a fresh parse.
3. **Given** `lower_python(source)`, **When** it is called with the same arguments, **Then** it
   returns the same text as `lower(source).python` and allocates no source-map segments.
4. **Given** source with a syntax error, **When** it is lowered, **Then** the error and missing
   regions appear unlowered in the output, and no rule rewrites a subtree that contains an error.
5. **Given** a multi-line construct that lowering collapses, **When** lowered, **Then** the output
   is padded so the construct keeps its line count and the following statement keeps its line.
6. **Given** two source spellings that normalize to one Python identifier in one scope, **When**
   lowered, **Then** `SyntaxError` is raised.
7. **Given** the module graph reachable from `sageparse` and `sageparse.extensions`, **When**
   inspected, **Then** no module in it imports `sage`.

### User Story 3 - Preparse in a Sage session by one import (Priority: P1)

A Sage user imports `sageparse.preparser` and every later cell, `preparse` call, `load` and
`attach` goes through the tree-driven compiler instead of Sage's regular-expression preparser.

**Why this priority**: The repository ships the complete replacement for Sage's preparser, not a
component of one (README "sageparse — the preparser").

**Independent Test**: `tests/test_preparser_modes.py` and
`tests/test_preparser_expression_corpus.py`, run inside Sage with `just test-file`.

**Acceptance Scenarios**:

1. **Given** a Sage session, **When** `import sageparse.preparser` runs, **Then**
   `sage.repl.preparse.preparse` and `preparse_file` are the replacements, and the `time`,
   `sage:`/`>>>`, `...` and `load`/`attach` line protocols are handled.
2. **Given** an authored Sage expression from the expression corpus, **When** it is preparsed and
   executed, **Then** it constructs the expected Sage objects.
3. **Given** `implicit_multiplication(level)` with an integer or Sage's `True`/`False`
   convention, **When** a cell with juxtaposition is preparsed, **Then** the level selects the
   explicit, numeric, parenthesized, implicit or adjacent-parentheses strategy, and with
   multiplication off the juxtaposition reaches CPython as written and fails there.
4. **Given** numeric literal wrapping disabled, **When** a cell is preparsed, **Then** integers
   stay Python `int`s and `^` still lowers to `**`.
5. **Given** a prompt-prefixed or doctest-continuation cell, an empty cell or a comment-only cell,
   **When** preparsed, **Then** the prompt is stripped, the continuation prefix is kept, and empty
   or comment-only cells pass through.

### User Story 4 - Import `.sage` modules and build `.py` artifacts (Priority: P1)

A library author writes modules in `.sage` and imports them like Python modules during
development, and builds `.py` artifacts that do not depend on this compiler for release.

**Why this priority**: Using Sage's own syntax must not disqualify a file from being library
source (README "`.sage` as library source").

**Independent Test**: `tests/test_sage_modules.py`, run inside Sage with `just test-file`.

**Acceptance Scenarios**:

1. **Given** `import sageparse.preparser.importer`, **When** a package with `__init__.sage` and
   `.sage` modules is imported, **Then** it imports like any other package, with Python's module
   identity, relative imports and bytecode caching.
2. **Given** an exception raised in a `.sage` module, **When** the traceback is printed, **Then**
   it names the `.sage` file and the author's line.
3. **Given** a built `.py` beside its `.sage` source, **When** the module is imported, **Then**
   the `.py` wins.
4. **Given** `lower_tree(src, build)`, **When** it runs, **Then** each `.sage` file becomes an
   importable `.py` whose prelude imports only the runtime names its own lowering emitted, and the
   built module imports without `sageparse` installed.
5. **Given** only the compiler imported, **When** modules are imported, **Then** import semantics
   are unchanged.

### User Story 5 - Develop an optional grammar feature in isolation (Priority: P2)

A contributor develops one optional syntax module (implicit multiplication, factorial, matrix
literals, version literals) with only that module composed, then ships the full composition.

**Why this priority**: Optional syntax must not leak into Sage's default surface or into another
feature's corpus (constitution S2).

**Independent Test**: `tests/test_features.py` with `just test-file`, and
`SAGE_FEATURES=<name> tree-sitter generate` followed by the corpus with the absent features
excluded.

**Acceptance Scenarios**:

1. **Given** `SAGE_FEATURES=core`, **When** the parser is generated, **Then** none of the feature
   modules' syntax is recognized and the base corpus passes.
2. **Given** `x != y`, an f-string conversion `{x!r}` or a non-adjacent `!`, **When** parsed with
   the factorial feature, **Then** none is a factorial; `5!` and `n!` are.
3. **Given** implicit multiplication composed, **When** `2 x`, a string juxtaposition, or
   operands separated by a newline are parsed, **Then** only the name-headed operand on the same
   line forms a product.

### User Story 6 - Use research notation (Priority: P2)

A Sage user imports `sageparse.preparser.research` to add set literals, set builders and
self-naming polynomial rings on top of the Sage dialect.

**Why this priority**: Non-standard notation is optional and modular (constitution S10).

**Independent Test**: `tests/test_research_extension.py` and
`tests/test_set_literal_preparser.py` with `just test-file`.

**Acceptance Scenarios**:

1. **Given** the core without the extension, **When** `{1, 2}` is lowered, **Then** it keeps
   Python set semantics; with the extension it becomes a Sage set constructor, and dictionaries
   stay dictionaries.
2. **Given** `R = ZZ[x,y]` in a file that binds neither `x` nor `y` and has no wildcard import,
   **When** lowered with the extension, **Then** the ring names its own generators; if the file
   binds either name, or contains `from module import *`, the subscript stays ordinary indexing.
3. **Given** a bitwise `|` between sets, **When** lowered, **Then** it is not a builder.
4. **Given** incremental lowering with the extension, **When** the result is compared to a fresh
   lowering, **Then** they are equal.

### Edge Cases

- `2^n x0` may parse as `2^(n x0)`; textual lowering gives Python `(2**n)*x0` because CPython
  re-parses the text (README "Grammar maintenance").
- A bare `j` suffix is Python imaginary syntax; raw suffixes are `r`, `R`, `l`, `L`.
- `S.<q> = QQ[[]]`: the empty innermost bracket receives the names; an empty generator span is
  refused at declaration time.
- An ellipsis span with letters (`a..e`) expands over code points; an empty span is refused where
  Sage returns nothing (`tests/test_span_conformance.py`).
- Integers with more digits than CPython's string-conversion limit are lowered without
  converting through `int`.
- The excluded CPython example files exercise PEP 810 lazy imports and unary-plus patterns that
  the grammar does not yet support (README; PR #15).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The grammar recognizes exactly the Sage delta listed in the README and constitution
  S1 on top of unpatched upstream Python syntax; the full upstream corpus passes unchanged.
- **FR-002**: Feature modules are selected by `SAGE_FEATURES` at generation time as constitution
  S2 states; each has its own corpus file; shipped artifacts are the full composition.
- **FR-003**: The committed parser tables match a fresh `tree-sitter generate` of the full
  composition with Tree-sitter 0.26.9 (constitution S3).
- **FR-004**: `lower(source, numbers="wrapped", previous=None, extensions=(),
  products="implicit")` returns `LoweredSource`; `lower_python` with the same arguments except
  `previous` returns the same Python text without source-map allocation. `numbers` is `wrapped`
  or `raw`; `products` is `implicit`, `explicit`, `numeric`, `parenthesized` or `adjacent`.
- **FR-005**: Core lowering maps integers to `Integer(...)`, decimals to `RealNumber('...')`,
  imaginary literals to `ComplexNumber`, raw literals to Python literals, `^` to `**`, `^^` to
  `^`, generator assignments and symbolic function assignments to their Sage constructions,
  ellipsis spans to `ellipsis_range`/`ellipsis_iter`, and optional features to `factorial` and
  `matrix`. Numeric literals inside `case` patterns, and all numeric literals when `numbers` is
  `raw`, stay unwrapped. The names a lowering may emit are `RUNTIME_NAMES`, bound by `sageparse.runtime`. The
  numeric mapping is the subject of open decision O1.
- **FR-006**: The rules of README "Grammar maintenance" for scanner behaviour, juxtaposition,
  factorial adjacency, raw suffixes, generator declarations, braced ellipsis, comment extras and
  the public lowering table are requirements of this specification.
- **FR-007**: Errors pass through as constitution S6 states; positions are preserved as
  constitution S7 states.
- **FR-008**: `sageparse.preparser` installs the replacement and its line protocols on import, and
  exposes `implicit_multiplication(level=None)` and `set_products(strategy)` as constitution S8
  states.
- **FR-009**: `sageparse.preparser.importer` and `sageparse.build` behave as constitution S9
  states.
- **FR-010**: Extensions are rule tables under `sageparse.extensions` activated by modules under
  `sageparse.preparser`, as constitution S10 states.
- **FR-011**: Bindings for C, Go, Node, Python, Rust and Swift expose the language handle and the
  highlight and tag queries. The Swift binding tests are disabled while the macOS runner's Xcode
  26.6 module-map failure persists (README).

### Key Entities

- **Parse tree**: the Tree-sitter tree of the composed grammar.
- **Lowering rule**: a function from a node and a `Context` to replacement text or `None`, looked
  up by node type in the extension tables, then the core table.
- **LoweredSource**: generated Python, its `SourceMap` of `Segment`s, and the retained tree and
  settings used for incremental reuse.
- **Runtime names**: the Sage objects that core lowering may emit (`RUNTIME_NAMES`), with their
  import statements in `sageparse.runtime`.
- **Extension**: a rule table plus its activation module.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The corpus under `test/corpus/` passes for the full composition, and each feature's
  corpus passes for its reduced build.
- **SC-002**: The parser CI parses every non-excluded file of the four example trees without an
  error node.
- **SC-003**: The tests named in the Independent Test of each P1 story pass in their intended
  environment (constitution E1).
- **SC-004**: No module reachable from `sageparse` or `sageparse.extensions` imports `sage`.

## Assumptions

- Sage's own Python floor, `>=3.12`, is the package floor; Python bindings are tested on 3.14
  (README; `pyproject.toml`).
- `pyproject.toml` still carries upstream metadata (`description = "Python grammar for
  tree-sitter"`, the upstream authors, and a Homepage of `tree-sitter/tree-sitter-sage`, which
  does not exist). This specification does not change packaging metadata.

## Open decisions

- **O1** (#7): exact parents for bare numeric expressions. The issue records the resolution of
  2026-12-11, a fixed exact parent per literal class (ℚ for finite decimals, `AA` for real
  radicals, `QQbar` once `i` appears, the research exact-real parent for named transcendentals),
  but the implementation and `tests/test_sage_modules.py` still require MPFR `RealNumber`. FR-005
  describes the current mapping until #7 lands.
- **O2** (#19): one lowering traversal for mapped and text-only compilation. A compiler-internal
  refactor that must keep every observable result of User Story 2 identical.
