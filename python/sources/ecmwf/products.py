# -*- coding: utf-8 -*-
"""ECMWF 产品定义已全部迁至 config/settings.json 的 products 段（唯一来源）。

本模块保留空实现：sources/ecmwf/__init__.py 仍导入它以维持「导入即注册」结构；
产品注册由 core.spec.activate() 在源包导入完成后，从 settings.json 读取并执行
（重名报错、引用悬空报错、填色层校验）。需要新增/修改产品，直接编辑 settings.json。
"""
