"""Daftar B yang sudah jadi. Dipakai evaluation/run_eval.py dan API, supaya keduanya menjalankan kode yang sama."""

from pipeline.b0 import B0
from pipeline.b1 import B1
from pipeline.b2 import B2
from pipeline.b3 import B3
from pipeline.b3.chunking import B3Heading, B3Hierarchical
from pipeline.b4 import B4, B4Fixed, B4NoRetry
from pipeline.b5 import B5
from pipeline.b6 import B6, B6NoTools

STAGES = {cls.name: cls for cls in (B0, B1, B2, B3, B4, B5, B6)}

# Varian khusus ablation: bisa dijalankan evaluation/run_eval.py, tetapi tidak ditawarkan di API.
ABLATIONS = {cls.name: cls for cls in (B3Heading, B3Hierarchical, B4Fixed, B4NoRetry, B6NoTools)}
