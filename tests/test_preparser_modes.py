r"""Contract tests for the preparser's keyword modes and error surface.

These pin the two real call shapes of the installed preparser:

- ``preparse(cell)`` — whole-cell transform used by ``SagePreparseTransformer``;
- ``preparse(contents, do_time=True, ignore_prompts=False,
  numeric_literals=False)`` — the shape ``sage.repl.preparse.preparse_file``
  uses for ``.sage`` files (``time`` keyword active, no numeric wrapping).

Plain-Python test file: source strings below pass only through the research
``preparse`` under test.

The executed cell namespace binds names to Sage parents, elements, functions
and modules; the element type is therefore ``Any``. Its explicit contents
include the dialect's ``research.RUNTIME`` bindings for generated Set,
ImageSet and ConditionSet names, and the top-level sage package needed by
lowered load directives.
"""

import ast
import contextlib
import inspect
import io
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import sage.repl.load
from sage.all import (
    QQ,
    ZZ,
    Integer,
    PolynomialRing,
    RealNumber,
    Set,
    cputime,
    ellipsis_range,
    factorial,
    matrix,
    walltime,
)

from sageparse import lower
from sageparse.preparser import _native_preparse, _native_preparse_file, preparse, preparse_file, research, set_products

type SessionNamespace = dict[str, Any]

_NAMESPACE: SessionNamespace = {
    **research.RUNTIME,
    "QQ": QQ,
    "ZZ": ZZ,
    "Integer": Integer,
    "PolynomialRing": PolynomialRing,
    "RealNumber": RealNumber,
    "Set": Set,
    "cputime": cputime,
    "ellipsis_range": ellipsis_range,
    "factorial": factorial,
    "matrix": matrix,
    "walltime": walltime,
    "sage": sage,
}


def _execute(python: str) -> SessionNamespace:
    namespace = dict(_NAMESPACE)
    exec(python, namespace)
    return namespace


def test_do_time_executes_statement_and_reports_timings() -> None:
    namespace = dict(_NAMESPACE)
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        exec(preparse("time r = 2^5", do_time=True), namespace)

    assert namespace["r"] == 32
    assert "Time: CPU" in buffer.getvalue() and "Wall:" in buffer.getvalue()


def test_do_time_without_time_keyword_is_plain_execution() -> None:
    namespace = _execute(preparse("r = 2 + 3", do_time=True))

    assert namespace["r"] == 5 and namespace["r"].parent() == ZZ


def test_numeric_literals_disabled_yields_python_ints_but_keeps_caret() -> None:
    python = preparse("r = 2^3 + 1", numeric_literals=False)
    assert ast.dump(ast.parse(python)) == ast.dump(ast.parse("r = 2**3 + 1"))
    namespace = _execute(python)

    assert namespace["r"] == 9


def test_ignore_prompts_strips_sage_prompt() -> None:
    namespace = _execute(preparse("sage: r = 2 + 2", ignore_prompts=True))

    assert namespace["r"] == 4 and namespace["r"].parent() == ZZ


def test_ignore_prompts_strips_doctest_prompt() -> None:
    namespace = _execute(preparse(">>> r = 3 + 2", ignore_prompts=True))

    assert namespace["r"] == 5


def test_doctest_continuation_prefix_is_preserved_and_rest_preparsed() -> None:
    out = preparse("...     x = 2^3")

    assert out.startswith("...")
    remainder = out[3:].lstrip()
    compile(remainder, "<continuation>", "exec")
    namespace = dict(_NAMESPACE)
    exec(remainder, namespace)
    assert namespace["x"] == 8


def test_empty_and_comment_only_cells_pass_through() -> None:
    for cell in ("", "# just a comment", "\n\n"):
        compile(preparse(cell), "<cell>", "exec")


def test_sequential_cells_are_independent() -> None:
    first = _execute(preparse("s = 'first'; r = 2^2"))
    second = _execute(preparse("t = 'second'; r = 3^2"))

    assert first["r"] == 4 and first["s"] == "first"
    assert second["r"] == 9 and second["t"] == "second"


def test_augmented_call_assignment_is_not_calculus_and_stays_invalid() -> None:
    out = preparse("f(x) -= 5")

    assert "symbolic_expression" not in out
    with pytest.raises(SyntaxError):
        compile(out, "<cell>", "exec")


def test_incomplete_generator_declaration_stays_invalid() -> None:
    with pytest.raises(SyntaxError):
        compile(preparse("R.<x> = "), "<cell>", "exec")


def test_generator_declaration_keeps_ellipsis_as_a_name() -> None:
    r"""``L.<a, ..., d>`` expands to the full four-name declaration.

    The preparser owns the expansion; no constructor ever sees an
    ellipsis.  Dropping the slot is worse than refusing it — the
    declaration would still compile and silently name the wrong number
    of generators.
    """
    out = preparse("L.<a, ..., d> = Lattice(4)")

    assert "names=('a', 'b', 'c', 'd',)" in out, out
    assert "_first_ngens(4)" in out, out


def test_generator_declaration_ellipsis_survives_repeated_ranges() -> None:
    r"""Every ``...`` keeps its slot, so the rank check downstream can pass.

    ``catalogue.sage``'s ``LK3`` is the specimen: ``U^3 + E8^2`` has rank 22,
    and the declaration only reaches that count if both ranges survive.
    """
    out = preparse("LK3.<v1, v2, u1, u2, up1, up2, e1, ..., e8, ep1, ..., ep8> = (U^3).direct_sum(E8^2)")

    e_names = ", ".join(f"'e{i}'" for i in range(1, 9))
    ep_names = ", ".join(f"'ep{i}'" for i in range(1, 9))
    assert f"names=('v1', 'v2', 'u1', 'u2', 'up1', 'up2', {e_names}, {ep_names},)" in out, out
    assert "_first_ngens(22)" in out, out


def test_preparse_file_keeps_match_case_integer_patterns() -> None:
    source = (
        "def classify(x):\n"
        "    match x:\n"
        "        case 0:\n"
        "            return 0\n"
        "        case -1:\n"
        "            return -1\n"
        "        case 1 | 2:\n"
        "            return 12\n"
        "        case _:\n"
        "            return x\n"
    )
    transformed = preparse_file(source)

    assert "_sage_const_" not in transformed
    namespace = dict(_NAMESPACE)
    exec(transformed, namespace)
    classify = namespace["classify"]
    assert (classify(0), classify(-1), classify(2), classify(7)) == (0, -1, 12, 7)


def test_preparse_file_time_keyword_is_active() -> None:
    namespace = dict(_NAMESPACE)
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        exec(preparse_file("time r = 3^4"), namespace)

    assert namespace["r"] == 81
    assert "Time: CPU" in buffer.getvalue()


def test_preparse_file_wraps_bare_load_directives(tmp_path: Path) -> None:
    loaded = tmp_path / "loaded.sage"
    loaded.write_text("w = 2^10\n")
    contents = f"before = 2^2\nload {loaded}\nafter = before + w\n"

    namespace = dict(_NAMESPACE)
    exec(preparse_file(contents), namespace)

    assert namespace["w"] == 1024
    assert namespace["after"] == 1028


def test_source_map_translates_verbatim_positions_exactly() -> None:
    result = lower("R.<x, y> = QQ[]\nq = 2^5 + zz\n")

    generated_column = result.python.split("\n")[1].find("zz")
    assert result.source_map.original_position(2, generated_column) == (2, 10)


def test_source_map_points_rebuilt_constructs_at_their_origin() -> None:
    result = lower("v = 1\nR.<x, y> = QQ[]\n")

    assert result.python.split("\n")[1].startswith("R = QQ[")
    assert result.source_map.original_position(2, 20) == (2, 0)


def test_source_map_translates_a_real_syntax_error() -> None:
    result = lower("R.<x> = QQ[]\ndef broken(:\n    pass\n")

    with pytest.raises(SyntaxError) as excinfo:
        compile(result.python, "<cell>", "exec")
    line, column = result.source_map.original_position(excinfo.value.lineno or 0, excinfo.value.offset or 0)
    assert line == 2 and column == 12


def test_source_map_generated_position_round_trips_verbatim_spans() -> None:
    result = lower("R.<x, y> = QQ[]\nq = 2^5 + zz\n")

    line, column = result.source_map.generated_position(2, 10)
    assert result.python.split("\n")[line - 1][column : column + 2] == "zz"
    assert result.source_map.original_position(line, column) == (2, 10)


def test_source_map_generated_position_anchors_rebuilt_constructs() -> None:
    result = lower("v = 1\nR.<x, y> = QQ[]\n")

    assert result.source_map.generated_position(2, 8) == (2, 0)


def test_source_map_distinguishes_generated_from_verbatim_text() -> None:
    result = lower("R.<x, y> = QQ[]\nq = zz\n")

    assert not result.source_map.exact_at_generated(1, 5)
    generated_column = result.python.split("\n")[1].find("zz")
    assert result.source_map.exact_at_generated(2, generated_column)


def test_lint_sensitive_constructs_lower_to_ordinary_python() -> None:
    """Lower constructs formerly requiring Sage LSP's pycodestyle suppressions to ordinary Python."""
    for source in (
        "R.<x, y> = QQ[]",
        "R.< x , y > = QQ[]",
        "b = 123 ^^ 123",
        "w = 5r + 2.5R + 0xEAr",
    ):
        ast.parse(preparse(source))


def test_sage_34678_match_case_repro_executes() -> None:
    """Upstream patterns became Integer(1) calls, a TypeError at runtime."""
    namespace = dict(_NAMESPACE)
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        exec(
            preparse("x = 2\nmatch x:\n    case 1: print('hello')\n    case 2: print('world')\n"),
            namespace,
        )
    assert buffer.getvalue() == "world\n"


def test_sage_19088_multiline_generator_with_trailing_statement() -> None:
    """The upstream regex rewrite broke multiline constructors with trailing statements."""
    namespace = dict(_NAMESPACE)
    exec(
        preparse("A.<n> = PolynomialRing(QQ,\n                       sparse=False); B = 'n^2 * log(n)^QQ'\n"),
        namespace,
    )
    assert namespace["A"].gen() == namespace["n"]
    assert namespace["B"] == "n^2 * log(n)^QQ"


def test_sage_33942_multiline_fstring_literal_lines_untouched() -> None:
    """The upstream preparser rewrote literal lines inside multiline f-strings."""
    namespace = dict(_NAMESPACE)
    exec(
        preparse('value = f"""\na: {1:0.2f}\na: 2\na: 3\n"""'),
        namespace,
    )
    assert namespace["value"] == "\na: 1.00\na: 2\na: 3\n"


def test_factorial_feature_executes() -> None:
    namespace = dict(_NAMESPACE)
    exec(preparse("a = 5!\nb = 3!=3\n"), namespace)
    assert namespace["a"] == 120
    assert namespace["b"] is False


def test_matrix_literal_feature_executes() -> None:
    namespace = dict(_NAMESPACE)
    exec(preparse("m = [1, 2; 3, 4]\nd = m.det()\n"), namespace)
    assert namespace["m"] == matrix([[1, 2], [3, 4]])
    assert namespace["d"] == -2


def test_version_literal_feature_executes() -> None:
    namespace = dict(_NAMESPACE)
    exec(preparse("newer = 4.10.0 > 4.1.1\nw = 1.2\n"), namespace)
    assert namespace["newer"] is True
    assert namespace["w"] == RealNumber("1.2")


def test_generator_ellipsis_expands_at_preparse() -> None:
    """Expand endpoints textually; never drop a slot or leave an Ellipsis for constructors."""
    a_names = ", ".join(f"'a{i}'" for i in range(1, 9))
    a_targets = ", ".join(f"a{i}" for i in range(1, 9))
    assert preparse("L.<a1,...,a8> = IntegralLattice('E8')") == (f"L = IntegralLattice('E8', names=({a_names},)); ({a_targets},) = L._first_ngens(8)")
    out = preparse("M.<v1,v2,e1,...,e8,ep1,...,ep8> = X(22)")
    e_names = ", ".join(f"'e{i}'" for i in range(1, 9))
    ep_names = ", ".join(f"'ep{i}'" for i in range(1, 9))
    assert f"names=('v1', 'v2', {e_names}, {ep_names},)" in out
    assert "_first_ngens(18)" in out


def test_backslash_operator_surfaces_as_syntax_error() -> None:
    with pytest.raises(SyntaxError):
        compile(preparse("A \\ B"), "<cell>", "exec")


def test_unbalanced_bracket_surfaces_as_syntax_error() -> None:
    with pytest.raises(SyntaxError):
        compile(preparse("r = [1.."), "<cell>", "exec")


def test_sage_cli_preparse_is_the_research_preparser(tmp_path: Path) -> None:
    r"""``sage-preparse`` compiles with this preparser, not Sage's own.

    The installed preparser is activated by the Sage environment's .pth
    file. The standalone file preparser used by QC must lower the same
    source as the interactive preparser.

    Nothing else would notice if that stopped holding: every ``.sage`` file
    would still preparse, into a different language.  The two witnesses below
    are the ones that differ.  ``{1, 2}`` is set-builder notation Sage does
    not have -- its own preparser leaves a Python set literal -- and
    ``case -1:`` is what Sage's own rewrites into ``case -_sage_const_1:``,
    which is not a valid pattern.
    """
    source = tmp_path / "probe.sage"
    source.write_text("def classify(x):\n    match x:\n        case -1:\n            return -1\n        case _:\n            return x\nS = {1, 2}\n")

    subprocess.run(
        [str(Path(sys.executable).with_name("sage-preparse")), source.name],
        cwd=tmp_path,
        check=True,
        capture_output=True,
    )
    generated = (tmp_path / "probe.sage.py").read_text()

    assert "Set([Integer(1), Integer(2)])" in generated, "brace notation is this preparser's; Sage's own leaves a set literal"
    assert "case -1:" in generated and "_sage_const_" not in generated, "Sage's own preparser rewrites integer patterns into invalid syntax"
    ast.parse(generated)


def test_installed_preparser_uses_the_real_sage_calling_convention() -> None:
    from sage.repl import preparse as installed

    assert inspect.signature(installed.preparse) == inspect.signature(_native_preparse)
    assert inspect.signature(installed.preparse_file) == inspect.signature(_native_preparse_file)
    assert installed.preparse is preparse
    assert installed.preparse_file is preparse_file
    assert ast.dump(ast.parse(installed.preparse("sage: 2^3", False, False, True, False))) == ast.dump(ast.parse("2**3"))
    assert installed.preparse(line="2^3", numeric_literals=False) == "2**3"
    assert _execute(installed.preparse_file("r = 2^3", {}, False))["r"] == 8
    with pytest.raises(TypeError):
        installed.preparse("2", unknown_mode=True)
    with pytest.raises(TypeError):
        installed.preparse_file("2", {}, False, False)


@pytest.fixture
def restore_product_level() -> Iterator[Callable[..., int | None]]:
    from sage.repl import preparse as installed

    previous = installed.implicit_multiplication()
    yield installed.implicit_multiplication
    installed.implicit_multiplication(previous)


@pytest.mark.parametrize(
    "level, source",
    [(1, "2x"), (1, "2.5x"), (2, "(x+1)y"), (3, "x y"), (5, "(x+1)y"), (10, "f(a)(b)")],
)
def test_native_implicit_multiplication_levels(restore_product_level: Callable[..., int | None], level: int, source: str) -> None:
    from builtins import implicit_multiplication as builtin_implicit_multiplication

    from sage.repl.preparse import implicit_mul

    implicit_multiplication = restore_product_level

    assert builtin_implicit_multiplication is implicit_multiplication
    implicit_multiplication(level)
    assert implicit_multiplication() == level
    expected = implicit_mul(source, level=level)
    actual = preparse(source, numeric_literals=False)
    assert ast.dump(ast.parse(actual)) == ast.dump(ast.parse(expected))


def test_owned_product_modes_and_native_setting_share_session_state(restore_product_level: Callable[..., int | None]) -> None:
    implicit_multiplication = restore_product_level

    implicit_multiplication(False)
    assert implicit_multiplication() == 0
    assert preparse("2x", numeric_literals=False) == "2x"
    implicit_multiplication(True)
    assert implicit_multiplication() == 5
    assert preparse("2x", numeric_literals=False) == "2*x"
    assert set_products("numeric") == "implicit"
    assert implicit_multiplication() == 1
    assert preparse("x y", numeric_literals=False) == "x y"
    assert preparse("(x+1)y", numeric_literals=False) == "(x+1)y"
    assert set_products("parenthesized") == "numeric"
    assert implicit_multiplication() == 2
    assert preparse("x y", numeric_literals=False) == "x y"
    assert preparse("(x+1)y", numeric_literals=False) == "(x+1)*y"
    assert set_products("explicit") == "parenthesized"
    assert implicit_multiplication() == 0


def test_preparse_file_preserves_star_import_index_across_load(tmp_path: Path) -> None:
    loaded = tmp_path / "loaded.sage"
    loaded.write_text("w = 2^3\n")
    contents = f'from math import *\nS = {{pi: "ordinary subscript"}}\nload {loaded}\ny = S[pi]\nR.<x,z> = ZZ[x,z]\n'
    namespace = dict(_NAMESPACE)
    exec(preparse_file(contents), namespace)
    assert namespace["y"] == "ordinary subscript"
    assert namespace["w"] == 8
    assert namespace["R"].gens() == (namespace["x"], namespace["z"])
