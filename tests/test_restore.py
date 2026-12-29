import pytest

from BoSegmenter.restore import cut_original


@pytest.mark.parametrize("raw, cuts, want", [
    ("ཀ་ཁ།\nག་ང་།\n\nཅ།", {2, 4}, ["ཀ་ཁ།\n", "ག་ང་།\n\n", "ཅ།"]),            # line breaks
    ("ཀ་\nཁ། ག།", {2}, ["ཀ་\nཁ། ", "ག།"]),                                      # line break inside a segment
    ("ཀ།ཁ།  ག། །ང།", {1, 2, 3}, ["ཀ།", "ཁ།  ", "ག། །", "ང།"]),                  # missing and double spaces
    ("ཀ། །༄༅། །ཁ།", {1}, ["ཀ། །", "༄༅། །ཁ།"]),                                 # opening mark mid-text
    ("ཀ་༄༅། །ཁ།", {1}, ["ཀ་", "༄༅། །ཁ།"]),
    ("ཀ།། ༈ །། ཁ།", {1}, ["ཀ།། ", "༈ །། ཁ།"]),
    ("༄༅། །ཀ། ། ༈", set(), ["༄༅། །ཀ། ། ༈"]),                                    # marks at both ends stay
    ("ཀ་༡༢ཁ། ༣་ག།", {2}, ["ཀ་༡༢ཁ། ", "༣་ག།"]),                                 # Tibetan digits (༡༢ཁ is one unit)
    ("ཀ། 1. ཁ། (ག) ང།", {1, 2, 3}, ["ཀ། ", "1. ཁ། ", "(ག) ", "ང།"]),           # other digits and brackets
    ("ཀ༔ཁ༔\r\n\tག༔", {1, 2}, ["ཀ༔", "ཁ༔\r\n\t", "ག༔"]),
    ("  ཀ་ཁ། \n", set(), ["  ཀ་ཁ། \n"]),                                       # no cuts at all
    ("", set(), [""]),
])
def test_cuts(raw, cuts, want):
    got = cut_original(raw, cuts)
    assert got == want and "".join(got) == raw


@pytest.mark.parametrize("cuts", [{0}, {3}, {-1}, {9}, {"1"}, {True}])
def test_cut_outside_the_text_is_an_error(cuts):
    with pytest.raises(ValueError):
        cut_original("ཀ་ཁ་ག།", cuts)
