# -*- coding: utf-8 -*-
"""GFS 数据源：导入即注册字段 / 图层 / 产品，并暴露 SourceAdapter。"""
from . import fields, styles, products  # noqa: F401  导入即注册
from .adapter import ADAPTER

__all__ = ["ADAPTER"]
