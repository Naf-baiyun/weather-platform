# -*- coding: utf-8 -*-
"""派生字段的物理换算：开放数据没给、但可由已下载要素严格反算的量。

只放公式，不碰取数、缓存和绘图；编排层保证依赖字段已按同一时次加载。
跨源共用的公式（风速合成、变温、水汽通量）在 sources/shared/derive.py。
"""


def precipitation_amount(fields):
    """时段降水量（mm）= 当前时效累积量 − 前一时效累积量。

    IFS 开放数据的 tp 是 `stepType=accum, startStep=0`，即从起报一直累积到
    该时效，不是「过去 6 小时」的独立时段量，所以必须做时效差分才能代表
    一个时段内的降水。数值噪声可能产生极小负值，截断为 0。
    """
    return (fields["tp"] - fields["tp_t0"]).clip(min=0.0)


def precipitation_rate(window_hours):
    """生成「时段降水量 → 平均小时雨强（mm/h）」的派生函数。

    开放数据最小累积步长是 3 小时，无法给出真正的 1 小时降水；
    产品名与色标标签都写明「最近 N 小时平均」，避免把平均雨强误读成瞬时雨强。
    """
    if window_hours <= 0:
        raise ValueError(f"降水差分窗口必须为正整数小时，收到 {window_hours}")
    hours = float(window_hours)

    def _calc(fields):
        return fields["tp_interval"] / hours
    return _calc
