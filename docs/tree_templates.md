# Tree Templates

The `lark.tree_templates` module lets you find and rewrite parts of a parse tree by writing patterns in the language you are parsing, instead of building `Tree` objects by hand.

A **template** is a parse tree in which some nodes are **variables**. A variable matches any subtree. You can use templates to:

- **match** a tree against a pattern, and get the subtrees the variables matched
- **search** a tree for every place where a pattern appears
- **apply** subtrees to the variables, to build a new tree
- **translate** every occurrence of one pattern into another

For a complete program, see the [Python 3 to Python 2 example](https://github.com/lark-parser/lark/blob/master/examples/advanced/py3to2.py).

## Preparing your grammar

By default, a variable is a node named `var` whose first child is a string that begins with `$`. So your grammar needs to accept variables wherever you want to use them, and name those alternatives `var`.

This calculator grammar allows a variable anywhere a number can appear:

```python
from lark import Lark
from lark.tree_templates import TemplateConf, TemplateTranslator

grammar = r"""
start: sum

?sum: product
    | sum "+" product   -> add
    | sum "-" product   -> sub

?product: atom
    | product "*" atom  -> mul
    | product "/" atom  -> div

?atom: NUMBER           -> number
    | TEMPLATE_VAR      -> var
    | "(" sum ")"

TEMPLATE_VAR: "$" NAME

%import common.CNAME    -> NAME
%import common.NUMBER
%import common.WS
%ignore WS
"""

parser = Lark(grammar, parser='lalr', start=['start', 'sum'])
```

The extra start symbol, `sum`, lets a template describe a single expression rather than a whole input.

## Creating templates

`TemplateConf` takes the function that turns a string into a tree. Calling the configuration with a string (or with a tree) creates a template:

```python
def parse_template(text):
    return parser.parse(text, start='sum')

template = TemplateConf(parse=parse_template)

addition = template('$x + $y')
```

The `parse` function is used for every string you give to the template, including strings passed to `match()` and `search()`.

## Matching

`match()` returns a dictionary from variable names (without the `$`) to the subtrees they matched, or `None` if the tree doesn't match:

```python
result = addition.match(parser.parse('1 + 2 * 3', start='sum'))
print(result['x'])   # Tree('number', [Token('NUMBER', '1')])
print(result['y'].data)   # mul

print(addition.match('4 - 5'))   # None
```

The whole tree must match the template. If a variable appears more than once, all of its occurrences must match equal subtrees:

```python
doubled = template('$x + $x')

assert doubled.match('7 + 7') is not None
assert doubled.match('7 + 8') is None
```

## Searching

`search()` looks at every subtree, and yields each one that matches together with its variables:

```python
tree = parser.parse('(1 + 2) * (3 + 4)', start='start')

for subtree, variables in addition.search(tree):
    print(variables['x'].children[0], variables['y'].children[0])
```

## Applying variables

`apply_vars()` does the opposite of matching: it returns a copy of the template with each variable replaced by the tree you give for it.

```python
swapped = template('$y + $x')

found = addition.match('1 + 2')
new_tree = swapped.apply_vars(found)   # the tree for "2 + 1"
```

A variable with no value raises `lark.exceptions.MissingVariableError`.

## Translating

`TemplateTranslator` takes a dictionary of `{pattern: replacement}` templates, and rewrites every match in a tree:

```python
translator = TemplateTranslator({
    template('$x * 2'): template('$x + $x'),
    template('$x / 1'): template('$x'),
})

tree = parser.parse('(5 / 1) * 2', start='start')
translated = translator.translate(tree)

assert translated == parser.parse('5 + 5', start='start')
```

Keep in mind:

- `translate()` modifies the tree you pass to it, and also returns it.
- The translations are applied in order, each one once over the whole tree.
- A variable can only match a tree, not a token. If a variable could line up with a token, `TypeError` is raised.

To turn the translated tree back into text, see `lark.reconstruct.Reconstructor`, as used in the [Python 3 to Python 2 example](https://github.com/lark-parser/lark/blob/master/examples/advanced/py3to2.py).

## Custom variables

If `$name` doesn't suit your language, subclass `TemplateConf` and override `test_var()`. It receives a tree node, and returns the variable's name if the node is a variable, or `None` otherwise:

```python
class UpperCaseVars(TemplateConf):
    """Treats ?X as a variable named X"""

    def test_var(self, node):
        if isinstance(node, str):
            return node[1:] if node.startswith('?') else None
        if node.data == 'var':
            return self.test_var(node.children[0])
        return None
```

The grammar must accept the new syntax too; here that means `TEMPLATE_VAR: "?" NAME`.

## API reference

See [API Reference](classes.html#tree-templates).
