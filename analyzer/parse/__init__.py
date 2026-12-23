"""Reading the C++ code with libclang into the model."""

from analyzer.parse.run import parse_project
from analyzer.parse.tu import ParseError

__all__ = ["ParseError", "parse_project"]
