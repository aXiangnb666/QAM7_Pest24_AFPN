#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 AFPN3 neck 接进 YOLOv8s（程序化换 neck，不动 yaml/parse_model）。

结构：backbone(0-9) -> AFPN3(10) -> Detect(11，原 22)。
预训练权重：backbone(0-9) 原样载入，Detect(22->11) 重映射载入，AFPN neck 随机初始化。
"""
import torch
import torch.nn as nn

from ultralytics.nn.tasks import DetectionModel

from afpn import AFPN3

BACKBONE_OUT = (4, 6, 9)  # C3, C4, C5 在 backbone 里的层号


def build_afpn_model(cfg="yolov8s.yaml", nc=24, channel_div=4):
    m = DetectionModel(cfg=cfg, nc=nc, verbose=False)
    backbone = list(m.model[:10])
    detect = m.model[-1]  # Detect，ch 已是 (128,256,512)

    afpn = AFPN3(in_channels=(128, 256, 512), out_channels=(128, 256, 512), channel_div=channel_div)
    afpn.f = list(BACKBONE_OUT)
    afpn.i = 10
    afpn.type = "AFPN3"
    afpn.np = sum(p.numel() for p in afpn.parameters())

    detect.f = 10  # 直接取 afpn 的 tuple 输出（不能用 [10]，否则会被包成一层 list）
    detect.i = 11

    m.model = nn.Sequential(*backbone, afpn, detect)
    m.save = sorted(set(BACKBONE_OUT) | {10})
    return m


def load_pretrained(m, weights="yolov8s.pt"):
    """载入 yolov8s.pt：backbone(0-9) + Detect(22->11)，AFPN 随机初始化。"""
    ckpt = torch.load(weights, map_location="cpu", weights_only=False)
    sd = ckpt["model"].float().state_dict()
    new = {}
    for k, v in sd.items():
        if not k.startswith("model."):
            continue
        parts = k.split(".")
        idx = int(parts[1])
        if idx <= 9:
            new[k] = v
        elif idx == 22:  # 原 Detect 层号
            new["model.11." + ".".join(parts[2:])] = v
        # 其余（原 neck 10-21）跳过
    missing, unexpected = m.model.load_state_dict(new, strict=False)
    n_backbone = sum(1 for k in new if int(k.split(".")[1]) <= 9)
    n_detect = sum(1 for k in new if k.startswith("model.11."))
    print(f"载入权重：backbone {n_backbone} 键, detect {n_detect} 键；未匹配 {len(missing)} 键")
    return m


if __name__ == "__main__":
    torch.manual_seed(0)
    m = build_afpn_model(nc=24)
    print("模型层数:", len(m.model), "| 末层:", type(m.model[-1]).__name__)
    print("Detect nc:", m.model[-1].nc, "nl:", m.model[-1].nl, "no:", m.model[-1].no)
    # 前向自测（train 模式返回原始 3 层特征，eval 需要 stride 初始化，训练时自动完成）
    m.train()
    x = torch.randn(1, 3, 640, 640)
    out = m(x)
    if isinstance(out, dict):
        for k, v in out.items():
            print("前向输出[", k, "]:", [tuple(o.shape) for o in v] if isinstance(v, (list, tuple)) else tuple(v.shape))
    elif isinstance(out, (list, tuple)):
        print("前向输出:", [tuple(o.shape) for o in out])
    else:
        print("前向输出 shape:", tuple(out.shape))
    # 预训练载入
    load_pretrained(m, "yolov8s.pt")
    print("OK：AFPN 接入 + 前向 + 权重载入 全部通过")
