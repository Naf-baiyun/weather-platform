# -*- coding: utf-8 -*-
"""--capabilities 命令测试：验证能力快照的结构与关键字段。

运行方式（任选其一）：
    python tests/test_capabilities.py
    python -m unittest tests.test_capabilities -v

测试通过子进程调用 `python plot.py --capabilities`，不依赖任何网络，
只校验 Python 端注册表 / settings.json 派生出的能力数据。
"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

PYTHON_ROOT = Path(__file__).resolve().parents[1]
PLOT_CLI = PYTHON_ROOT / "plot.py"


def run_capabilities():
    """执行 `python plot.py --capabilities`，返回 (退出码, 解析后的 dict)。

    当前 stdout 即纯压缩 JSON；兼容历史格式（CAPABILITIES= 前缀）。
    """
    proc = subprocess.run(
        [sys.executable, str(PLOT_CLI), "--capabilities"],
        capture_output=True, text=True, encoding="utf-8", cwd=PYTHON_ROOT,
    )
    stdout = (proc.stdout or "").strip()
    idx = stdout.find("{")
    if idx < 0:
        raise AssertionError(
            f"stdout 中未找到 JSON\nstdout={stdout!r}\nstderr={proc.stderr!r}")
    return proc.returncode, json.loads(stdout[idx:])


class CapabilitiesTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.code, cls.caps = run_capabilities()

    def test_exit_code_zero(self):
        self.assertEqual(self.code, 0)

    def test_sources(self):
        sources = {s["id"]: s for s in self.caps["sources"]}
        self.assertIn("ecmwf", sources)
        self.assertIn("gfs", sources)
        self.assertEqual(sources["ecmwf"]["resolutions"], ["0p1", "0p25"])
        self.assertEqual(sources["gfs"]["resolutions"], ["0p25"])
        self.assertEqual(sources["ecmwf"]["defaultResolution"], "0p25")
        self.assertEqual(sources["ecmwf"]["resolutionLabels"]["0p1"], "0.1°")
        # 时效口径逐源自定：EC 官方 3h 步长到 +144h；GFS 到 +384h
        self.assertEqual(sources["ecmwf"]["defaultStep"], 24)
        self.assertEqual(sources["ecmwf"]["stepInterval"], 3)
        self.assertEqual(sources["ecmwf"]["maxStep"], 144)
        self.assertEqual(sources["gfs"]["defaultStep"], 24)
        self.assertEqual(sources["gfs"]["stepInterval"], 3)
        self.assertEqual(sources["gfs"]["maxStep"], 384)
        for source in sources.values():
            self.assertTrue(source["name"], "机构显示名不能为空")

    def test_areas(self):
        areas = {a["id"]: a["name"] for a in self.caps["areas"]}
        self.assertIn("china", areas)
        self.assertEqual(areas["china"], "中国")
        self.assertIn("guangdong", areas)

    def test_products(self):
        layers = {p["type"]: p for p in self.caps["products"]}
        self.assertEqual(set(layers), {"map", "ensemble", "point_series"})

        # 地图层：按机构分组的预置产品
        map_sources = {s["name"]: s["items"] for s in layers["map"]["sources"]}
        self.assertIn("ecmwf", map_sources)
        self.assertIn("gfs", map_sources)
        ecmwf = {p["id"]: p for p in map_sources["ecmwf"]}
        self.assertIn("t2m", ecmwf)
        t2m = ecmwf["t2m"]
        self.assertTrue(t2m["title"], "产品中文名不能为空")
        self.assertTrue(t2m["family"], "产品应带色标族（palette），供前端色标条使用")
        self.assertIsInstance(t2m["minStep"], int)
        self.assertGreaterEqual(t2m["minStep"], 0)
        self.assertTrue(t2m["layers"], "产品至少关联一个图层")
        self.assertGreater(len(map_sources["gfs"]), 0)

        # 单站集合层：只能选 ens_* 要素（ecmwf 有，gfs 无）
        ens_sources = {s["name"]: s["items"] for s in layers["ensemble"]["sources"]}
        self.assertIn("ens_t2m", ens_sources["ecmwf"])
        self.assertIn("ens_tp", ens_sources["ecmwf"])
        self.assertEqual(
            [e for e in ens_sources["ecmwf"] if not e.startswith("ens_")], [])

        # 单站确定性时序层：非 ens_* 要素，且产品名/图层名/字段名都可作为要素
        series_sources = {s["name"]: s["items"] for s in layers["point_series"]["sources"]}
        self.assertIn("t2m", series_sources["ecmwf"])
        self.assertNotIn("ens_t2m", series_sources["ecmwf"])
        self.assertGreater(len(series_sources["ecmwf"]), len(map_sources["ecmwf"]),
                           "确定性要素应包含产品名+图层名+字段名，多于产品数")

    def test_param_defaults(self):
        caps = self.caps
        self.assertEqual(caps["basemaps"], ["10m", "50m", "110m"])
        self.assertEqual(caps["dpi"], {"default": 150, "min": 50, "max": 600})
        self.assertEqual(caps["members"], {"default": 50, "min": 2, "max": 50})
        self.assertEqual(caps["gifInterval"]["default"], 600)
        self.assertEqual(caps["plotTypes"], ["ensemble", "point_series"])
        self.assertEqual(caps["basins"], ["w", "e", "l", "s", "p", "all"])

    def test_no_unified_step_or_mirror(self):
        """时效口径已下沉到 sources[*]，镜像由各适配器内置，快照不再统一暴露。"""
        self.assertNotIn("step", self.caps)
        self.assertNotIn("stepInterval", self.caps)
        self.assertNotIn("mirror", self.caps)


if __name__ == "__main__":
    unittest.main(verbosity=2)
