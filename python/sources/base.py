# -*- coding: utf-8 -*-
"""数据源插头：编排层只认这个接口，不认 GRIB / ATCF / 各家请求语法。

接入新数据源 = 在 `sources/<name>/` 实现一个 SourceAdapter 并注册进 registry。
`core/` 不需要知道有几种数据、用什么文件格式、单位怎么换算。
"""
from abc import ABC, abstractmethod


class SourceAdapter(ABC):
    """一次出图只激活一个适配器；跨数据源叠图被禁止（网格与时次不可比）。"""

    name = ""
    display_name = ""          # 标题里的模式名
    png_prefix = ""            # 输出文件名前缀
    resols = ()                # 该源支持的分辨率编码
    resol_labels = {}          # 分辨率 → 中文标签
    default_resol = ""

    # 时效口径：各源自定，不跨源统一（capabilities 逐源下发）
    default_step = 24          # 不传 step 时的默认时效
    step_interval = 3          # 批量时效（steps/stepRange）的默认步长
    max_step = None            # 该源官方支持的最长时效；None=代码层不设限

    def resol_label(self, resol):
        return self.resol_labels.get(resol, resol)

    @abstractmethod
    def make_client(self, resol, mirror=None):
        """返回该源的下载客户端；mirror 是可选镜像（EC 有 azure/aws，GFS 忽略）。

        离线模式由编排层传 None，这里不会被调用。
        """

    @abstractmethod
    def load_field(self, field, step, resol, data_root, area,
                   client, refresh, force_init):
        """加载一个字段，返回 (数据对象, (起报日期, 起报小时))。

        数据对象通常是已换算单位、已裁剪区域的 xarray.DataArray；
        也可以是路径列表等非网格对象（如 ATCF 热带气旋路径）。
        下载/缓存/单位换算/裁剪全部由适配器内部决定。
        """

    @abstractmethod
    def describe_extra(self):
        """--describe 里该源专属的说明（降水口径、数据通道等）。"""
