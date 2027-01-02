import re
from unittest import TestCase, main

from lark import Lark, Tree, TextSlice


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

    def test_unless_uses_byte_regex_semantics(self):
        cases = [
            (r"\xe9", "\xe9", r"\w+", "abc", "", "", 0),
            (r"\xe9", "\xe9", r"\W+", "!", "", "", 0),
            (r"\xa0", "\xa0", r"\s+", " ", "", "", 0),
            (r"\xa0", "\xa0", r"\S+", "abc", "", "", 0),
            (r"\xe9", "\xe9", r"\w+", "ABC", "", "i", 0),
            (r"\xe9", "\xe9", r"\w+", "ABC", "", "", re.IGNORECASE),
            ("if", "IF", r"\w+", "ifx", "i", "i", 0),
            ("if", "IF", r"\w+", "ifx", "", "", re.IGNORECASE),
            ("if", "if", r"\w+", "ifx", "", "", 0),
            ("ab", "ab", r"a", "a", "", "", 0),
            (r"\xe9", "\xe9", r"\w+", "abc", "", "", re.ASCII),
        ]
        for lexer in ("basic", "contextual"):
            for use_bytes in (False, True):
                for literal, value, pattern, other, literal_flags, regex_flags, global_flags in cases:
                    with self.subTest(lexer=lexer, use_bytes=use_bytes, value=value,
                                      pattern=pattern, literal_flags=literal_flags,
                                      regex_flags=regex_flags, global_flags=global_flags):
                        p = Lark(
                            f'start: SPECIAL | WORD\n'
                            f'SPECIAL: "{literal}"{literal_flags}\n'
                            f'WORD: /{pattern}/{regex_flags}\n',
                            parser='lalr', lexer=lexer, use_bytes=use_bytes,
                            g_regex_flags=global_flags,
                        )
                        for text, expected in ((value, "SPECIAL"), (other, "WORD")):
                            data = text.encode('latin-1') if use_bytes else text
                            token, = p.parse(data).children
                            self.assertEqual((token.type, token.value), (expected, data))


if __name__ == '__main__':
    main()
