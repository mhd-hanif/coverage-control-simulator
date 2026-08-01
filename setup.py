"""Compatibility shim.

All packaging metadata now lives in ``pyproject.toml``. This file exists only
so that legacy ``python setup.py`` invocations and older tooling keep working;
do not add configuration here.
"""

from setuptools import setup

setup()
