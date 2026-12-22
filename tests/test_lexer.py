from unittest import TestCase, main

from lark import Lark, Tree, TextSlice, UnexpectedCharacters, UnexpectedToken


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

    def _history_error(self, text, exception=UnexpectedCharacters, **options):
        parser = Lark("""
            start: "a"+ "!"
            other: "b"
            %ignore " "
        """, start=['start', 'other'], **options)
        with self.assertRaises(exception) as cm:
            parser.parse(text, start='start')
        return cm.exception

    def test_debug_keeps_token_history(self):
        # Issue #1135
        for options in ({'parser': 'lalr'}, {'parser': 'lalr', 'lexer': 'basic'}, {'parser': 'earley', 'lexer': 'basic'}):
            e = self._history_error('a a a ?', debug=True, **options)
            self.assertEqual(e.token_history, ['a', 'a', 'a'], options)

    def test_token_history_without_debug_is_the_last_token(self):
        e = self._history_error('a a a ?', parser='lalr')
        self.assertEqual(len(e.token_history), 1)

    def test_debug_token_history_on_contextual_unexpected_token(self):
        # "b" is a known terminal that isn't allowed here
        e = self._history_error('a a b', UnexpectedToken, parser='lalr', debug=True)
        self.assertEqual(e.token_history, ['a', 'a'])

    def test_debug_token_history_from_lex(self):
        parser = Lark('start: "a"+', parser='lalr', lexer='basic', debug=True)
        with self.assertRaises(UnexpectedCharacters) as cm:
            list(parser.lex('aaa?'))
        self.assertEqual(cm.exception.token_history, ['a', 'a', 'a'])

    def test_debug_error_message_shows_only_recent_tokens(self):
        e = self._history_error('a ' * 100 + '?', parser='lalr', debug=True)
        self.assertEqual(len(e.token_history), 100)
        previous = str(e).split('Previous tokens: ')[1]
        self.assertEqual(previous.count('Token('), 10)

    def test_debug_token_history_is_per_parse(self):
        parser = Lark('start: "a"+', parser='lalr', debug=True)
        parser.parse('aaa')
        with self.assertRaises(UnexpectedCharacters) as cm:
            parser.parse('a?')
        self.assertEqual(cm.exception.token_history, ['a'])

    def test_subset_lex(self):
        p = Lark("""
            start: "a" "b" "c" "d"
            %ignore " "
        """)

        res = list(p.lex(TextSlice("xxxabc cba ddxx", 3, -2)))
        assert res == list('abccbadd')

        res = list(p.lex(TextSlice("aaaabc cba dddd", 3, -2)))
        assert res == list('abccbadd')


if __name__ == '__main__':
    main()
