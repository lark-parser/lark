from lark.ast_utils import camel_to_snake


def test_camel_to_snake_with_acronyms():
    assert camel_to_snake("HTTPServer") == "http_server"
    assert camel_to_snake("XMLParser") == "xml_parser"
    assert camel_to_snake("CodeBlock") == "code_block"
    assert camel_to_snake("already_snake") == "already_snake"
