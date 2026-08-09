# -*- coding: utf-8 -*-
"""解析器包：导入各网盘解析器以触发注册"""

from . import (
    aliyun,
    quark,
    uc,
    cloud189,
    yun139,
    pan123,
    guangya,
    feijipan,
    lanzou,
    ilanzou,
)
from .base import BaseParser, ParseResult
from .registry import (
    register_parser, get_parser, list_parsers, auto_detect,
)

__all__ = [
    "BaseParser", "ParseResult", "register_parser", "get_parser",
    "list_parsers", "auto_detect",
]
