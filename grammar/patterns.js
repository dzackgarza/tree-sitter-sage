const {PREC} = require('./common');

module.exports = ({alias, choice, field, optional, prec, repeat1, seq, commaSep1}) => ({

  case_pattern: $ => prec(1, choice(
    alias($._as_pattern, $.as_pattern),
    $.keyword_pattern,
    $._simple_pattern,
  )),

  _simple_pattern: $ => prec(1, choice(
    $.class_pattern,
    $.splat_pattern,
    $.union_pattern,
    alias($._list_pattern, $.list_pattern),
    alias($._tuple_pattern, $.tuple_pattern),
    $.dict_pattern,
    $.string,
    $.concatenated_string,
    $.true,
    $.false,
    $.none,
    seq(optional(choice('+', '-')), choice($.integer, $.float)),
    $.complex_pattern,
    $.dotted_name,
    '_',
  )),

  _as_pattern: $ => seq($.case_pattern, 'as', $.identifier),

  union_pattern: $ => prec.right(seq($._simple_pattern, repeat1(prec.left(seq('|', $._simple_pattern))))),

  _list_pattern: $ => seq(
    '[',
    optional(seq(
      commaSep1($.case_pattern),
      optional(','),
    )),
    ']',
  ),

  _tuple_pattern: $ => seq(
    '(',
    optional(seq(
      commaSep1($.case_pattern),
      optional(','),
    )),
    ')',
  ),

  dict_pattern: $ => seq(
    '{',
    optional(seq(
      commaSep1(choice($._key_value_pattern, $.splat_pattern)),
      optional(','),
    )),
    '}',
  ),

  _key_value_pattern: $ => seq(
    field('key', $._simple_pattern),
    ':',
    field('value', $.case_pattern),
  ),

  keyword_pattern: $ => seq(
    choice($.identifier, alias('_', $.identifier)),
    '=',
    $._simple_pattern,
  ),

  splat_pattern: $ => prec(1, seq(choice('*', '**'), choice($.identifier, '_'))),

  class_pattern: $ => seq(
    $.dotted_name,
    '(',
    optional(seq(
      commaSep1($.case_pattern),
      optional(','),
    )),
    ')',
  ),

  complex_pattern: $ => prec(1, seq(
    optional(choice('+', '-')),
    choice($.integer, $.float),
    choice('+', '-'),
    choice($.integer, $.float),
  )),

  _parameters: $ => seq(
    commaSep1($.parameter),
    optional(','),
  ),

  _patterns: $ => seq(
    commaSep1($.pattern),
    optional(','),
  ),

  parameter: $ => choice(
    $.identifier,
    $.typed_parameter,
    $.default_parameter,
    $.typed_default_parameter,
    $.list_splat_pattern,
    $.tuple_pattern,
    $.keyword_separator,
    $.positional_separator,
    $.dictionary_splat_pattern,
  ),

  pattern: $ => choice(
    $.identifier,
    $.keyword_identifier,
    $.subscript,
    $.attribute,
    $.list_splat_pattern,
    $.tuple_pattern,
    $.list_pattern,
  ),

  tuple_pattern: $ => seq(
    '(',
    optional($._patterns),
    ')',
  ),

  list_pattern: $ => seq(
    '[',
    optional($._patterns),
    ']',
  ),

  default_parameter: $ => seq(
    field('name', choice($.identifier, $.tuple_pattern)),
    '=',
    field('value', $.expression),
  ),

  typed_default_parameter: $ => prec(PREC.typed_parameter, seq(
    field('name', $.identifier),
    ':',
    field('type', $.type),
    '=',
    field('value', $.expression),
  )),

  list_splat_pattern: $ => seq(
    '*',
    choice($.identifier, $.keyword_identifier, $.subscript, $.attribute),
  ),

  dictionary_splat_pattern: $ => seq(
    '**',
    choice($.identifier, $.keyword_identifier, $.subscript, $.attribute),
  ),

  as_pattern: $ => prec.left(seq(
    $.expression,
    'as',
    field('alias', alias($.expression, $.as_pattern_target)),
  )),
});
