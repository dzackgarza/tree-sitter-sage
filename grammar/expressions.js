const {PREC} = require('./common');

module.exports = ({alias, choice, field, optional, prec, repeat, repeat1, seq, token, commaSep1}) => ({

  _expression_within_for_in_clause: $ => choice(
    $.expression,
    alias($.lambda_within_for_in_clause, $.lambda),
  ),

  expression: $ => choice(
    $.comparison_operator,
    $.not_operator,
    $.boolean_operator,
    $.lambda,
    $.primary_expression,
    $.conditional_expression,
    $.named_expression,
    $.as_pattern,
  ),

  primary_expression: $ => choice(
    $.await,
    $.sage_generator_access,
    $.sage_raw_literal,
    $.sage_empty_subscript,
    $.binary_operator,
    $.identifier,
    $.keyword_identifier,
    $.string,
    $.concatenated_string,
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
    alias($.list_splat_pattern, $.list_splat),
  ),

  not_operator: $ => prec(PREC.not, seq(
    'not',
    field('argument', $.expression),
  )),

  boolean_operator: $ => choice(
    prec.left(PREC.and, seq(
      field('left', $.expression),
      field('operator', 'and'),
      field('right', $.expression),
    )),
    prec.left(PREC.or, seq(
      field('left', $.expression),
      field('operator', 'or'),
      field('right', $.expression),
    )),
    prec.left(PREC.coalesce, seq(
      field('left', $.expression),
      field('operator', '??'),
      field('right', $.expression),
    )),
  ),

  sage_generator_assignment: $ => seq(
    field('name', $.identifier),
    '.<',
    commaSep1(field('generator', choice($.identifier, '...'))),
    '>',
    optional(seq(',', commaSep1(field('other_target', $.identifier)))),
    '=',
    field('right', $._right_hand_side),
  ),

  sage_symbolic_function_assignment: $ => seq(
    field('name', $.identifier),
    '(',
    commaSep1(field('parameter', $.identifier)),
    ')',
    '=',
    field('body', $.expression),
  ),

  sage_generator_access: $ => prec(PREC.call, seq(
    field('object', $.primary_expression),
    field('index', $.sage_generator_index),
  )),

  sage_generator_index: _ => token.immediate(/\.[0-9]+/),

  sage_ellipsis_span: $ => prec.right(-3, seq(
    field('start', $.expression),
    '..',
    field('end', $.expression),
  )),

  sage_ellipsis: _ => '..',

  sage_empty_subscript: $ => prec(PREC.call, seq(
    field('value', $.primary_expression),
    '[',
    ']',
  )),

  sage_raw_literal: _ => token(seq(
    choice(
      seq(choice('0x', '0X'), repeat1(/_?[A-Fa-f0-9]+/)),
      seq(choice('0o', '0O'), repeat1(/_?[0-7]+/)),
      seq(choice('0b', '0B'), repeat1(/_?[0-1]+/)),
      seq(repeat1(/[0-9]+_?/), '.', repeat(/[0-9]+_?/), optional(seq(/[eE][+-]?/, repeat1(/[0-9]+_?/)))),
      seq('.', repeat1(/[0-9]+_?/), optional(seq(/[eE][+-]?/, repeat1(/[0-9]+_?/)))),
      seq(repeat1(/[0-9]+_?/), optional(seq(/[eE][+-]?/, repeat1(/[0-9]+_?/)))),
    ),
    choice(/[rR][jJ]?/, /[jJ][rR]/),
  )),

  binary_operator: $ => {
    const table = [
      [prec.left, '+', PREC.plus],
      [prec.left, '-', PREC.plus],
      [prec.left, '*', PREC.times],
      [prec.left, '@', PREC.times],
      [prec.left, '/', PREC.times],
      [prec.left, '%', PREC.times],
      [prec.left, '//', PREC.times],
      [prec.right, '**', PREC.power],
      [prec.left, '|', PREC.bitwise_or],
      [prec.left, '&', PREC.bitwise_and],
      [prec.right, '^', PREC.power],
      [prec.left, '^^', PREC.xor],
      [prec.left, '<<', PREC.shift],
      [prec.left, '>>', PREC.shift],
    ];

    return choice(...table.map(([fn, operator, precedence]) => fn(precedence, seq(
      field('left', $.primary_expression),
      field('operator', operator),
      field('right', $.primary_expression),
    ))));
  },

  unary_operator: $ => prec(PREC.unary, seq(
    field('operator', choice('+', '-', '~')),
    field('argument', $.primary_expression),
  )),

  _not_in: _ => seq('not', 'in'),

  _is_not: _ => seq('is', 'not'),

  comparison_operator: $ => prec.left(PREC.compare, seq(
    $.primary_expression,
    repeat1(seq(
      field('operators',
        choice(
          '<',
          '<=',
          '==',
          '!=',
          '>=',
          '>',
          '<>',
          'in',
          alias($._not_in, 'not in'),
          'is',
          alias($._is_not, 'is not'),
        )),
      $.primary_expression,
    )),
  )),

  lambda: $ => prec(PREC.lambda, seq(
    'lambda',
    field('parameters', optional($.lambda_parameters)),
    ':',
    field('body', $.expression),
  )),

  lambda_within_for_in_clause: $ => seq(
    'lambda',
    field('parameters', optional($.lambda_parameters)),
    ':',
    field('body', $._expression_within_for_in_clause),
  ),

  assignment: $ => seq(
    field('left', $._left_hand_side),
    choice(
      seq('=', field('right', $._right_hand_side)),
      seq(':', field('type', $.type)),
      seq(':', field('type', $.type), '=', field('right', $._right_hand_side)),
    ),
  ),

  augmented_assignment: $ => seq(
    field('left', $._left_hand_side),
    field('operator', choice(
      '+=', '-=', '*=', '/=', '@=', '//=', '%=', '**=',
      '>>=', '<<=', '&=', '^=', '^^=', '|=',
    )),
    field('right', $._right_hand_side),
  ),

  _left_hand_side: $ => choice(
    $.pattern,
    $.pattern_list,
  ),

  pattern_list: $ => seq(
    $.pattern,
    choice(
      ',',
      seq(
        repeat1(seq(
          ',',
          $.pattern,
        )),
        optional(','),
      ),
    ),
  ),

  _right_hand_side: $ => choice(
    $.expression,
    $.expression_list,
    $.assignment,
    $.augmented_assignment,
    $.pattern_list,
    $.yield,
  ),

  yield: $ => prec.right(seq(
    'yield',
    choice(
      seq(
        'from',
        $.expression,
      ),
      optional($._expressions),
    ),
  )),

  attribute: $ => prec(PREC.call, seq(
    field('object', $.primary_expression),
    '.',
    field('attribute', $.identifier),
  )),

  subscript: $ => prec(PREC.call, seq(
    field('value', $.primary_expression),
    '[',
    commaSep1(field('subscript', choice($.expression, $.slice))),
    optional(','),
    ']',
  )),

  slice: $ => seq(
    optional($.expression),
    ':',
    optional($.expression),
    optional(seq(':', optional($.expression))),
  ),

  ellipsis: _ => '...',

  call: $ => prec(PREC.call, seq(
    field('function', $.primary_expression),
    field('arguments', choice(
      $.generator_expression,
      $.argument_list,
    )),
  )),

  typed_parameter: $ => prec(PREC.typed_parameter, seq(
    choice(
      $.identifier,
      $.list_splat_pattern,
      $.dictionary_splat_pattern,
    ),
    ':',
    field('type', $.type),
  )),

  type: $ => choice(
    prec(1, $.expression),
    $.splat_type,
    $.generic_type,
    $.union_type,
    $.constrained_type,
    $.member_type,
  ),
  splat_type: $ => prec(1, seq(choice('*', '**'), $.identifier)),
  generic_type: $ => prec(1, seq(
    choice(
      $.identifier,
      alias('type', $.identifier),
    ),
    $.type_parameter,
  )),
  union_type: $ => prec.left(seq($.type, '|', $.type)),
  constrained_type: $ => prec.right(seq($.type, ':', $.type)),
  member_type: $ => seq($.type, '.', $.identifier),

  keyword_argument: $ => seq(
    field('name', choice($.identifier, $.keyword_identifier)),
    '=',
    field('value', $.expression),
  ),

  list: $ => seq(
    '[',
    optional($._collection_elements),
    ']',
  ),

  set: $ => seq(
    '{',
    $._collection_elements,
    '}',
  ),

  tuple: $ => seq(
    '(',
    optional($._collection_elements),
    ')',
  ),

  dictionary: $ => seq(
    '{',
    optional(commaSep1(choice($.pair, $.dictionary_splat))),
    optional(','),
    '}',
  ),

  pair: $ => seq(
    field('key', $.expression),
    ':',
    field('value', $.expression),
  ),

  list_comprehension: $ => seq(
    '[',
    field('body', $.expression),
    $._comprehension_clauses,
    ']',
  ),

  dictionary_comprehension: $ => seq(
    '{',
    field('body', $.pair),
    $._comprehension_clauses,
    '}',
  ),

  set_comprehension: $ => seq(
    '{',
    field('body', $.expression),
    $._comprehension_clauses,
    '}',
  ),

  generator_expression: $ => seq(
    '(',
    field('body', $.expression),
    $._comprehension_clauses,
    ')',
  ),

  _comprehension_clauses: $ => seq(
    $.for_in_clause,
    repeat(choice(
      $.for_in_clause,
      $.if_clause,
    )),
  ),

  parenthesized_expression: $ => prec(PREC.parenthesized_expression, seq(
    '(',
    choice($.sage_ellipsis_span, $.expression, $.yield),
    ')',
  )),

  _collection_elements: $ => seq(
    commaSep1(choice(
      $.sage_ellipsis_span, $.sage_ellipsis,
      $.expression, $.yield, $.list_splat, $.parenthesized_list_splat,
    )),
    optional(','),
  ),

  for_in_clause: $ => prec.left(seq(
    optional('async'),
    'for',
    field('left', $._left_hand_side),
    'in',
    field('right', commaSep1($._expression_within_for_in_clause)),
    optional(','),
  )),

  if_clause: $ => seq(
    'if',
    $.expression,
  ),

  conditional_expression: $ => prec.right(PREC.conditional, seq(
    $.expression,
    'if',
    $.expression,
    'else',
    $.expression,
  )),

  concatenated_string: $ => seq(
    $.string,
    repeat1($.string),
  ),

  string: $ => seq(
    $.string_start,
    repeat(choice($.interpolation, $.string_content)),
    $.string_end,
  ),

  string_content: $ => prec.right(repeat1(
    choice(
      $.escape_interpolation,
      $.escape_sequence,
      $._not_escape_sequence,
      $._string_content,
    ))),

  interpolation: $ => seq(
    '{',
    field('expression', $._f_expression),
    optional('='),
    optional(field('type_conversion', $.type_conversion)),
    optional(field('format_specifier', $.format_specifier)),
    '}',
  ),

  _f_expression: $ => choice(
    $.expression,
    $.expression_list,
    $.pattern_list,
    $.yield,
  ),

  escape_sequence: _ => token.immediate(prec(1, seq(
    '\\',
    choice(
      /u[a-fA-F\d]{4}/,
      /U[a-fA-F\d]{8}/,
      /x[a-fA-F\d]{2}/,
      /\d{1,3}/,
      /\r?\n/,
      /['"abfrntv\\]/,
      /N\{[^}]+\}/,
    ),
  ))),

  _not_escape_sequence: _ => token.immediate('\\'),

  format_specifier: $ => seq(
    ':',
    repeat(choice(
      token(prec(1, /[^{}\n]+/)),
      alias($.interpolation, $.format_expression),
    )),
  ),

  type_conversion: _ => /![a-z]/,

  integer: _ => token(choice(
    seq(
      choice('0x', '0X'),
      repeat1(/_?[A-Fa-f0-9]+/),
    ),
    seq(
      choice('0o', '0O'),
      repeat1(/_?[0-7]+/),
    ),
    seq(
      choice('0b', '0B'),
      repeat1(/_?[0-1]+/),
    ),
    seq(
      repeat1(/[0-9]+_?/),
      optional(/[jJ]/),
    ),
  )),

  identifier: _ => /[_\p{XID_Start}][_\p{XID_Continue}]*/,

  keyword_identifier: $ => choice(
    prec(-3, alias(
      choice(
        'print',
        'exec',
        'async',
        'await',
      ),
      $.identifier,
    )),
    alias(
      choice('type', 'match', 'lazy'),
      $.identifier,
    ),
  ),

  true: _ => 'True',
  false: _ => 'False',
  none: _ => 'None',

  await: $ => prec(PREC.unary, seq(
    'await',
    $.primary_expression,
  )),

  comment: _ => token(seq('#', /.*/)),

  line_continuation: _ => token(seq('\\', choice(seq(optional('\r'), '\n'), '\0'))),

  positional_separator: _ => '/',
  keyword_separator: _ => '*',
});
