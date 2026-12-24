from unittest import TestCase, main

from lark import Lark, Tree, TextSlice, UnexpectedInput


class TestLexer(TestCase):
    def setUp(self):
        pass

    def test_basic(self):
        p = Lark("""
            start: "a" "b" "c" "d"
            %ignore " "
        """)

        res = list(p.lex("abc cba dd"))
        assert res == list('abccbadd')

        res = list(p.lex("abc cba dd", dont_ignore=True))
        assert res == list('abc cba dd')

    def test_flag_order_is_deterministic(self):
        # Two or more flags on one terminal is the only case where order exists; the
        # other flag tests all use a single flag. Without sorting, the frozenset is
        # iterated in hash order and the regexp differs between processes.
        p = Lark('start: A+\nA: /x/imsu\n', parser='lalr')
        self.assertEqual([t.pattern.to_regexp() for t in p.terminals],
                         ['(?u:(?s:(?m:(?i:x))))'])

    def test_subset_lex(self):
        p = Lark("""
            start: "a" "b" "c" "d"
            %ignore " "
        """)

        res = list(p.lex(TextSlice("xxxabc cba ddxx", 3, -2)))
        assert res == list('abccbadd')

        res = list(p.lex(TextSlice("aaaabc cba dddd", 3, -2)))
        assert res == list('abccbadd')


    def test_bytes_error_context_caret(self):
        cases = [
            (b'\xff!', 40, '\\xff!\n    ^\n'),
            (b'a\x80\xff!', 40, 'a\\x80\\xff!\n         ^\n'),
            (b'\xff\t!', 40, '\\xff\t!\n        ^\n'),
            (b'\t\xff!', 40, '\t\\xff!\n            ^\n'),
            (b'old\xff\nx\x80!', 40, 'x\\x80!\n     ^\n'),
            (b'abcd\xff!', 2, 'd\\xff!\n     ^\n'),
            (b'abc!', 2, 'bc!\n  ^\n'),
            (b'abc!', 40, 'abc!\n   ^\n'),
        ]
        for parser, lexer in [('lalr', 'basic'), ('lalr', 'contextual'),
                              ('earley', 'basic'), ('earley', 'dynamic')]:
            p = Lark('start: /[^!]+/', parser=parser, lexer=lexer, use_bytes=True)
            for text, span, expected in cases:
                with self.subTest(parser=parser, lexer=lexer, text=text, span=span):
                    with self.assertRaises(UnexpectedInput) as raised:
                        p.parse(text)
                    self.assertEqual(raised.exception.get_context(text, span), expected)
                    if span == 40:
                        self.assertIn(expected, str(raised.exception))

    def test_text_error_context_caret(self):
        p = Lark('start: /[^!]+/', parser='lalr')
        text = '\t\u00ff!'
        with self.assertRaises(UnexpectedInput) as raised:
            p.parse(text)
        self.assertEqual(raised.exception.get_context(text), '\t\u00ff!\n         ^\n')


if __name__ == '__main__':
    main()
