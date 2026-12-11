# Sage parser and lowering architecture

Source revision: [`6789be5bcb66eb762cb2f498d45ba7746fb8f665`](https://github.com/dzackgarza/tree-sitter-sage/tree/6789be5bcb66eb762cb2f498d45ba7746fb8f665) · inspected 2026-12-11. This describes the implemented source at that revision.

[Browse diagrams](docs/architecture/README.md) · [Machine-readable model](docs/architecture/model.json) · [Source ownership census](docs/architecture/source-files.csv)

## Implemented boundary

This repository supplies a Tree-sitter language, native-language bindings, and the `sageparse` source-lowering package. Those are distinct public surfaces. Editors can obtain the grammar or call `sageparse.lower` without importing Sage; Sage integration imports the preparser/runtime layer. The source has both import-time `.sage` loading and ahead-of-time `.py` generation. [Grammar composition](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/grammar.js), [Python package build](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/setup.py), [compiler entrypoints](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/__init__.py#L548), [Sage installation](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/preparser/__init__.py#L195).

## Semantic subsystems

| Element | Implemented responsibility | Evidence |
|---|---|---|
| `project.grammar` | Composes statement, pattern and expression rules, precedence, external tokens and parser conflicts into language `sage`. | [composition](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/grammar.js), [rules](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/grammar/expressions.js) |
| `project.features` | Optional grammar additions for implicit multiplication, factorial, matrix literals and version literals. `SAGE_FEATURES=all/core/comma-separated-names` controls composition at grammar generation time. | [selection](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/grammar.js#L19), [implicit products](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/features/implicit_multiplication.js) |
| `project.scanner` | C external scanner owns indentation stacks, string delimiter/interpolation state and Sage juxtaposition tokens; serializes/deserializes scanner state for incremental parsing. Bundled Tree-sitter C headers support the generated parser/scanner. | [scanner](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/scanner.c#L86) |
| `project.tables` | Generated parser C, grammar JSON and node-type JSON encode the compiled grammar. They are checked-in generated source artifacts, distinct from handwritten grammar/scanner logic. | [parser](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/parser.c), [node types](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/node-types.json) |
| `project.bindings` | C, Go, Node, Python, Rust and Swift expose the grammar's native language handle. Python returns a `tree_sitter.Language` capsule; Node loads a native addon; Rust wraps `LanguageFn`; Go uses cgo. Binding build files compile the same parser/scanner. | [Python C API](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/bindings/python/tree_sitter_sage/binding.c), [Node loader](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/bindings/node/index.js), [Rust](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/bindings/rust/lib.rs), [Go](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/bindings/go/binding.go) |
| `project.queries` | Highlight and symbol-tag queries consumed by editors and exported by bindings; optional query attributes resolve to missing/None when the query file is absent. | [highlight query](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/queries/highlights.scm), [tags](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/queries/tags.scm), [Python query loader](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/bindings/python/tree_sitter_sage/__init__.py) |
| `project.compiler` | Parses Sage text, checks identifier-normalization collisions, dispatches syntax-node lowering rules, preserves non-rewritten spans, lowers literals/operators/generator syntax/ellipsis/collections, and supports incremental reuse. `lower_python` returns text; `lower` also returns positions and retained parse state. | [core](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/__init__.py), [entrypoints](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/__init__.py#L548) |
| `project.positions` | `Segment`, `SourceMap`, and `LoweredSource` represent verbatim/generated spans and translate UTF-8 byte offsets/line positions in both directions. Rewritten inner spans map to their source construct's start; exactness supports diagnostic filtering. | [source maps](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/source_map.py) |
| `project.preparser` | Adapts the installed Sage function signatures, handles prompts/time/load/attach protocols, maps implicit-multiplication levels, registers extension/runtime names and replaces Sage REPL/file hooks when imported. | [entrypoint adaptation](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/preparser/__init__.py#L132), [installation](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/preparser/__init__.py#L195) |
| `project.runtime` | Defines the precise Sage objects and corresponding import statements emitted by core lowering: numerical literal constructors, ranges, symbolic functions/variables, factorial and matrices. | [bindings and imports](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/runtime.py) |
| `project.research` | Optional syntax rewrites for Sage sets, set comprehensions/builders and implicit generator declarations; a separate Sage activation module binds `Set`, `ImageSet`, `ConditionSet` and selects implicit products. | [rule table](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/extensions/research.py#L290), [activation](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/preparser/research.py) |
| `project.importer` | Installs a `MetaPathFinder` for `.sage` modules/packages; gives `.py` explicit precedence; lowers in a `SourceFileLoader` and injects runtime names into module state. Python retains import/module/bytecode-cache mechanics. | [`SageFinder`, `SageLoader`](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/preparser/importer.py) |
| `project.ahead` | Lowers `.sage` source/files/trees into `.py`; uses the Python AST to add imports only for referenced runtime names; writes a generated-source header. | [ahead-of-time frontend](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/build.py) |
| `project.tests` | Parser corpus/highlighting inputs, binding-load tests, compiler/position/incremental tests, research notation, import/build and real-Sage preparser checks, plus executable examples. | [compiler tests](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/tests/test_compiler.py), [module tests](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/tests/test_sage_modules.py), [Sage modes](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/tests/test_preparser_modes.py) |
| `project.tooling` | Tree-sitter/npm configuration; setuptools/wheel and CMake/Make/Cargo/Swift packaging; grammar generation and freshness checks; platform binding tests, fuzzing/lint and shared Sage QC; explicit local consumer refresh recipe. | [packaging](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/setup.py), [CMake](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/CMakeLists.txt), [recipes](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/justfile), [CI](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/.github/workflows/ci.yml) |

## Data and execution flows

**Grammar generation and native loading.** `grammar.js` merges core tables and enabled feature rules. Tree-sitter generates the committed parser/JSON artifacts; the external scanner remains handwritten C. Binding build systems compile parser and scanner together. `tree-sitter.json` declares `sage` and `py` file types, highlights/tags, and enabled C/Go/Node/Python/Rust/Swift bindings. The committed WASM blob is a generated distribution asset, excluded from source census while its generation/configuration remains included. [Grammar configuration](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/tree-sitter.json), [Rust build](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/bindings/rust/build.rs), [Python extension build](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/setup.py).

**Sage-free lowering.** `sageparse` constructs a Tree-sitter `Language` and parser using the Python binding. Node handlers build ordinary Python text. Error/missing-node regions pass through unchanged for downstream Python compilation to reject. For incremental calls, the common-prefix/suffix edit updates the retained prior tree; passing `previous` consumes that tree state. `LoweredSource` carries the generated text, map and parse settings. These APIs perform source translation, not evaluation of the generated mathematics. [Parser and traversal](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/__init__.py#L43), [incremental path](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/__init__.py#L564).

**Sage session and module use.** Importing `sageparse.preparser` captures the installed Sage call signatures, installs replacements and exposes the native implicit-multiplication setting. Importing its research module extends the registry. Importing `sageparse.preparser.importer` additionally installs the `.sage` finder. The importer compiles `lower(source).python`, injects `runtime_namespace`, and relies on `SourceFileLoader` for file access and bytecode caching. The ahead-of-time frontend separately calls `lower` and builds a prelude from `runtime_imports`; generated `.py` modules import their runtime dependencies directly. Registry extension and core `lower` arguments are distinct code paths, as shown by those call sites. [Preparser registry](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/preparser/__init__.py#L51), [module lowering](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/preparser/importer.py#L59), [build lowering](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/build.py#L60).

**Research notation.** The extension converts brace forms into Sage set constructors and set-builder lambdas. Implicit `R = ZZ[x,y]` rewriting inspects file-wide binding candidates and declines inference in files with wildcard imports. Its rule table stays independent of Sage objects; the activation module owns the Sage bindings. [Builder lowering](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/extensions/research.py#L78), [binding analysis](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/extensions/research.py#L219).

## State, processes and build ownership

Scanner stacks, parser trees, source maps, extension registries and installed hook/finder objects are process-local state. Python owns imported module state and `__pycache__`; the ahead-of-time frontend writes generated Python files. Compilation/build tools are external processes, not application services. The `refresh-local` recipe explicitly refreshes a Sage container installation, the sibling language-server environment and a JupyterLab WASM asset; these are developer actions defined by the recipe, not automatic compiler runtime behavior. [Scanner lifecycle](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/scanner.c#L544), [import cache boundary](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/src/sageparse/preparser/importer.py), [refresh recipe](https://github.com/dzackgarza/tree-sitter-sage/blob/6789be5bcb66eb762cb2f498d45ba7746fb8f665/justfile).

## Source-tree coverage

The pinned Git tree contains **119 tracked entries**. The [source census](docs/architecture/source-files.csv) assigns **115 implementation, configuration, build, and test files** to model elements; **4 entries** are classified below. Git blob IDs and byte counts identify the inspected snapshot. File classification checks ownership coverage; it does not assert that every line of every file was semantically read.

| Source role | Files |
|---|---:|
| build | 2 |
| configuration | 32 |
| generated | 3 |
| implementation | 36 |
| test | 42 |

| Owning model element | Census files |
|---|---:|
| `project.ahead` | 1 |
| `project.bindings` | 13 |
| `project.compiler` | 2 |
| `project.features` | 4 |
| `project.grammar` | 5 |
| `project.importer` | 1 |
| `project.positions` | 1 |
| `project.preparser` | 1 |
| `project.queries` | 2 |
| `project.research` | 3 |
| `project.runtime` | 1 |
| `project.scanner` | 4 |
| `project.tables` | 3 |
| `project.tests` | 42 |
| `project.tooling` | 32 |

The following counts concern excluded entries within the named prefixes or exact root paths. Implementation files under the same prefix remain in the census. These exclusions do not omit implementation based on a generic filename filter.

| Prefix or exact path | Excluded entries | Classification |
|---|---:|---|
| `AGENTS.md` | 1 | Repository instructions or narrative documentation |
| `LICENSE` | 1 | Non-code assets or stored data; not implementation |
| `README.md` | 1 | Repository instructions or narrative documentation |
| `tree-sitter-sage.wasm` | 1 | Non-code assets or stored data; not implementation |

## Regenerating the standard model exports

The canonical model is [model.c4](docs/architecture/model.c4). [Rendered views](docs/architecture/README.md) and [native model JSON](docs/architecture/model.json) are generated by LikeC4 1.61.1. From the repository root, with Node >=22.23.3:

```sh
npx --yes likec4@1.61.1 validate --max-warnings 0 docs/architecture
npx --yes likec4@1.61.1 export markdown docs/architecture
npx --yes likec4@1.61.1 export json --pretty --skip-layout -o docs/architecture/model.json docs/architecture
```

The model was validated and both exports were regenerated. This documentation change does not execute mathematical workloads or claim runtime test results.
