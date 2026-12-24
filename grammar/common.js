const PREC = {
  lambda: -2,
  typed_parameter: -1,
  conditional: -1,

  parenthesized_expression: 1,
  parenthesized_list_splat: 1,
  coalesce: 9,
  or: 10,
  and: 11,
  not: 12,
  compare: 13,
  bitwise_or: 14,
  bitwise_and: 15,
  xor: 16,
  shift: 17,
  plus: 18,
  times: 19,
  unary: 20,
  power: 21,
  call: 22,
};

const SEMICOLON = ';';

function separators({seq, repeat}) {
  function sep1(rule, separator) {
    return seq(rule, repeat(seq(separator, rule)));
  }
  function commaSep1(rule) {
    return sep1(rule, ',');
  }
  return {commaSep1, sep1};
}

module.exports = {PREC, SEMICOLON, separators};
