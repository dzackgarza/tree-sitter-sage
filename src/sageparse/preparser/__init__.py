r"""The Sage preparser, complete and installed by import.

``sageparse`` recognizes and lowers; this module is the replacement
itself — the entrypoints Sage calls, the frontend text protocols that
surround them, and the installation over Sage's own hooks.  Importing
the module installs it, so a session needs one line and no ceremony::

    import sageparse.preparser            # the Sage dialect
    import sageparse.preparser.research   # the same, plus research notation

``time``, ``sage:``/``>>>`` prompts, ``...`` continuations, and
``load``/``attach`` are line protocols, not language: they are handled
here as text, around the compiler.  Sage's ``_sage_const_`` hoisting was
a loop optimization rather than parsing, so inline wrapping replaces it.

Extensions in :mod:`sageparse.extensions` register their rule tables
with :func:`register_extension`; every later ``preparse`` applies them.
Only this package imports Sage — the core and the rule tables stay
importable in any Python environment.
"""

from __future__ import annotations

import builtins
import re
from collections.abc import Callable, Mapping
from functools import wraps
from inspect import BoundArguments, signature
from typing import Literal

from sage.repl import interpreter as sage_interpreter
from sage.repl import preparse as sage_preparse
from sage.repl.load import load_wrap

from sageparse import LoweringRule, Numbers, Products, lower_python
from sageparse.runtime import IMPORTS as _CORE_IMPORTS
from sageparse.runtime import NAMESPACE as _CORE_NAMESPACE

_native_preparse = sage_preparse.preparse
_native_preparse_file = sage_preparse.preparse_file

_TIME_STATEMENT = re.compile(r"^(\s*)time +(\S[^\n]*)$", re.MULTILINE)
_LOAD_ATTACH = re.compile(r"^(\s*)(load|attach) ([^(].*)$", re.MULTILINE)


_extensions: list[Mapping[str, LoweringRule]] = []
_runtime: dict[str, object] = dict(_CORE_NAMESPACE)
_imports: dict[str, str] = dict(_CORE_IMPORTS)


def register_extension(
    rules: Mapping[str, LoweringRule],
    runtime: Mapping[str, object] | None = None,
    imports: Mapping[str, str] | None = None,
) -> None:
    r"""Add a lowering rule table to every later ``preparse``.

    ``runtime`` maps each name the table's lowerings emit to the object
    that name must resolve to; an imported ``.sage`` module gets that
    mapping as its prelude.  ``imports`` gives the same bindings as
    source lines, which is what a module lowered ahead of time carries
    instead.  Resolution-based tools read the keys from
    :func:`runtime_names`.  Registering the same table twice is a no-op,
    so a module can register at import and be imported repeatedly.
    """
    if rules in _extensions:
        return
    _extensions.append(rules)
    if runtime is not None:
        _runtime.update(runtime)
    if imports is not None:
        _imports.update(imports)


def runtime_namespace() -> dict[str, object]:
    """A fresh prelude for one lowered module: emitted names to objects."""
    return dict(_runtime)


def runtime_imports() -> dict[str, str]:
    """Emitted name to the import statement that binds it, for built modules."""
    return dict(_imports)


def runtime_names() -> tuple[str, ...]:
    """Names the installed dialect emits into generated Python."""
    return tuple(_runtime)


implicit_multiplication = sage_preparse.implicit_multiplication


def _product_mode() -> Products:
    level = implicit_multiplication()
    if level >= 10:
        return "adjacent"
    if level >= 3:
        return "implicit"
    if level >= 2:
        return "parenthesized"
    if level >= 1:
        return "numeric"
    return "explicit"


def set_products(products: Products) -> Products:
    """Select a compiler strategy, returning the previously selected strategy."""
    levels: dict[Products, int] = {"explicit": 0, "numeric": 1, "parenthesized": 2, "implicit": 5, "adjacent": 10}
    previous = _product_mode()
    implicit_multiplication(levels[products])
    return previous


def _strip_prompts(line: str) -> str:
    for prompt in ("sage:", ">>>"):
        if line.startswith(prompt):
            return line[len(prompt) :].lstrip()
    return line


def _wrap_time_statements(source: str) -> str:
    return _TIME_STATEMENT.sub(
        lambda match: (
            f"{match.group(1)}__time__ = cputime(); __wall__ = walltime(); "
            f"{match.group(2)}; "
            'print("Time: CPU {:.2f} s, Wall: {:.2f} s".format(cputime(__time__), walltime(__wall__)))'
        ),
        source,
    )


def _sage_entrypoint[**P](native: Callable[P, str], translate: Callable[[BoundArguments], str]) -> Callable[P, str]:
    """Bind the actual installed Sage ABI before translating its modes.

    The external function owns its argument names, positional/keyword
    calling convention and defaults. Do not maintain a second signature
    or pass its boolean modes through to the compiler.
    """
    native_signature = signature(native)

    @wraps(native, assigned=("__name__", "__qualname__"), updated=())
    def replacement(*args: P.args, **kwargs: P.kwargs) -> str:
        bound = native_signature.bind(*args, **kwargs)
        bound.apply_defaults()
        return translate(bound)

    replacement.__doc__ = translate.__doc__
    return replacement


def _preparse_cell(line: str, *, numbers: Numbers, timing: Literal["expand", "preserve"], prompts: Literal["strip", "preserve"]) -> str:
    if line.lstrip().startswith("..."):
        cut = line.find("...") + 3
        return line[:cut] + _preparse_cell(line[cut:], numbers=numbers, timing=timing, prompts=prompts)
    if prompts == "strip":
        line = _strip_prompts(line)
    if timing == "expand":
        line = _wrap_time_statements(line)
    return lower_python(line, numbers=numbers, products=_product_mode(), extensions=tuple(_extensions))


def _translate_cell(bound: BoundArguments) -> str:
    """Transform a complete Sage cell. The upstream reset flag is accepted but not needed."""
    arguments = bound.arguments
    line = arguments["line"]
    assert isinstance(line, str), "preparse expects a string"
    return _preparse_cell(
        line,
        numbers="wrapped" if arguments["numeric_literals"] else "raw",
        timing="expand" if arguments["do_time"] else "preserve",
        prompts="strip" if arguments["ignore_prompts"] else "preserve",
    )


def _translate_file(bound: BoundArguments) -> str:
    """Preparse a Sage file with timing and load/attach protocols.

    The native globals and numeric_literals arguments are accepted as
    before; inline wrapping replaces the native constant hoisting.
    """
    contents = bound.arguments["contents"]
    assert isinstance(contents, str), "preparse_file expects a string"
    lines: list[str] = []
    start = 0
    for directive in _LOAD_ATTACH.finditer(contents):
        lines += _preparse_cell(contents[start : directive.start()], numbers="wrapped", timing="expand", prompts="preserve").splitlines()
        lines.append(directive.group(1) + load_wrap(directive.group(3), directive.group(2) == "attach"))
        start = directive.end()
    lines += _preparse_cell(contents[start:], numbers="wrapped", timing="expand", prompts="preserve").splitlines()
    return "\n".join(lines)


preparse = _sage_entrypoint(_native_preparse, _translate_cell)
preparse_file = _sage_entrypoint(_native_preparse_file, _translate_file)


def install() -> None:
    r"""Replace Sage's preparser entrypoints with this one.

    Idempotent, and refuses to install over a third party: a session
    that already routes preparsing somewhere else is a state this module
    cannot restore, so it says so rather than overwriting it.
    The legacy bare name is registered in Python's module namespace with
    the native Sage callable.
    """
    vars(builtins)["implicit_multiplication"] = implicit_multiplication
    if sage_preparse.preparse is preparse and sage_interpreter.preparse is preparse and sage_preparse.preparse_file is preparse_file:
        return
    if not (sage_preparse.preparse is _native_preparse and sage_interpreter.preparse is _native_preparse and sage_preparse.preparse_file is _native_preparse_file):
        raise RuntimeError("Sage's preparser entrypoints are not in an installable state")
    sage_preparse.preparse = preparse
    sage_interpreter.preparse = preparse
    sage_preparse.preparse_file = preparse_file


install()
