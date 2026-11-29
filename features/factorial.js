const PREC = {call: 22};

module.exports = {
  name: 'factorial',

  rules: {
    sage_factorial: $ => prec.left(PREC.call, seq(
      field('argument', $.primary_expression),
      token.immediate('!'),
    )),
  },

  extend: {
    primary_expression: ($) => $.sage_factorial,
  },
};
