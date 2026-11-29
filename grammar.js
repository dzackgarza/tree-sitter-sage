const {PREC, separators} = require('./grammar/common');
const dsl = {alias, choice, field, optional, prec, repeat, repeat1, seq, token, ...separators({seq, repeat})};
const statements = require('./grammar/statements')(dsl);
const patterns = require('./grammar/patterns')(dsl);
const expressions = require('./grammar/expressions')(dsl);

const implicitMultiplication = require('./features/implicit_multiplication');
const factorial = require('./features/factorial');
const matrixLiterals = require('./features/matrix_literals');
const versionLiterals = require('./features/version_literals');

const FEATURE_MODULES = [
  implicitMultiplication,
  factorial,
  matrixLiterals,
  versionLiterals,
];

function enabledFeatures() {
  const setting =
    process.env.SAGE_FEATURES === undefined ? 'all' : process.env.SAGE_FEATURES;
  if (setting === 'all') {
    return FEATURE_MODULES;
  }
  if (setting === 'core') {
    return [];
  }
  const names = new Set(setting.split(','));
  return FEATURE_MODULES.filter((feature) => names.has(feature.name));
}

function composed(definition) {
  for (const feature of enabledFeatures()) {
    Object.assign(definition.rules, feature.rules);
    if (feature.extend !== undefined) {
      for (const [name, addition] of Object.entries(feature.extend)) {
        const base = definition.rules[name];
        definition.rules[name] = ($) => choice(addition($), base($));
      }
    }
    if (feature.conflicts) {
      const base = definition.conflicts;
      const added = feature.conflicts;
      definition.conflicts = ($) => [...base($), ...added($)];
    }
  }
  return definition;
}

module.exports = grammar(composed({
  name: 'sage',

  extras: $ => [
    $.comment,
    /[\s\f\uFEFF\u2060\u200B]|\r?\n/,
    $.line_continuation,
  ],

  conflicts: $ => [
    [$.primary_expression, $.pattern],
    [$.primary_expression, $.list_splat_pattern],
    [$.tuple, $.tuple_pattern],
    [$.list, $.list_pattern],
    [$.with_item, $._collection_elements],
    [$.named_expression, $.as_pattern],
    [$.print_statement, $.primary_expression],
    [$.type_alias_statement, $.primary_expression],
    [$.match_statement, $.primary_expression],
    [$.sage_symbolic_function_assignment, $.primary_expression],
  ],

  supertypes: $ => [
    $._simple_statement,
    $._compound_statement,
    $.expression_statement,
    $.expression,
    $.primary_expression,
    $.pattern,
    $.parameter,
  ],

  externals: $ => [
    $._newline,
    $._indent,
    $._dedent,
    $.string_start,
    $._string_content,
    $.escape_interpolation,
    $.string_end,

    $.comment,

    ']',
    ')',
    '}',
    'except',

    $.float,

    $._sage_juxtaposition,
  ],

  inline: $ => [
    $._simple_statement,
    $._compound_statement,
    $._suite,
    $._expressions,
    $._left_hand_side,
    $.keyword_identifier,
  ],

  reserved: {
    global: _ => [
      'False', 'await', 'else', 'import', 'pass',
      'None', 'break', 'except', 'in', 'raise',
      'True', 'class', 'finally', 'is', 'return',
      'and', 'continue', 'for', 'lambda', 'try',
      'as', 'def', 'from', 'nonlocal', 'while',
      'assert', 'del', 'global', 'not', 'with',
      'async', 'elif', 'if', 'or', 'yield',
    ],
  },

  word: $ => $.identifier,

  rules: {
    ...statements,
    ...patterns,
    ...expressions,
  },
}));

module.exports.PREC = PREC;
