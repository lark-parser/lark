"""This module implements useful building blocks for the Earley parser
"""


class _ItemState:
    "Precomputed rule-position metadata shared across Earley chart columns."

    __slots__ = ('rule', 'ptr', 's', 'is_complete', 'expect', 'previous', 'base_hash', 'next_state')

    def __init__(self, rule, ptr, intern_sym=None, next_state=None):
        expansion = rule.expansion
        exp_len = len(expansion)
        is_complete = exp_len == ptr
        self.rule = rule
        self.ptr = ptr
        self.is_complete = is_complete
        if is_complete:
            s = intern_sym.setdefault(rule.origin, rule.origin) if intern_sym is not None else rule.origin
            expect = None
        else:
            s = (rule, ptr)
            exp = expansion[ptr]
            expect = intern_sym.setdefault(exp, exp) if intern_sym is not None else exp
        self.s = s
        self.expect = expect
        self.previous = expansion[ptr - 1] if ptr > 0 and exp_len else None
        self.base_hash = hash((s, rule))
        self.next_state = next_state


def build_rule_states(rule, intern_sym=None):
    exp_len = len(rule.expansion)
    states = [None] * (exp_len + 1)
    nxt = None
    for ptr in range(exp_len, -1, -1):
        nxt = states[ptr] = _ItemState(rule, ptr, intern_sym, nxt)
    return tuple(states)


_item_new = object.__new__


class Item:
    "An Earley Item, the atom of the algorithm."

    __slots__ = ('s', 'rule', 'ptr', 'start', 'is_complete', 'expect', 'previous', 'node', '_hash', '_state')
    def __init__(self, rule, ptr, start):
        self._state = None
        self.is_complete = len(rule.expansion) == ptr
        self.rule = rule    # rule
        self.ptr = ptr      # ptr
        self.start = start  # j
        self.node = None    # w
        if self.is_complete:
            self.s = rule.origin
            self.expect = None
            self.previous = rule.expansion[ptr - 1] if ptr > 0 and len(rule.expansion) else None
        else:
            self.s = (rule, ptr)
            self.expect = rule.expansion[ptr]
            self.previous = rule.expansion[ptr - 1] if ptr > 0 and len(rule.expansion) else None
        self._hash = hash((self.s, self.rule)) ^ (self.start * 1000003)

    @staticmethod
    def from_state(state, start):
        item = _item_new(Item)
        item._state = state
        item.rule = state.rule
        item.ptr = state.ptr
        item.start = start
        item.is_complete = state.is_complete
        item.s = state.s
        item.expect = state.expect
        item.previous = state.previous
        item.node = None
        item._hash = state.base_hash ^ (start * 1000003)
        return item

    def copy(self):
        if self._state is not None:
            return Item.from_state(self._state, self.start)
        return Item(self.rule, self.ptr, self.start)

    def advance(self):
        state = self._state
        if state is not None and state.next_state is not None:
            ns = state.next_state
            start = self.start
            item = _item_new(Item)
            item._state = ns
            item.rule = ns.rule
            item.ptr = ns.ptr
            item.start = start
            item.is_complete = ns.is_complete
            item.s = ns.s
            item.expect = ns.expect
            item.previous = ns.previous
            item.node = None
            item._hash = ns.base_hash ^ (start * 1000003)
            return item
        return Item(self.rule, self.ptr + 1, self.start)

    def __eq__(self, other):
        if self is other:
            return True
        if type(other) is not Item:
            return self.s == other.s and self.start == other.start and self.rule == other.rule
        st = self._state
        ost = other._state
        if st is not None and ost is not None:
            return self.start == other.start and (st is ost or (st.ptr == ost.ptr and st.rule == ost.rule))
        return self.ptr == other.ptr and self.start == other.start and self.rule == other.rule

    def __hash__(self):
        return self._hash

    def __repr__(self):
        before = ( expansion.name for expansion in self.rule.expansion[:self.ptr] )
        after = ( expansion.name for expansion in self.rule.expansion[self.ptr:] )
        symbol = "{} ::= {}* {}".format(self.rule.origin.name, ' '.join(before), ' '.join(after))
        return '%s (%d)' % (symbol, self.start)


# class TransitiveItem(Item):
#   ...   # removed at commit 4c1cfb2faf24e8f8bff7112627a00b94d261b420
