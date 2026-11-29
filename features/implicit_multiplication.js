const PREC = {times: 19};

module.exports = {
  name: 'implicit_multiplication',

  rules: {
    sage_implicit_product: $ => prec.left(PREC.times, prec.dynamic(-1, seq(
      field('left', choice(
        $.await,
        $.binary_operator,
        $.identifier,
        $.integer,
        $.float,
        $.true,
        $.false,
        $.none,
        $.unary_operator,
        $.attribute,
        $.subscript,
        $.call,
        $.list,
        $.list_comprehension,
        $.dictionary,
        $.dictionary_comprehension,
        $.set,
        $.set_comprehension,
        $.tuple,
        $.parenthesized_expression,
        $.generator_expression,
        $.ellipsis,
        $.sage_generator_access,
        $.sage_raw_literal,
        $.sage_empty_subscript,
        $.sage_implicit_product,
      )),
      $._sage_juxtaposition,
      field('right', choice(
        $.identifier,
        $.call,
        $.attribute,
        $.subscript,
      )),
    ))),
  },

  extend: {
    primary_expression: ($) => $.sage_implicit_product,
  },
};
