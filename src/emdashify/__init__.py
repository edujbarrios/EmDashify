"""EmDashify: small, predictable em dash conversion."""
from .core import EM_DASH, ConversionReport, analyze, check, convert, convert_file, reverse
from .inplace import convert_in_place
from .word import check_docx, convert_docx

__version__ = "0.5.0"

__all__ = ["ConversionReport", "analyze", "reverse", "EM_DASH", "check", "convert", "convert_file", "convert_in_place", "check_docx", "convert_docx", "__version__"]
