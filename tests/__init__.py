"""Tests for Hydrolog library.

The reference corpus (:mod:`tests.contract.test_reference_corpus`) compares floats to
1e-12 and written files byte for byte, but OpenBLAS picks its kernels by the processor,
and another kernel rounds a matrix product differently: the cascade's ``expm`` and the
balances of ``route cascade`` and ``route network`` move by about 1e-11, and the digits
of the files they write. On x86-64, every test run and every recording of the corpus
therefore takes the Haswell kernels (the corpus's, and any processor with AVX2 runs
them) on one thread. OpenBLAS reads the variables when NumPy and SciPy load it, so they
are set here: the package is imported before ``tests.conftest`` under pytest and before
the corpus module run with ``python -m``, each of which imports NumPy.
"""

import os
import platform

if platform.machine().lower() in {"x86_64", "amd64"}:
    os.environ["OPENBLAS_CORETYPE"] = "Haswell"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
