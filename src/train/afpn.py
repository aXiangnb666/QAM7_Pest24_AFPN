#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""AFPN 3-level neck，从官方 gyyang23/AFPN 移植（YOLOv5 版 yolov5_afpn.py → YOLOv8 3-level）。

官方 YOLOv5 版关键设定（与 mmdetection 4 层版不同）：通道 ÷4（非 ÷8）、BasicBlock ×3（非 ×4）、SiLU（非 ReLU）。
本版：YOLOv8s C3/C4/C5 三级输入，in=[128,256,512]，out=[128,256,512]（匹配 Detect 头）。
"""
from collections import OrderedDict

import torch
import torch.nn as nn
import torch.nn.functional as F


def BasicConv(filter_in, filter_out, kernel_size, stride=1, pad=None):
    pad = (kernel_size - 1) // 2 if kernel_size else 0 if pad is None else pad
    return nn.Sequential(OrderedDict([
        ("conv", nn.Conv2d(filter_in, filter_out, kernel_size=kernel_size,
                           stride=stride, padding=pad, bias=False)),
        ("bn", nn.BatchNorm2d(filter_out)),
        ("silu", nn.SiLU(inplace=True)),
    ]))


class BasicBlock(nn.Module):
    def __init__(self, filter_in, filter_out):
        super().__init__()
        self.conv1 = nn.Conv2d(filter_in, filter_out, 3, padding=1)
        self.bn1 = nn.BatchNorm2d(filter_out, momentum=0.1)
        self.silu = nn.SiLU(inplace=True)
        self.conv2 = nn.Conv2d(filter_out, filter_out, 3, padding=1)
        self.bn2 = nn.BatchNorm2d(filter_out, momentum=0.1)

    def forward(self, x):
        residual = x
        out = self.silu(self.bn1(self.conv1(x)))
        out = self.bn2(self.conv2(out))
        out += residual
        return self.silu(out)


class Upsample(nn.Module):
    def __init__(self, in_channels, out_channels, scale_factor=2):
        super().__init__()
        self.up = nn.Sequential(
            BasicConv(in_channels, out_channels, 1),
            nn.Upsample(scale_factor=scale_factor, mode="bilinear"),
        )

    def forward(self, x):
        return self.up(x)


class Downsample_x2(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.down = BasicConv(in_channels, out_channels, 2, 2, 0)

    def forward(self, x):
        return self.down(x)


class Downsample_x4(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.down = BasicConv(in_channels, out_channels, 4, 4, 0)

    def forward(self, x):
        return self.down(x)


class ASFF_2(nn.Module):
    def __init__(self, inter_dim=64):
        super().__init__()
        self.inter_dim = inter_dim
        c = 8
        self.w1 = BasicConv(self.inter_dim, c, 1)
        self.w2 = BasicConv(self.inter_dim, c, 1)
        self.weight = nn.Conv2d(c * 2, 2, kernel_size=1, stride=1, padding=0)
        self.conv = BasicConv(self.inter_dim, self.inter_dim, 3, 1)

    def forward(self, i1, i2):
        wv = torch.cat((self.w1(i1), self.w2(i2)), 1)
        w = F.softmax(self.weight(wv), dim=1)
        fused = i1 * w[:, 0:1] + i2 * w[:, 1:2]
        return self.conv(fused)


class ASFF_3(nn.Module):
    def __init__(self, inter_dim=64):
        super().__init__()
        self.inter_dim = inter_dim
        c = 8
        self.w1 = BasicConv(self.inter_dim, c, 1)
        self.w2 = BasicConv(self.inter_dim, c, 1)
        self.w3 = BasicConv(self.inter_dim, c, 1)
        self.weight = nn.Conv2d(c * 3, 3, kernel_size=1, stride=1, padding=0)
        self.conv = BasicConv(self.inter_dim, self.inter_dim, 3, 1)

    def forward(self, i1, i2, i3):
        wv = torch.cat((self.w1(i1), self.w2(i2), self.w3(i3)), 1)
        w = F.softmax(self.weight(wv), dim=1)
        fused = i1 * w[:, 0:1] + i2 * w[:, 1:2] + i3 * w[:, 2:3]
        return self.conv(fused)


class BlockBody3(nn.Module):
    """3-level AFPN body：先融 scale0+scale1，再纳入 scale2。channels=[c0,c1,c2]。"""

    def __init__(self, channels):
        super().__init__()
        c0, c1, c2 = channels

        self.b0 = BasicConv(c0, c0, 1)
        self.b1 = BasicConv(c1, c1, 1)
        self.b2 = BasicConv(c2, c2, 1)

        self.down0_2 = Downsample_x2(c0, c1)
        self.up1_2 = Upsample(c1, c0, 2)
        self.asff0 = ASFF_2(c0)
        self.asff1 = ASFF_2(c1)

        self.r0_2 = nn.Sequential(*[BasicBlock(c0, c0) for _ in range(3)])
        self.r1_2 = nn.Sequential(*[BasicBlock(c1, c1) for _ in range(3)])

        self.down0_2b = Downsample_x2(c0, c1)
        self.down0_4 = Downsample_x4(c0, c2)
        self.down1_2 = Downsample_x2(c1, c2)
        self.up1_2b = Upsample(c1, c0, 2)
        self.up2_2 = Upsample(c2, c1, 2)
        self.up2_4 = Upsample(c2, c0, 4)
        self.asff0_3 = ASFF_3(c0)
        self.asff1_3 = ASFF_3(c1)
        self.asff2_3 = ASFF_3(c2)

        self.r0_3 = nn.Sequential(*[BasicBlock(c0, c0) for _ in range(3)])
        self.r1_3 = nn.Sequential(*[BasicBlock(c1, c1) for _ in range(3)])
        self.r2_3 = nn.Sequential(*[BasicBlock(c2, c2) for _ in range(3)])

    def forward(self, x):
        x0, x1, x2 = x
        x0 = self.b0(x0)
        x1 = self.b1(x1)
        x2 = self.b2(x2)

        # stage 1：融 scale0 + scale1
        s0 = self.asff0(x0, self.up1_2(x1))
        s1 = self.asff1(self.down0_2(x0), x1)
        x0 = self.r0_2(s0)
        x1 = self.r1_2(s1)

        # stage 2：纳入 scale2
        s0 = self.asff0_3(x0, self.up1_2b(x1), self.up2_4(x2))
        s1 = self.asff1_3(self.down0_2b(x0), x1, self.up2_2(x2))
        s2 = self.asff2_3(self.down0_4(x0), self.down1_2(x1), x2)
        x0 = self.r0_3(s0)
        x1 = self.r1_3(s1)
        x2 = self.r2_3(s2)

        return x0, x1, x2


class AFPN3(nn.Module):
    """YOLOv8 3-level AFPN neck：输入 [C3, C4, C5]，输出 [P3, P4, P5]。"""

    def __init__(self, in_channels=(128, 256, 512), out_channels=(128, 256, 512), channel_div=4):
        super().__init__()
        i0, i1, i2 = in_channels
        c0, c1, c2 = (i0 // channel_div, i1 // channel_div, i2 // channel_div)

        self.conv0 = BasicConv(i0, c0, 1)
        self.conv1 = BasicConv(i1, c1, 1)
        self.conv2 = BasicConv(i2, c2, 1)

        self.body = BlockBody3([c0, c1, c2])

        self.out0 = BasicConv(c0, out_channels[0], 1)
        self.out1 = BasicConv(c1, out_channels[1], 1)
        self.out2 = BasicConv(c2, out_channels[2], 1)

        for m in self.modules():
            if isinstance(m, nn.Conv2d):
                nn.init.xavier_normal_(m.weight, gain=0.02)
            elif isinstance(m, nn.BatchNorm2d):
                nn.init.normal_(m.weight, 1.0, 0.02)
                nn.init.constant_(m.bias, 0.0)

    def forward(self, x):
        x0, x1, x2 = x
        x0 = self.conv0(x0)
        x1 = self.conv1(x1)
        x2 = self.conv2(x2)
        o0, o1, o2 = self.body([x0, x1, x2])
        return [self.out0(o0), self.out1(o1), self.out2(o2)]  # list，Detect/make_anchors 要求 list


def _num_params(m):
    return sum(p.numel() for p in m.parameters())


if __name__ == "__main__":
    torch.manual_seed(0)
    neck = AFPN3()
    # YOLOv8s backbone 输出：C3(128,80,80) C4(256,40,40) C5(512,20,20)，输入 640
    x = (torch.randn(1, 128, 80, 80), torch.randn(1, 256, 40, 40), torch.randn(1, 512, 20, 20))
    o0, o1, o2 = neck(x)
    print("输出形状:", tuple(o0.shape), tuple(o1.shape), tuple(o2.shape))
    assert o0.shape == (1, 128, 80, 80), o0.shape
    assert o1.shape == (1, 256, 40, 40), o1.shape
    assert o2.shape == (1, 512, 20, 20), o2.shape
    print("参数量: %.3f M" % (_num_params(neck) / 1e6))
    print("OK：3 级 AFPN 前向形状正确")
