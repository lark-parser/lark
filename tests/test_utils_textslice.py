import pytest

from lark.utils import TextSlice


@pytest.mark.parametrize(
    ("text", "start", "end"),
    [
        ("hello", 0, 10),
        ("hello", 10, None),
        ("hello", 0, -10),
    ],
)
def test_textslice_rejects_out_of_bounds(text, start, end):
    with pytest.raises(AssertionError):
        TextSlice(text, start, end)


def test_textslice_accepts_boundary_indices():
    text = "hello"
    assert len(TextSlice(text, 0, len(text))) == len(text)
    assert len(TextSlice(text, len(text), None)) == 0
    assert len(TextSlice(text, 0, -len(text))) == 0
