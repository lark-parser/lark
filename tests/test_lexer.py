from unittest import TestCase, main

from lark import Lark, Tree, TextSlice
from lark.exceptions import ConfigurationError
from lark.lexer import BasicLexer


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


class TestCollectIgnored(TestCase):
    grammar = r"""
        start: WORD*
        WORD: /[a-z]+/
        COMMENT: /#[^\n]*/
        %ignore COMMENT
        %ignore /\s+/
    """

    # Every parser/lexer pair that runs the ignore step in the built-in lexer
    configs = (
        ('lalr', 'contextual'),
        ('lalr', 'basic'),
        ('earley', 'basic'),
        ('cyk', 'basic'),
    )

    def test_each_call_gets_its_own_ignored_tokens(self):
        for parser, lexer in self.configs:
            with self.subTest(parser=parser, lexer=lexer):
                grammar = self.grammar.replace('WORD*', 'WORD+')  # cyk has no empty rules
                p = Lark(grammar, parser=parser, lexer=lexer)

                first, second = [], []
                p.parse("a #one\nb", collect_ignored=first)
                p.parse("c #two", collect_ignored=second)

                self.assertEqual([t for t in first if t.type == 'COMMENT'], ['#one'])
                self.assertEqual([t for t in second if t.type == 'COMMENT'], ['#two'])

    def test_collected_tokens_have_positions(self):
        p = Lark(self.grammar, parser='lalr')
        ignored = []
        p.parse("a\n#x", collect_ignored=ignored)

        comment = ignored[-1]
        self.assertEqual((comment.start_pos, comment.end_pos), (2, 4))
        self.assertEqual((comment.line, comment.column), (2, 1))
        self.assertEqual((comment.end_line, comment.end_column), (2, 3))

    def test_ignored_and_kept_tokens_cover_the_input(self):
        p = Lark(self.grammar, parser='lalr')
        text = " a  #c\n b "
        ignored = []
        tree = p.parse(text, collect_ignored=ignored)

        tokens = sorted(tree.children + ignored, key=lambda t: t.start_pos)
        self.assertEqual(''.join(tokens), text)

    def test_collects_alongside_lexer_callbacks(self):
        seen = []
        p = Lark(self.grammar, parser='lalr', lexer_callbacks={'COMMENT': seen.append})
        ignored = []
        p.parse("a #one", collect_ignored=ignored)

        self.assertEqual(seen, ['#one'])
        self.assertEqual([t for t in ignored if t.type == 'COMMENT'], ['#one'])

    def test_keeps_collecting_after_error_recovery(self):
        p = Lark(self.grammar, parser='lalr')
        ignored = []
        p.parse("a ! #after", on_error=lambda e: True, collect_ignored=ignored)

        self.assertEqual([t for t in ignored if t.type == 'COMMENT'], ['#after'])

    def test_lexing_on_a_copied_parser_does_not_add_tokens(self):
        def on_error(e):
            lookahead = e.interactive_parser.copy()
            state = lookahead.lexer_thread.state
            state.line_ctr.feed(state.text.text[state.line_ctr.char_pos])  # skip the '!'
            lookahead.exhaust_lexer()
            return True

        p = Lark(self.grammar, parser='lalr')
        ignored = []
        p.parse("a ! #after", on_error=on_error, collect_ignored=ignored)

        self.assertEqual([t for t in ignored if t.type == 'COMMENT'], ['#after'])

    def test_custom_lexers_are_rejected(self):
        class CustomLexer(BasicLexer):
            def __init__(self, lexer_conf):
                super().__init__(lexer_conf)

        p = Lark(self.grammar, parser='lalr', lexer=CustomLexer)
        with self.assertRaises(ConfigurationError):
            p.parse("a", collect_ignored=[])

    def test_unsupported_lexers_are_rejected(self):
        for lexer in ('dynamic', 'dynamic_complete'):
            with self.subTest(lexer=lexer):
                p = Lark(self.grammar, parser='earley', lexer=lexer)
                with self.assertRaises(ConfigurationError):
                    p.parse("a", collect_ignored=[])


if __name__ == '__main__':
    main()
