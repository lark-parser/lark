from unittest import TestCase, main
from copy import deepcopy

from lark import Lark, Tree, TextSlice, Token


class TestLexer(TestCase):
    def setUp(self):
        pass

    def test_token_deepcopy_mutable_value(self):
        value = {'items': [1]}
        token = Token('PAYLOAD', value, 0, 1, 1, 1, 8, 7)
        value['items'].append(2)
        cloned = deepcopy(Tree('start', [token])).children[0]

        self.assertIsNot(cloned.value, value)
        self.assertEqual(cloned.value, value)
        self.assertEqual(str(cloned), str(token))
        self.assertEqual((cloned.start_pos, cloned.line, cloned.column,
                          cloned.end_line, cloned.end_column, cloned.end_pos),
                         (0, 1, 1, 1, 8, 7))
        cloned.value['items'].append(3)
        self.assertEqual(value, {'items': [1, 2]})

    def test_token_deepcopy_shared_value(self):
        value = []
        first, second = Token('FIRST', value), Token('SECOND', value)
        cloned = deepcopy([first, second, value, first])

        self.assertIs(cloned[0], cloned[3])
        self.assertIs(cloned[0].value, cloned[1].value)
        self.assertIs(cloned[0].value, cloned[2])
        self.assertIsNot(cloned[0].value, value)

    def test_token_deepcopy_subclass_constructor(self):
        class ValueToken(Token):
            def __new__(cls, value):
                return super().__new__(cls, 'PAYLOAD', value, 0, 1, 1, 1, 8, 7)

        value = {'items': [1]}
        token = ValueToken(value)
        cloned = deepcopy(Tree('start', [token])).children[0]
        # Token deepcopy has historically returned a base Token, without
        # invoking a subclass's possibly incompatible constructor.
        self.assertIs(type(cloned), Token)
        self.assertEqual(str.__str__(cloned), str.__str__(token))
        self.assertEqual((cloned.start_pos, cloned.line, cloned.column,
                          cloned.end_line, cloned.end_column, cloned.end_pos),
                         (0, 1, 1, 1, 8, 7))
        cloned.value['items'].append(2)
        self.assertEqual(value, {'items': [1]})

    def test_token_deepcopy_subclass_display(self):
        class DisplayToken(Token):
            def __str__(self):
                return 'display:' + str.__str__(self)

        value = {'items': [1]}
        token = DisplayToken('PAYLOAD', value)
        snapshot = str.__str__(token)
        value['items'].append(2)
        cloned = deepcopy(token)
        self.assertEqual(str.__str__(cloned), snapshot)
        self.assertIs(type(cloned), Token)
        cloned.value['items'].append(3)
        self.assertEqual(value, {'items': [1, 2]})

    def test_token_deepcopy_cyclic_value(self):
        value = []
        token = Token('PAYLOAD', value)
        value.append(token)
        cloned = deepcopy(token)

        self.assertIsNot(cloned.value, value)
        self.assertIs(cloned.value[0], cloned)
        self.assertEqual(str(cloned), str(token))

    def test_token_value_in_interactive_parser_copy(self):
        parser = Lark('start: PAYLOAD\n%declare PAYLOAD', parser='lalr')
        original = parser.parse_interactive('')
        original.feed_token(Token('PAYLOAD', {'items': [1]}))
        cloned = original.copy()

        original_tree = original.feed_eof()
        cloned_tree = cloned.feed_eof()
        cloned_tree.children[0].value['items'].append(2)
        self.assertEqual(original_tree.children[0].value, {'items': [1]})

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


if __name__ == '__main__':
    main()
