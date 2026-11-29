r"""Sage notation this grammar recognizes, in a file Sage can run.

Every construct below is one the preparser rewrites, so preparsing this
file exercises the compiler against the interpreter it replaces: QC runs
``sage --preparse`` over it and byte-compiles the result, and the test
suite runs it as the script it is and checks the numbers.  A script
inherits ``sage.all_cmdline``; the ``.sage`` importer's module namespace
is the other side of that split and is tested separately.

Written in core notation only — the notation any Sage session gets from
``sageparse.preparser``.  The research dialect's additions live with
their own tests, not here.

The examples cover exponentiation with exact Sage integers, postfix
factorials, generator declarations (including compile-time name ranges),
polynomial arithmetic, ellipsis ranges and semicolon-delimited matrix rows.
Implicit multiplication is off by default, so the polynomial uses explicit
products. The research dialect enables juxtaposition separately.
"""

MERSENNE = 2^127 - 1

ARRANGEMENTS = 10!

R.<x, y> = QQ[]
S.<a0, ..., a4> = ZZ[]

CONIC = x^2 + 2*x*y + y^2

SQUARES = [n^2 for n in [1..10]]

ROTATION = [0, -1; 1, 0]


def demonstrate() -> dict:
    """Values a caller can check, computed from the notation above."""
    assert (a0, a1, a2, a3, a4) == S.gens()
    return {
        "mersenne_is_prime": MERSENNE.is_prime(),
        "arrangements": ARRANGEMENTS,
        "conic_factors": CONIC == (x + y)^2,
        "generators": S.ngens(),
        "squares": SQUARES,
        "rotation_order": ROTATION.multiplicative_order(),
    }


if __name__ == "__main__":
    print(demonstrate())
