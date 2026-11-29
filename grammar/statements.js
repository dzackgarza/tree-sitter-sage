const {PREC, SEMICOLON} = require('./common');

module.exports = ({alias, choice, field, optional, prec, repeat, repeat1, seq, token, commaSep1, sep1}) => ({
  module: $ => repeat($._statement),

  _statement: $ => choice(
    $._simple_statements,
    $._compound_statement,
  ),

  _simple_statements: $ => seq(
    sep1($._simple_statement, SEMICOLON),
    optional(SEMICOLON),
    $._newline,
  ),

  _simple_statement: $ => choice(
    $.sage_generator_assignment,
    $.sage_symbolic_function_assignment,
    $.future_import_statement,
    $.import_statement,
    $.import_from_statement,
    $.print_statement,
    $.assert_statement,
    $.expression_statement,
    $.return_statement,
    $.delete_statement,
    $.raise_statement,
    $.pass_statement,
    $.break_statement,
    $.continue_statement,
    $.global_statement,
    $.nonlocal_statement,
    $.exec_statement,
    $.type_alias_statement,
  ),

  import_statement: $ => seq(
    optional('lazy'),
    'import',
    $._import_list,
  ),

  import_prefix: _ => repeat1('.'),

  relative_import: $ => seq(
    $.import_prefix,
    optional($.dotted_name),
  ),

  future_import_statement: $ => seq(
    'from',
    '__future__',
    'import',
    choice(
      $._import_list,
      seq('(', $._import_list, ')'),
    ),
  ),

  import_from_statement: $ => seq(
    optional('lazy'),
    'from',
    field('module_name', choice(
      $.relative_import,
      $.dotted_name,
    )),
    'import',
    choice(
      $.wildcard_import,
      $._import_list,
      seq('(', $._import_list, ')'),
    ),
  ),

  _import_list: $ => seq(
    commaSep1(field('name', choice(
      $.dotted_name,
      $.aliased_import,
    ))),
    optional(','),
  ),

  aliased_import: $ => seq(
    field('name', $.dotted_name),
    'as',
    field('alias', $.identifier),
  ),

  wildcard_import: _ => '*',

  print_statement: $ => choice(
    prec(1, seq(
      'print',
      $.chevron,
      repeat(seq(',', field('argument', $.expression))),
      optional(',')),
    ),
    prec(-3, prec.dynamic(-1, seq(
      'print',
      commaSep1(field('argument', $.expression)),
      optional(','),
    ))),
  ),

  chevron: $ => seq(
    '>>',
    $.expression,
  ),

  assert_statement: $ => seq(
    'assert',
    commaSep1($.expression),
  ),

  expression_statement: $ => choice(
    $.expression,
    $.tuple_expression,
    $.assignment,
    $.augmented_assignment,
    $.yield,
  ),

  tuple_expression: $ =>
    seq($.expression, ',', optional(seq(commaSep1($.expression), optional(',')))),

  named_expression: $ => seq(
    field('name', $._named_expression_lhs),
    ':=',
    field('value', $.expression),
  ),

  _named_expression_lhs: $ => choice(
    $.identifier,
    $.keyword_identifier,
  ),

  return_statement: $ => seq(
    'return',
    optional($._expressions),
  ),

  delete_statement: $ => seq(
    'del',
    $._expressions,
  ),

  _expressions: $ => choice(
    $.expression,
    $.expression_list,
  ),

  raise_statement: $ => seq(
    'raise',
    optional($._expressions),
    optional(seq('from', field('cause', $.expression))),
  ),

  pass_statement: _ => prec.left('pass'),
  break_statement: _ => prec.left('break'),
  continue_statement: _ => prec.left('continue'),

  _compound_statement: $ => choice(
    $.if_statement,
    $.for_statement,
    $.while_statement,
    $.try_statement,
    $.with_statement,
    $.function_definition,
    $.class_definition,
    $.decorated_definition,
    $.match_statement,
  ),

  if_statement: $ => seq(
    'if',
    field('condition', $.expression),
    ':',
    field('consequence', $._suite),
    repeat(field('alternative', $.elif_clause)),
    optional(field('alternative', $.else_clause)),
  ),

  elif_clause: $ => seq(
    'elif',
    field('condition', $.expression),
    ':',
    field('consequence', $._suite),
  ),

  else_clause: $ => seq(
    'else',
    ':',
    field('body', $._suite),
  ),

  match_statement: $ => seq(
    'match',
    commaSep1(field('subject', $.expression)),
    optional(','),
    ':',
    field('body', alias($._match_block, $.block)),
  ),

  _match_block: $ => choice(
    seq(
      $._indent,
      repeat(field('alternative', $.case_clause)),
      $._dedent,
    ),
    $._newline,
  ),

  case_clause: $ => seq(
    'case',
    commaSep1($.case_pattern),
    optional(','),
    optional(field('guard', $.if_clause)),
    ':',
    field('consequence', $._suite),
  ),

  for_statement: $ => seq(
    optional('async'),
    'for',
    field('left', $._left_hand_side),
    'in',
    field('right', $._expressions),
    ':',
    field('body', $._suite),
    field('alternative', optional($.else_clause)),
  ),

  while_statement: $ => seq(
    'while',
    field('condition', $.expression),
    ':',
    field('body', $._suite),
    optional(field('alternative', $.else_clause)),
  ),

  try_statement: $ => seq(
    'try',
    ':',
    field('body', $._suite),
    repeat($.except_clause),
    optional($.else_clause),
    optional($.finally_clause),
  ),

  except_clause: $ => seq(
    'except',
    optional(token(prec(1, '*'))),
    optional(choice(
      seq(
        field('value', $.expression),
        optional(seq('as', field('alias', $.expression))),
      ),
      commaSep1(field('value', $.expression)),
    )),
    ':',
    $._suite,
  ),

  finally_clause: $ => seq(
    'finally',
    ':',
    $._suite,
  ),

  with_statement: $ => seq(
    optional('async'),
    'with',
    $.with_clause,
    ':',
    field('body', $._suite),
  ),

  with_clause: $ => choice(
    seq(commaSep1($.with_item), optional(',')),
    seq('(', commaSep1($.with_item), optional(','), ')'),
  ),

  with_item: $ => prec.dynamic(1, seq(
    field('value', $.expression),
  )),

  function_definition: $ => seq(
    optional('async'),
    'def',
    field('name', $.identifier),
    field('type_parameters', optional($.type_parameter)),
    field('parameters', $.parameters),
    optional(
      seq(
        '->',
        field('return_type', $.type),
      ),
    ),
    ':',
    field('body', $._suite),
  ),

  parameters: $ => seq(
    '(',
    optional($._parameters),
    ')',
  ),

  lambda_parameters: $ => $._parameters,

  list_splat: $ => seq(
    '*',
    $.expression,
  ),

  dictionary_splat: $ => seq(
    '**',
    $.expression,
  ),

  global_statement: $ => seq(
    'global',
    commaSep1($.identifier),
  ),

  nonlocal_statement: $ => seq(
    'nonlocal',
    commaSep1($.identifier),
  ),

  exec_statement: $ => seq(
    'exec',
    field('code', choice($.string, $.identifier)),
    optional(
      seq(
        'in',
        commaSep1($.expression),
      ),
    ),
  ),

  type_alias_statement: $ => prec.dynamic(1, seq(
    'type',
    field('left', $.type),
    '=',
    field('right', $.type),
  )),

  class_definition: $ => seq(
    'class',
    field('name', $.identifier),
    field('type_parameters', optional($.type_parameter)),
    field('superclasses', optional($.argument_list)),
    ':',
    field('body', $._suite),
  ),
  type_parameter: $ => seq(
    '[',
    commaSep1($.type),
    optional(','),
    ']',
  ),

  parenthesized_list_splat: $ => prec(PREC.parenthesized_list_splat, seq(
    '(',
    choice(
      alias($.parenthesized_list_splat, $.parenthesized_expression),
      $.list_splat,
    ),
    ')',
  )),

  argument_list: $ => seq(
    '(',
    optional(commaSep1(
      choice(
        $.expression,
        $.list_splat,
        $.dictionary_splat,
        alias($.parenthesized_list_splat, $.parenthesized_expression),
        $.keyword_argument,
      ),
    )),
    optional(','),
    ')',
  ),

  decorated_definition: $ => seq(
    repeat1($.decorator),
    field('definition', choice(
      $.class_definition,
      $.function_definition,
    )),
  ),

  decorator: $ => seq(
    '@',
    $.expression,
    $._newline,
  ),

  _suite: $ => choice(
    alias($._simple_statements, $.block),
    seq($._indent, $.block),
    alias($._newline, $.block),
  ),

  block: $ => seq(
    repeat($._statement),
    $._dedent,
  ),

  expression_list: $ => prec.right(seq(
    $.expression,
    choice(
      ',',
      seq(
        repeat1(seq(
          ',',
          $.expression,
        )),
        optional(','),
      ),
    ),
  )),

  dotted_name: $ => prec(1, sep1($.identifier, '.')),
});
