"""Compatibility re-export for the migrated wordfreq core package.

The original `jakewordfreq.core` exposed tokenize/frequencies/load_stopwords
from `core/counts.py`; this module keeps that import surface inside pykit.
"""

from .wordfreq_counts import frequencies, load_stopwords, tokenize
from .wordfreq_render import render_table

__all__ = ["frequencies", "load_stopwords", "tokenize", "render_table"]
