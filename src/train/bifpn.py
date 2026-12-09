#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""BiFPN 3-level neck（EfficientDet, Tan et al. 2020），替换 YOLOv8 的 PAFPN。

双向特征融合（top-down + bottom-up）+ fast normalized fusion 可学习加权。
P3/P4/P5 三层，逐层通道（YOLOv8s: 128/256/512），输出匹配 Detect 头。
"""
from collections import OrderedDict

import torch
import torch.nn as nn
import torch.nn.functional as F


def Conv(ch_in, ch_out, k=1, s=1):
    """Conv + BN + SiLU（YOLOv8 风格，SiLU 即 EfficientDet 的 Swish）。"""
    return nn.Sequential(OrderedDict([
        ("conv", nn.Conv2d(ch_in, ch_out, k, s, k // 2, bias=False)),
        ("bn", nn.BatchNorm2d(ch_out)),
        ("act", nn.SiLU(inplace=True)),
    ]))


class Fuse(nn.Module):
    """Fast normalized fusion：ReLU 后的可学习权重做加权求和，再接 1x1 conv。"""

    def __init__(self, n, ch):
        super().__init__()
        self.w = nn.Parameter(torch.ones(n), requires_grad=True)
        self.eps = 1e-4
        self.conv = Conv(ch, ch)

    def forward(self, *xs):
        w = F.relu(self.w)
        w = w / (w.sum() + self.eps)
        fused = sum(wi * xi for wi, xi in zip(w, xs))
        return self.conv(fused)


class BiFPN3(nn.Module):
    """3-level BiFPN。输入/输出均为 [P3, P4, P5]（stride 8/16/32）。"""

    def __init__(self, channels=(128, 256, 512)):
        super().__init__()
        c0, c1, c2 = channels

        # ---- top-down 路径（P5 -> P3）----
        self.p5_td = Conv(c2, c2)
        self.p4_td = Fuse(2, c1)
        self.p3_td = Fuse(2, c0)

        # ---- bottom-up 路径（P3 -> P5）----
        self.p3_out = Fuse(2, c0)
        self.p4_out = Fuse(3, c1)
        self.p5_out = Fuse(3, c2)

        # 上采样（top-down 用，先降通道再上采样，保证融合时通道一致）
        self.up_c2_to_c1 = nn.Sequential(Conv(c2, c1, 1), nn.Upsample(scale_factor=2, mode="nearest"))
        self.up_c1_to_c0 = nn.Sequential(Conv(c1, c0, 1), nn.Upsample(scale_factor=2, mode="nearest"))
        # 下采样（bottom-up 用，stride 2）
        self.down_c0_to_c1 = Conv(c0, c1, 3, 2)
        self.down_c1_to_c2 = Conv(c1, c2, 3, 2)

    def forward(self, x):
        p3, p4, p5 = x

        # top-down
        p5_td = self.p5_td(p5)
        p4_td = self.p4_td(p4, self.up_c2_to_c1(p5_td))
        p3_td = self.p3_td(p3, self.up_c1_to_c0(p4_td))

        # bottom-up
        p3_out = self.p3_out(p3, p3_td)
        p4_out = self.p4_out(p4, p4_td, self.down_c0_to_c1(p3_out))
        p5_out = self.p5_out(p5, p5_td, self.down_c1_to_c2(p4_out))

        return [p3_out, p4_out, p5_out]


if __name__ == "__main__":
    torch.manual_seed(0)
    neck = BiFPN3()
    x = (torch.randn(1, 128, 80, 80), torch.randn(1, 256, 40, 40), torch.randn(1, 512, 20, 20))
    o0, o1, o2 = neck(x)
    print("输出形状:", tuple(o0.shape), tuple(o1.shape), tuple(o2.shape))
    assert o0.shape == (1, 128, 80, 80) and o1.shape == (1, 256, 40, 40) and o2.shape == (1, 512, 20, 20)
    n_params = sum(p.numel() for p in neck.parameters())
    print("参数量: %.3f M" % (n_params / 1e6))
    print("OK：BiFPN 前向形状正确")
