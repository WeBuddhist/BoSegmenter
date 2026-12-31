"""Cuts a Tibetan text into segments. This is the function to use:

    from BoSegmenter import segment

    segments = segment(text, mode="botok+rules")
"""
from .workflow import segment

__all__ = ["segment"]
