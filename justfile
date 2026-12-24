ai_review_ci_schema_version := "1"
ai_review_ci_profile := "sage"
ai_review_ci_ref := "main"
ai_review_ci_release_channel := "main"
ai_review_ci_workflow_template_version := "1"
ai_review_ci_local_delegation := "global-justfile"
ai_review_ci_default_branch := "main"

[doc("List available recipes.")]
[private]
default:
    @just --list

[doc("Commit-tier QC: committed parser tables must match a fresh generate, then the grammar's corpus/highlight suites, then central Python QC.")]
[private]
test-commit:
    tree-sitter generate
    if ! git diff --quiet -- src/parser.c src/grammar.json src/node-types.json tree-sitter.json; then echo "ERROR: committed parser is stale; run tree-sitter generate (and build --wasm) and commit." >&2; exit 1; fi
    tree-sitter test
    @just -f ~/ai-review-ci/justfiles/sage.just -d . test-commit

[doc("Push-tier QC, then refresh every local installation consuming this grammar.")]
[private]
test-push:
    tree-sitter test
    @just -f ~/ai-review-ci/justfiles/sage.just -d . test-push
    @just refresh-local

[doc("Run CI acceptance QC through the central implementation.")]
[private]
test-ci:
    @just -f ~/ai-review-ci/justfiles/sage.just -d . test-ci

[doc("Run the scheduled whole-tree audit through the central implementation.")]
[private]
ambient:
    @just -f ~/ai-review-ci/justfiles/sage.just -d . ambient

[doc("Install and verify the checkout's preparser inside the QC job's Sage image. The checks-static part has no Sage.")]
[private]
ci-provision-sage:
    #!/usr/bin/env bash
    set -euo pipefail
    if [[ "${QC_PART:-all}" == checks-static ]]; then exit 0; fi
    : "${SAGE_BIN:?The shared Sage job image must provide SAGE_BIN}"
    sage_python="$("$SAGE_BIN" -c 'import sys; print(sys.executable)')"
    "$sage_python" -c 'import sage.all; from sage.features.singular import Singular; Singular().require()'
    uv pip install --python "$sage_python" --editable . pytest coverage
    site_packages="$("$sage_python" -c 'import site; print(site.getsitepackages()[0])')"
    printf 'import sageparse.preparser\n' > "$site_packages/sageparse-preparser.pth"
    "$sage_python" -c 'from pathlib import Path; import sage.repl.preparse as upstream; import sageparse.preparser as installed; assert Path(installed.__file__).resolve().is_relative_to(Path.cwd()); assert upstream.preparse is installed.preparse; assert upstream.preparse_file is installed.preparse_file'

[doc("Refresh the live consumers.")]
[private]
refresh-local:
    docker --context rootless exec --workdir /repos/tree-sitter-sage sage-research uv pip install --python /sage/.venv/bin/python --quiet --force-reinstall --no-deps --editable .
    uv pip install -p ~/gitclones/sage-lsp-server/.venv --quiet --force-reinstall --no-deps -e .
    cp tree-sitter-sage.wasm ~/research/subrepos/jupyterlab-sage-syntax/static/static/tree-sitter-sage.wasm

[doc("Run one Sage test file or an exact case in that file.")]
test-file file case="":
    @just -f ~/ai-review-ci/justfiles/sage.just -d . test-file {{quote(file)}} {{quote(case)}}
