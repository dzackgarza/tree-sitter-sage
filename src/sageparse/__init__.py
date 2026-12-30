r"""sageparse: Sage's preparser, rebuilt on a real grammar.

Sage preparses with regular expressions over source text.  This package
parses instead — tree-sitter-sage recognizes the construct, a lowering
table rewrites it, and CPython compiles the output as the semantic
authority.  Positions survive the rewrite, so a diagnostic about
generated Python can be reported against the line the author wrote.

This module is the compiler core, and is Sage-free by construction —
importable in any Python environment.  ``lower(source,
numbers="wrapped", previous=None, extensions=(), products="implicit")``
returns :class:`LoweredSource` (ordinary Python plus a
:class:`SourceMap` translating positions in both directions), with
incremental parse reuse via ``previous``. ``lower_python`` returns only
Python text when source-map segments are not needed.

The replacement itself is :mod:`sageparse.preparser`, which installs
over Sage's hooks when imported.  Optional notation lives in
:mod:`sageparse.extensions`, one rule table each, activated by the
matching module under :mod:`sageparse.preparser`.  Importing one of
those is all a Sage session needs.

The split is internal, not a package boundary: the core and the rule
tables carry no Sage import, so editors, linters, and language servers
lower source without a Sage installation, while the package as a whole
is still the complete replacement.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace

import tree_sitter_sage

from sageparse.source_map import LoweredSource as LoweredSource
from sageparse.source_map import Numbers as Numbers
from sageparse.source_map import Products as Products
from sageparse.source_map import Segment as Segment
from sageparse.source_map import SourceMap as SourceMap
from tree_sitter import Language, Node, Parser, Tree

_LANGUAGE = Language(tree_sitter_sage.language())
_PARSER = Parser(_LANGUAGE)

_HUGE_INTEGER_DIGITS = 4300
_RAW_SUFFIX = re.compile(r"[rRlLjJ]+$")

_IDENTIFIER_SCOPES = frozenset({"module", "function_definition", "class_definition", "lambda"})


def _identifier_scope(node: Node) -> Node:
    parent = node.parent
    if parent is not None and parent.type in {"function_definition", "class_definition"}:
        if parent.child_by_field_name("name") == node:
            parent = parent.parent
    while parent is not None and parent.type not in _IDENTIFIER_SCOPES:
        parent = parent.parent
    assert parent is not None, "every identifier belongs to a lexical scope"
    return parent


def _assert_identifier_normalization_is_injective(tree: Tree, source: bytes) -> None:
    r"""Reject two source spellings for one Python identifier in one scope."""
    spellings: dict[tuple[int, str], str] = {}
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        stack.extend(node.children)
        if node.type != "identifier":
            continue
        parent = node.parent
        if parent is not None and parent.type == "attribute":
            if parent.named_children[-1] == node:
                continue
        spelling = source[node.start_byte : node.end_byte].decode("utf-8")
        normalized = unicodedata.normalize("NFKC", spelling)
        key = (_identifier_scope(node).start_byte, normalized)
        previous = spellings.get(key)
        if previous is None:
            spellings[key] = spelling
        elif previous != spelling:
            line = node.start_point[0] + 1
            raise SyntaxError(
                f"identifiers {previous!r} and {spelling!r} both normalize to {normalized!r} in one scope",
                ("<sage>", line, node.start_point[1] + 1, spelling),
            )


@dataclass(frozen=True)
class _Context:
    source: bytes
    rules: Mapping[str, LoweringRule]
    numbers: Numbers = "wrapped"
    products: Products = "implicit"
    in_case_pattern: bool = False

    def text(self, node: Node) -> str:
        return self.source[node.start_byte : node.end_byte].decode("utf-8")


def _segments(node: Node, context: _Context) -> list[Segment]:
    """Lower ``node`` into source-mapped segments.

    Nodes with a lowering rule become one rebuilt segment covering the
    construct; other nodes interleave verbatim gaps with their children's
    segments.  Parse-error regions are never lowered: rules firing on
    recovered fragments can assemble accidentally-compilable garbage, so
    the author's text passes through verbatim and CPython reports the
    real mistake at its real position (sage#38949's failure class).
    """
    if node.is_error or node.is_missing:
        return [
            Segment(
                text=context.text(node),
                original_start=node.start_byte,
                original_end=node.end_byte,
                exact=True,
            )
        ]
    if node.type == "case_pattern" and not context.in_case_pattern:
        context = replace(context, in_case_pattern=True)
    rule = context.rules.get(node.type)
    if rule is not None and not node.has_error:
        lowered = rule(node, context)
        if lowered is not None:
            return [
                Segment(
                    text=lowered,
                    original_start=node.start_byte,
                    original_end=node.end_byte,
                    exact=False,
                )
            ]
    segments: list[Segment] = []
    cursor = node.start_byte
    for child in node.children:
        if cursor < child.start_byte:
            segments.append(
                Segment(
                    text=context.source[cursor : child.start_byte].decode("utf-8"),
                    original_start=cursor,
                    original_end=child.start_byte,
                    exact=True,
                )
            )
        segments.extend(_segments(child, context))
        cursor = child.end_byte
    if cursor < node.end_byte:
        segments.append(
            Segment(
                text=context.source[cursor : node.end_byte].decode("utf-8"),
                original_start=cursor,
                original_end=node.end_byte,
                exact=True,
            )
        )
    if not node.children and node.start_byte == node.end_byte:
        return segments
    if not segments:
        segments.append(
            Segment(
                text=context.text(node),
                original_start=node.start_byte,
                original_end=node.end_byte,
                exact=True,
            )
        )
    return segments


def _lower(node: Node, context: _Context) -> str:
    if node.is_error or node.is_missing:
        return context.text(node)
    if node.type == "case_pattern" and not context.in_case_pattern:
        context = replace(context, in_case_pattern=True)
    rule = context.rules.get(node.type)
    if rule is not None and not node.has_error:
        lowered = rule(node, context)
        if lowered is not None:
            return lowered
    return _splice(node, context)


def _splice(node: Node, context: _Context) -> str:
    pieces = []
    cursor = node.start_byte
    for child in node.children:
        pieces.append(context.source[cursor : child.start_byte].decode("utf-8"))
        pieces.append(_lower(child, context))
        cursor = child.end_byte
    pieces.append(context.source[cursor : node.end_byte].decode("utf-8"))
    return "".join(pieces)


def _gap(left: Node, right: Node, context: _Context) -> str:
    return context.source[left.end_byte : right.start_byte].decode("utf-8")


def _integer_stem(text: str) -> str:
    stripped = text.lstrip("0")
    return stripped if stripped else "0"


def _lower_integer(node: Node, context: _Context) -> str | None:
    text = context.text(node)
    if context.numbers == "raw" or context.in_case_pattern:
        return None
    if text[-1] in "jJ":
        return f"ComplexNumber(0, '{text[:-1]}')"
    if text[:2].lower() in {"0x", "0o", "0b"}:
        return f"Integer({text})"
    stem = _integer_stem(text)
    if len(stem) <= _HUGE_INTEGER_DIGITS:
        return f"Integer({stem})"
    return f"Integer('{stem}')"


def _lower_float(node: Node, context: _Context) -> str | None:
    text = context.text(node)
    if context.numbers == "raw" or context.in_case_pattern:
        return None
    if text[-1] in "jJ":
        return f"ComplexNumber(0, '{text[:-1]}')"
    return f"RealNumber('{text}')"


def _lower_raw_literal(node: Node, context: _Context) -> str:
    text = context.text(node)
    suffix = _RAW_SUFFIX.search(text)
    assert suffix is not None, f"raw literal without suffix: {text!r}"
    base = text[: suffix.start()]
    if "j" in suffix.group().lower():
        return base + "J"
    return base


_CARET_OPERATORS = {"^": "**", "^^": "^", "^=": "**=", "^^=": "^="}


def _lower_operator_node(node: Node, context: _Context) -> str | None:
    operator = node.child_by_field_name("operator")
    if operator is None or operator.text is None:
        return None
    replacement = _CARET_OPERATORS.get(operator.text.decode())
    if replacement is None:
        return None
    pieces = []
    cursor = node.start_byte
    for child in node.children:
        pieces.append(context.source[cursor : child.start_byte].decode("utf-8"))
        if child.id == operator.id:
            pieces.append(replacement)
        else:
            pieces.append(_lower(child, context))
        cursor = child.end_byte
    pieces.append(context.source[cursor : node.end_byte].decode("utf-8"))
    return "".join(pieces)


def _lower_factorial(node: Node, context: _Context) -> str:
    argument = node.child_by_field_name("argument")
    assert argument is not None
    return f"factorial({_lower(argument, context)})"


def _lower_matrix_literal(node: Node, context: _Context) -> str:
    rows = ", ".join("[" + ", ".join(_lower(element, context) for element in _named_elements(row)) + "]" for row in node.children_by_field_name("row"))
    return f"matrix([{rows}])"


def _lower_version_literal(node: Node, context: _Context) -> str:
    return "(" + ", ".join(context.text(node).split(".")) + ")"


def _lower_implicit_product(node: Node, context: _Context) -> str:
    if context.products == "explicit":
        return context.text(node)
    left = node.child_by_field_name("left")
    right = node.child_by_field_name("right")
    assert left is not None and right is not None
    if context.products in {"numeric", "parenthesized"}:
        tail = left.descendant_for_byte_range(left.end_byte - 1, left.end_byte)
        numeric = tail is not None and tail.type in {"integer", "float", "sage_generator_index"}
        parenthesized = context.products == "parenthesized" and context.text(left).endswith(")")
        if not (numeric or parenthesized):
            return context.text(node)
    return _lower(left, context) + "*" + _gap(left, right, context) + _lower(right, context)


def _lower_adjacent_call(node: Node, context: _Context) -> str | None:
    """At Sage level 10, adjacent closing and opening parentheses multiply."""
    if context.products != "adjacent":
        return None
    function = node.child_by_field_name("function")
    arguments = node.child_by_field_name("arguments")
    assert function is not None and arguments is not None
    if context.text(function).endswith(")") and context.text(arguments).startswith("("):
        return _lower(function, context) + "*" + _gap(function, arguments, context) + _lower(arguments, context)
    return None


_INDEXED_NAME = re.compile(r"([A-Za-z_]+)(\d+)([A-Za-z_]*)")


def _span(start: int, then: int | None, stop: int) -> range:
    """The whole span ``start, then, .., stop`` as indices.

    This is Haskell's ``[a,b..c]`` and Sage's own ``ellipsis_range``,
    which ``range`` already implements: the step is ``b - a``, the
    endpoint is inclusive, a step that overshoots truncates
    (``[0,3..10]`` is ``0,3,6,9``), and a backwards span is empty.
    Reproducing those decisions by hand only invents a third dialect of
    an answered question.

    The two references part on one case, checked against ``ghc`` and a
    live ``ellipsis_range``: a zero step makes ``[0,0..10]`` an infinite
    list of zeros in Haskell, while ``ellipsis_range`` and ``range``
    both raise.  Raising wins here — a ring cannot have infinitely many
    generators all named ``x0`` — and it is Sage that this preparser
    has to agree with.
    """
    step = then - start if then is not None else 1
    return range(start, stop + (1 if step > 0 else -1), step)


def _indexed_generator_span(left: re.Match[str], right: re.Match[str], previous: str | None, before: str, after: str) -> tuple[list[str], bool]:
    stem, suffix = left.group(1), left.group(3)
    if stem != right.group(1) or suffix != right.group(3):
        raise SyntaxError(f"'...' between different stems: {before} and {after}")
    prior = _INDEXED_NAME.fullmatch(previous) if previous else None
    first = int(left.group(2))
    last = int(right.group(2))
    if prior is not None and prior.group(1) == stem and prior.group(3) == suffix:
        return [f"{stem}{k}{suffix}" for k in _span(int(prior.group(2)), first, last)], True
    return [f"{stem}{k}{suffix}" for k in _span(first, None, last)], False


def _letter_generator_span(before: str, after: str, previous: str | None) -> tuple[list[str], bool]:
    if len(before) != 1 or len(after) != 1:
        raise SyntaxError(f"'...' needs indexed or single-letter endpoints: {before}, {after}")
    # The letter analogue of the indexed stem check.  Every single letter
    # shares a "stem", so direction decides: a prior letter is part of the
    # span only when the step it sets points toward the right endpoint.  A
    # zero step (`a, a, ..., e`) stays related, so it raises as `x0, x0` does.
    if previous is not None and len(previous) == 1 and (ord(before) - ord(previous)) * (ord(after) - ord(before)) >= 0:
        return [chr(c) for c in _span(ord(previous), ord(before), ord(after))], True
    return [chr(c) for c in _span(ord(before), None, ord(after))], False


def _expand_generator_ellipsis(slots: list[str]) -> list[str]:
    r"""Expand ``['a1', '...', 'a8']`` through ``'a8'`` at compile time.

    The endpoints determine the range textually — indexed names share a
    stem (``e1..e8``, ``a1t..a8t``) and single letters step through the
    alphabet — so no downstream constructor ever sees an ellipsis.
    Malformed spans are refused here, at preparse, with a
    :class:`SyntaxError` — never as a wrong declaration.

    A name before the left endpoint sets the step, exactly as Haskell's
    ``[a,b..c]`` reads ``b - a``: ``x0, x2, ..., x10`` names six
    generators, not eleven.  Only a related name counts: for indexed
    names one sharing the endpoints' stem, so the ``e1`` of
    ``v1, v2, e1, ..., e4`` starts a fresh span at step one rather than
    inheriting a step from ``v2``; for single letters one whose step
    points toward the right endpoint, so the ``x`` of ``x, a, ..., e``
    is a standalone generator ahead of the span ``a`` through ``e``.

    A span owns its endpoints, because it may not reach the right one:
    ``x0, x3, ..., x10`` stops at ``x9``.  Both names are taken back out
    of the expansion and the whole sequence written in their place.
    """
    expanded: list[str] = []
    index = 0
    while index < len(slots):
        slot = slots[index]
        if slot != "...":
            expanded.append(slot)
            index += 1
            continue
        if not 0 < index < len(slots) - 1:
            raise SyntaxError("'...' needs a name on each side")
        before, after = expanded.pop(), slots[index + 1]
        previous = expanded[-1] if expanded else None
        left = _INDEXED_NAME.fullmatch(before)
        right = _INDEXED_NAME.fullmatch(after)
        if left and right:
            names, steps_from = _indexed_generator_span(left, right, previous, before, after)
        else:
            names, steps_from = _letter_generator_span(before, after, previous)
        # An empty span is a legal list of numbers but not a legal
        # declaration: `L.<a8, ..., a1>` would emit `(,) = L._first_ngens(0)`,
        # which is a SyntaxError.  The span semantics stay Sage's; naming
        # nothing is refused here, where the names become a declaration.
        if not names:
            raise SyntaxError(f"'...' span names no generator: {before}, ..., {after}")
        if steps_from:
            expanded.pop()
        expanded.extend(names)
        index += 2
    return expanded


def _lower_generator_assignment(node: Node, context: _Context) -> str:
    name = node.child_by_field_name("name")
    right = node.child_by_field_name("right")
    assert name is not None and right is not None
    generators = _expand_generator_ellipsis([context.text(child) for child in node.children_by_field_name("generator")])
    others = [context.text(child) for child in node.children_by_field_name("other_target")]
    constructor = _lower_constructor(right, generators, context)
    obj = context.text(name)
    targets = "".join(f", {other}" for other in others)
    gens = ", ".join(generators)
    rebuilt = f"{obj}{targets} = {constructor}; ({gens},) = {obj}._first_ngens({len(generators)})"
    return _pad_to_source_lines(rebuilt, node, context)


def _lower_constructor(right: Node, generators: list[str], context: _Context) -> str:
    names = "('" + "', '".join(generators) + "',)"
    if right.type == "sage_empty_subscript":
        value = right.child_by_field_name("value")
        assert value is not None
        quoted = "'" + ", ".join(generators) + "'"
        return f"{_lower(value, context)}[{quoted}]"
    if right.type == "call":
        arguments = right.child_by_field_name("arguments")
        assert arguments is not None
        lowered = _lower(right, context)
        has_arguments = any(child.is_named for child in arguments.children)
        comma = ", " if has_arguments else ""
        assert lowered.endswith(")")
        return f"{lowered[:-1]}{comma}names={names})"
    if right.type == "subscript":
        subscript = right.child_by_field_name("subscript")
        if subscript is not None and subscript.type == "list" and not any(child.is_named for child in subscript.children):
            value = right.child_by_field_name("value")
            assert value is not None
            quoted = "'" + ", ".join(generators) + "'"
            return f"{_lower(value, context)}[[{quoted}]]"
    return _lower(right, context)


def _lower_symbolic_function(node: Node, context: _Context) -> str:
    name = node.child_by_field_name("name")
    body = node.child_by_field_name("body")
    assert name is not None and body is not None
    parameters = ",".join(context.text(child) for child in node.children_by_field_name("parameter"))
    return f'__tmp__=var("{parameters}"); {context.text(name)} = symbolic_expression({_lower(body, context)}).function({parameters})'


def _lower_generator_access(node: Node, context: _Context) -> str:
    target = node.child_by_field_name("object")
    index = node.child_by_field_name("index")
    assert target is not None and index is not None
    digits = context.text(index)[1:]
    return f"{_lower(target, context)}.gen({int(digits)})"


def _ellipsis_arguments(elements: list[Node], context: _Context) -> str:
    pieces = []
    for element in elements:
        if element.type == "sage_ellipsis_span":
            start = element.child_by_field_name("start")
            end = element.child_by_field_name("end")
            assert start is not None and end is not None
            pieces.append(f"{_lower(start, context)},Ellipsis,{_lower(end, context)}")
        elif element.type == "sage_ellipsis":
            pieces.append("Ellipsis")
        else:
            pieces.append(_lower(element, context))
    return ",".join(pieces)


def _has_ellipsis(elements: list[Node]) -> bool:
    return any(element.type in {"sage_ellipsis_span", "sage_ellipsis"} for element in elements)


def _pad_to_source_lines(rebuilt: str, node: Node, context: _Context) -> str:
    r"""Give ``rebuilt`` the newline count of the span it replaces.

    A rule that joins a multi-line construct onto one line shifts every
    later line of the file, so a traceback, a coverage report, or a
    breakpoint would name the wrong one.  These rewrites all end in a
    closing bracket, where newlines are insignificant, so the lines can
    simply be put back and the geometry holds without a second pass over
    the tree.
    """
    missing = context.text(node).count("\n") - rebuilt.count("\n")
    if missing <= 0:
        return rebuilt
    assert rebuilt.endswith(")"), f"cannot pad a rewrite that does not close a bracket: {rebuilt!r}"
    return rebuilt[:-1] + "\n" * missing + ")"


def _named_elements(node: Node) -> list[Node]:
    return [child for child in node.children if child.is_named and child.type != "comment"]


def _lower_list(node: Node, context: _Context) -> str | None:
    elements = _named_elements(node)
    if _has_ellipsis(elements):
        return _pad_to_source_lines(f"(ellipsis_range({_ellipsis_arguments(elements, context)}))", node, context)
    return None


def _lower_parenthesized(node: Node, context: _Context) -> str | None:
    elements = _named_elements(node)
    if _has_ellipsis(elements):
        return _pad_to_source_lines(f"(ellipsis_iter({_ellipsis_arguments(elements, context)}))", node, context)
    return None


def _lower_tuple(node: Node, context: _Context) -> str | None:
    elements = _named_elements(node)
    if _has_ellipsis(elements):
        return _pad_to_source_lines(f"(ellipsis_iter({_ellipsis_arguments(elements, context)}))", node, context)
    return None


def _lower_set(node: Node, context: _Context) -> str | None:
    elements = _named_elements(node)
    if _has_ellipsis(elements):
        return _pad_to_source_lines(f"set(ellipsis_range({_ellipsis_arguments(elements, context)}))", node, context)
    return None


LoweringRule = Callable[[Node, "_Context"], "str | None"]

_LOWERINGS: dict[str, LoweringRule] = {
    "integer": _lower_integer,
    "float": _lower_float,
    "sage_raw_literal": _lower_raw_literal,
    "binary_operator": _lower_operator_node,
    "augmented_assignment": _lower_operator_node,
    "sage_implicit_product": _lower_implicit_product,
    "call": _lower_adjacent_call,
    "sage_factorial": _lower_factorial,
    "sage_matrix_literal": _lower_matrix_literal,
    "sage_version_literal": _lower_version_literal,
    "sage_generator_assignment": _lower_generator_assignment,
    "sage_symbolic_function_assignment": _lower_symbolic_function,
    "sage_generator_access": _lower_generator_access,
    "list": _lower_list,
    "parenthesized_expression": _lower_parenthesized,
    "tuple": _lower_tuple,
    "set": _lower_set,
}


def _byte_point(encoded: bytes, offset: int) -> tuple[int, int]:
    prefix = encoded[:offset]
    return prefix.count(b"\n"), offset - (prefix.rfind(b"\n") + 1)


def _lower_context(encoded: bytes, numbers: Numbers, extensions: Sequence[Mapping[str, LoweringRule]], products: Products) -> _Context:
    rules: dict[str, LoweringRule] = dict(_LOWERINGS)
    for extension in extensions:
        rules.update(extension)
    return _Context(source=encoded, rules=rules, numbers=numbers, products=products)


def lower_python(
    source: str,
    numbers: Numbers = "wrapped",
    extensions: Sequence[Mapping[str, LoweringRule]] = (),
    products: Products = "implicit",
) -> str:
    """Compile to Python text without allocating source-map segments.

    Use `lower` when source positions or incremental parsing are needed.
    """
    encoded = source.encode("utf-8")
    tree = _PARSER.parse(encoded)
    _assert_identifier_normalization_is_injective(tree, encoded)
    return _lower(tree.root_node, _lower_context(encoded, numbers, extensions, products))


def lower(
    source: str,
    numbers: Numbers = "wrapped",
    previous: LoweredSource | None = None,
    extensions: Sequence[Mapping[str, LoweringRule]] = (),
    products: Products = "implicit",
) -> LoweredSource:
    r"""Compile SagePython source to ordinary Python plus a source map.

    With ``previous`` (the result of lowering an earlier revision of the
    same document), the parse is incremental: the single contiguous
    change between the revisions is computed as a common prefix/suffix
    delta and applied to the retained tree.  The result is identical to
    a fresh ``lower(source)``; ``previous`` is consumed.
    """
    encoded = source.encode("utf-8")
    old_tree = None
    if previous is not None and previous._tree is not None and previous._numbers == numbers and previous._products == products:
        old = previous.source_map.original.encode("utf-8")
        prefix = 0
        limit = min(len(old), len(encoded))
        while prefix < limit and old[prefix] == encoded[prefix]:
            prefix += 1
        suffix = 0
        while suffix < limit - prefix and old[len(old) - 1 - suffix] == encoded[len(encoded) - 1 - suffix]:
            suffix += 1
        old_end = len(old) - suffix
        new_end = len(encoded) - suffix
        previous._tree.edit(
            start_byte=prefix,
            old_end_byte=old_end,
            new_end_byte=new_end,
            start_point=_byte_point(old, prefix),
            old_end_point=_byte_point(old, old_end),
            new_end_point=_byte_point(encoded, new_end),
        )
        old_tree = previous._tree
    if old_tree is not None:
        tree = _PARSER.parse(encoded, old_tree)
    else:
        tree = _PARSER.parse(encoded)
    _assert_identifier_normalization_is_injective(tree, encoded)
    context = _lower_context(encoded, numbers, extensions, products)
    segments = tuple(_segments(tree.root_node, context))
    python = "".join(segment.text for segment in segments)
    return LoweredSource(
        python=python,
        source_map=SourceMap(original=source, python=python, segments=segments),
        _tree=tree,
        _numbers=numbers,
        _products=products,
    )


Context = _Context
lower_node = _lower
splice = _splice
named_elements = _named_elements
has_ellipsis = _has_ellipsis
pad_to_source_lines = _pad_to_source_lines
ellipsis_arguments = _ellipsis_arguments
expand_generator_ellipsis = _expand_generator_ellipsis
lower_generator_assignment = _lower_generator_assignment

RUNTIME_NAMES: tuple[str, ...] = (
    "Integer",
    "RealNumber",
    "ComplexNumber",
    "ellipsis_range",
    "ellipsis_iter",
    "var",
    "symbolic_expression",
    "factorial",
    "matrix",
)
