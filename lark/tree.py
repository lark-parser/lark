import sys
from copy import deepcopy

from typing import Dict, List, Callable, Iterator, Union, Optional, Generic, TypeVar, TYPE_CHECKING

from .lexer import Token
from .utils import dfs_expand, dfs_postorder

if TYPE_CHECKING:
    from .lexer import TerminalDef
    try:
        import rich
    except ImportError:
        pass
    from typing import Literal

###{standalone

class Meta:

    empty: bool
    line: int
    column: int
    start_pos: int
    end_line: int
    end_column: int
    end_pos: int
    orig_expansion: 'List[TerminalDef]'
    match_tree: bool

    def __init__(self):
        self.empty = True


_Leaf_T = TypeVar("_Leaf_T")
Branch = Union[_Leaf_T, 'Tree[_Leaf_T]']


class Tree(Generic[_Leaf_T]):
    """The main tree class.

    Creates a new tree, and stores "data" and "children" in attributes of the same name.
    Trees can be hashed and compared.

    Parameters:
        data: The name of the rule or alias
        children: List of matched sub-rules and terminals
        meta: Line & Column numbers (if ``propagate_positions`` is enabled).
            Attributes: line, column, end_line, end_column, start_pos, end_pos,
            container_line, container_column, container_end_line, container_end_column.
            container_* attributes consider all symbols, including those that have been inlined in the tree.
            For example, in the rule 'a: _A B _C', the regular attributes will mark the start and end of B,
            but the container_* attributes will also include _A and _C in the range. However, rules that
            contain 'a' will consider it in full, including _A and _C for all attributes.
    """

    data: str
    children: 'List[Branch[_Leaf_T]]'

    def __init__(self, data: str, children: 'List[Branch[_Leaf_T]]', meta: Optional[Meta]=None) -> None:
        self.data = data
        self.children = children
        self._meta = meta

    @property
    def meta(self) -> Meta:
        if self._meta is None:
            self._meta = Meta()
        return self._meta

    def __repr__(self):
        return 'Tree(%r, %r)' % (self.data, self.children)

    __match_args__ = ("data", "children")

    def _pretty_label(self):
        return self.data

    def _pretty(self, level, indent_str):
        def _children(node):
            if isinstance(node, Tree) and not (
                len(node.children) == 1 and not isinstance(node.children[0], Tree)
            ):
                return node.children
            return ()

        for node, depth in dfs_expand(self, _children, start_depth=level):
            if isinstance(node, Tree):
                yield f'{indent_str*depth}{node._pretty_label()}'
                if len(node.children) == 1 and not isinstance(node.children[0], Tree):
                    yield f'\t{node.children[0]}\n'
                else:
                    yield '\n'
            else:
                yield f'{indent_str*depth}{node}\n'

    def pretty(self, indent_str: str='  ') -> str:
        """Returns an indented string representation of the tree.

        Great for debugging.
        """
        return ''.join(self._pretty(0, indent_str))

    def __rich__(self, parent:Optional['rich.tree.Tree']=None) -> 'rich.tree.Tree':
        """Returns a tree widget for the 'rich' library.

        Example:
            ::
                from rich import print
                from lark import Tree

                tree = Tree('root', ['node1', 'node2'])
                print(tree)
        """
        return self._rich(parent)

    def _rich(self, parent):
        if parent:
            root = parent.add(f'[bold]{self.data}[/bold]')
        else:
            import rich.tree
            root = rich.tree.Tree(self.data)

        def _expand(item):
            node, rich_node = item
            children = []
            for c in node.children:
                if isinstance(c, Tree):
                    children.append((c, rich_node.add(f'[bold]{c.data}[/bold]')))
                else:
                    rich_node.add(f'[green]{c}[/green]')
            return children

        for _ in dfs_expand((self, root), _expand):
            pass
        return root

    def __eq__(self, other):
        def _expand_pair(pair):
            a, b = pair
            if (
                a is not b
                and isinstance(a, Tree)
                and isinstance(b, Tree)
                and (
                    type(a.children) is type(b.children)
                    or (isinstance(a.children, list) and isinstance(b.children, list))
                )
            ):
                return list(zip(a.children, b.children))
            return ()

        for (a, b), _ in dfs_expand((self, other), _expand_pair):
            if a is b:
                continue
            if isinstance(a, Tree) and isinstance(b, Tree):
                if a.data != b.data or len(a.children) != len(b.children):
                    return False
                if not (
                    type(a.children) is type(b.children)
                    or (isinstance(a.children, list) and isinstance(b.children, list))
                ) and a.children != b.children:
                    return False
            elif isinstance(a, Tree):
                try:
                    if a.data != b.data or a.children != b.children:
                        return False
                except AttributeError:
                    return False
            elif a != b:
                return False
        return True

    def __ne__(self, other):
        return not (self == other)

    def __hash__(self) -> int:
        memo: Dict[int, int] = {}
        for node in dfs_postorder(
            self,
            lambda n: [c for c in n.children if isinstance(c, Tree)],
            dedup=True,
            detect_cycles=True,
        ):
            child_hashes = tuple(
                memo[id(c)] if isinstance(c, Tree) else hash(c) for c in node.children
            )
            memo[id(node)] = hash((node.data, child_hashes))
        return memo[id(self)]

    def iter_subtrees(self) -> 'Iterator[Tree[_Leaf_T]]':
        """Depth-first iteration.

        Iterates over all the subtrees, never returning to the same node twice (Lark's parse-tree is actually a DAG).
        """
        queue = [self]
        subtrees = dict()
        for subtree in queue:
            subtrees[id(subtree)] = subtree
            queue += [c for c in reversed(subtree.children)
                      if isinstance(c, Tree) and id(c) not in subtrees]

        del queue
        return reversed(list(subtrees.values()))

    def iter_subtrees_topdown(self):
        """Breadth-first iteration.

        Iterates over all the subtrees, return nodes in order like pretty() does.
        """
        for node, _ in dfs_expand(self, lambda n: n.children if isinstance(n, Tree) else ()):
            if isinstance(node, Tree):
                yield node

    def find_pred(self, pred: 'Callable[[Tree[_Leaf_T]], bool]') -> 'Iterator[Tree[_Leaf_T]]':
        """Returns all nodes of the tree that evaluate pred(node) as true."""
        return filter(pred, self.iter_subtrees())

    def find_data(self, data: str) -> 'Iterator[Tree[_Leaf_T]]':
        """Returns all nodes of the tree whose data equals the given data."""
        return self.find_pred(lambda t: t.data == data)

###}

    def find_token(self, token_type: str) -> Iterator[_Leaf_T]:
        """Returns all tokens whose type equals the given token_type.

        This is a recursive function that will find tokens in all the subtrees.

        Example:
            >>> term_tokens = tree.find_token('TERM')
        """
        return self.scan_values(lambda v: isinstance(v, Token) and v.type == token_type)

    def expand_kids_by_data(self, *data_values):
        """Expand (inline) children with any of the given data values. Returns True if anything changed"""
        changed = False
        for i in range(len(self.children)-1, -1, -1):
            child = self.children[i]
            if isinstance(child, Tree) and child.data in data_values:
                self.children[i:i+1] = child.children
                changed = True
        return changed


    def scan_values(self, pred: 'Callable[[Branch[_Leaf_T]], bool]') -> Iterator[_Leaf_T]:
        """Return all values in the tree that evaluate pred(value) as true.

        This can be used to find all the tokens in the tree.

        Example:
            >>> all_tokens = tree.scan_values(lambda v: isinstance(v, Token))
        """
        root: Branch[_Leaf_T] = self
        for node, _ in dfs_expand(root, lambda n: n.children if isinstance(n, Tree) else ()):
            if not isinstance(node, Tree) and pred(node):
                yield node

    def __deepcopy__(self, memo):
        return type(self)(self.data, deepcopy(self.children, memo), meta=self._meta)

    def copy(self) -> 'Tree[_Leaf_T]':
        return type(self)(self.data, self.children)

    def set(self, data: str, children: 'List[Branch[_Leaf_T]]') -> None:
        self.data = data
        self.children = children


ParseTree = Tree['Token']


class SlottedTree(Tree):
    __slots__ = 'data', 'children', 'rule', '_meta'


def pydot__tree_to_png(tree: Tree, filename: str, rankdir: 'Literal["TB", "LR", "BT", "RL"]'="LR", **kwargs) -> None:
    graph = pydot__tree_to_graph(tree, rankdir, **kwargs)
    graph.write_png(filename)


def pydot__tree_to_dot(tree: Tree, filename, rankdir="LR", **kwargs):
    graph = pydot__tree_to_graph(tree, rankdir, **kwargs)
    graph.write(filename)


def pydot__tree_to_graph(tree: Tree, rankdir="LR", **kwargs):
    """Creates a colorful image that represents the tree (data+children, without meta)

    Possible values for `rankdir` are "TB", "LR", "BT", "RL", corresponding to
    directed graphs drawn from top to bottom, from left to right, from bottom to
    top, and from right to left, respectively.

    `kwargs` can be any graph attribute (e. g. `dpi=200`). For a list of
    possible attributes, see https://www.graphviz.org/doc/info/attrs.html.
    """

    import pydot  # type: ignore[import-not-found]
    graph = pydot.Dot(graph_type='digraph', rankdir=rankdir, **kwargs)

    i = [0]

    def new_leaf(leaf):
        node = pydot.Node(i[0], label=repr(leaf))
        i[0] += 1
        graph.add_node(node)
        return node

    def _to_pydot(subtree):
        color = hash(subtree.data) & 0xffffff
        color |= 0x808080

        subnodes = [_to_pydot(child) if isinstance(child, Tree) else new_leaf(child)
                    for child in subtree.children]
        node = pydot.Node(i[0], style="filled", fillcolor="#%x" % color, label=subtree.data)
        i[0] += 1
        graph.add_node(node)

        for subnode in subnodes:
            graph.add_edge(pydot.Edge(node, subnode))

        return node

    _to_pydot(tree)
    return graph
