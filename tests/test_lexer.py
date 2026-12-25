from unittest import TestCase, main

from lark import Lark, Token, Transformer, Tree, TextSlice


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

    def test_lexer_callbacks_for_absorbed_keywords(self):
        grammar = r"""
            start: (KW | NAME)+
            KW: "if"
            NAME: /[a-z]+/
            %ignore " "
        """

        class T(Transformer):
            def KW(self, t):
                return t.update(value=t.value.upper())

        expected = T().transform(Lark(grammar, parser='lalr').parse("if foo"))

        for lexer in ('basic', 'contextual'):
            fired = []
            p = Lark(grammar, parser='lalr', lexer=lexer,
                     lexer_callbacks={
                         'KW': lambda t: fired.append(('KW', t.value)) or t.update(value=t.value.upper()),
                         'NAME': lambda t: fired.append(('NAME', t.value)) or t,
                     })
            self.assertEqual(p.parse("if foo"), expected)
            self.assertEqual(fired, [('KW', 'if'), ('NAME', 'foo')])

            # A keyword callback changing token type to the absorbing regex terminal
            # must not re-trigger the regex terminal's callback.
            reclassified_fired = []
            p2 = Lark(grammar, parser='lalr', lexer=lexer,
                      lexer_callbacks={
                          'KW': lambda t: reclassified_fired.append('KW') or t.update(type='NAME'),
                          'NAME': lambda t: reclassified_fired.append('NAME') or t,
                      })
            tree = p2.parse("if foo")
            self.assertEqual(tree.children, [Token('NAME', 'if'), Token('NAME', 'foo')])
            self.assertEqual(reclassified_fired, ['KW', 'NAME'])

    def test_ignored_absorbed_keyword(self):
        grammar = r"""
            start: NAME+
            SKIP: "skip"
            NAME: /[a-z]+/
            %ignore SKIP
            %ignore " "
        """
        for lexer in ('basic', 'contextual'):
            skipped = []
            p = Lark(grammar, parser='lalr', lexer=lexer,
                     lexer_callbacks={'SKIP': skipped.append})
            self.assertEqual(p.parse("skip foo skip").children, [Token('NAME', 'foo')])
            self.assertEqual(skipped, [Token('SKIP', 'skip'), Token('SKIP', 'skip')])

            p_no_cb = Lark(grammar, parser='lalr', lexer=lexer)
            self.assertEqual(p_no_cb.parse("skip foo skip").children, [Token('NAME', 'foo')])

    def test_ignored_regex_with_absorbed_keyword(self):
        grammar = r"""
            start: KW+
            KW: "if"
            NOISE: /[a-z]+/
            %ignore NOISE
            %ignore " "
        """
        for lexer in ('basic', 'contextual'):
            p = Lark(grammar, parser='lalr', lexer=lexer,
                     lexer_callbacks={'KW': lambda t: t.update(value=t.value.upper())})
            self.assertEqual(p.parse("foo if bar if").children, [Token('KW', 'IF'), Token('KW', 'IF')])


if __name__ == '__main__':
    main()
