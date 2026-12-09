# -*- coding: utf-8 -*-
"""注意力模块（供 yaml 快速筛选用）。

SimAM：无参数注意力（能量函数），零额外参数、零额外显存，batch 8 下最友好。
参考：Yang et al., "SimAM: A Simple, Parameter-Free Attention Module for Convolutional Neural Networks", ICML 2021.
"""
import torch
import torch.nn as nn


class SimAM(nn.Module):
    """无参数 3D 注意力：对每个神经元计算能量函数，得到注意力权重（1D-通道/2D-空间/3D-无参数）。"""

    def __init__(self, channels=None, e_lambda=1e-4):
        super().__init__()
        self.activaton = nn.Sigmoid()
        self.e_lambda = e_lambda

    def forward(self, x):
        b, c, h, w = x.size()
        n = w * h - 1  # 邻域神经元数（d-1）
        x_minus_mu_square = (x - x.mean(dim=[2, 3], keepdim=True)).pow(2)
        y = x_minus_mu_square / (4 * (x_minus_mu_square.sum(dim=[2, 3], keepdim=True) / n + self.e_lambda)) + 0.5
        return x * self.activaton(y)
