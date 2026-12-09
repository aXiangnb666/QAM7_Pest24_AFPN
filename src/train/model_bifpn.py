#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 BiFPN3 neck 接进 YOLOv8s（程序化换 neck，同 AFPN 的方案）。

结构：backbone(0-9) -> BiFPN3(10) -> Detect(11)。
预训练：backbone(0-9) + Detect(22->11) 载入，BiFPN neck 随机初始化。
"""
import torch
import torch.nn as nn

from ultralytics.nn.tasks import DetectionModel

from bifpn import BiFPN3

BACKBONE_OUT = (4, 6, 9)  # C3, C4, C5


def build_bifpn_model(cfg="yolov8s.yaml", nc=24):
    m = DetectionModel(cfg=cfg, nc=nc, verbose=False)
    backbone = list(m.model[:10])
    detect = m.model[-1]

    bifpn = BiFPN3(channels=(128, 256, 512))
    bifpn.f = list(BACKBONE_OUT)
    bifpn.i = 10
    bifpn.type = "BiFPN3"
    bifpn.np = sum(p.numel() for p in bifpn.parameters())

    detect.f = 10
    detect.i = 11

    m.model = nn.Sequential(*backbone, bifpn, detect)
    m.save = sorted(set(BACKBONE_OUT) | {10})
    return m


def load_pretrained(m, weights="yolov8s.pt"):
    """载入 yolov8s.pt：backbone(0-9) + Detect(22->11)，BiFPN 随机初始化。"""
    ckpt = torch.load(weights, map_location="cpu", weights_only=False)
    sd = ckpt["model"].float().state_dict()
    new = {}
    for k, v in sd.items():
        if not k.startswith("model."):
            continue
        idx = int(k.split(".")[1])
        if idx <= 9:
            new[k] = v
        elif idx == 22:
            new["model.11." + ".".join(k.split(".")[2:])] = v
    m.model.load_state_dict(new, strict=False)
    n_backbone = sum(1 for k in new if int(k.split(".")[1]) <= 9)
    n_detect = sum(1 for k in new if k.startswith("model.11."))
    print(f"载入权重：backbone {n_backbone} 键, detect {n_detect} 键；BiFPN neck 随机初始化")
    return m


if __name__ == "__main__":
    torch.manual_seed(0)
    m = build_bifpn_model(nc=24)
    print("模型层数:", len(m.model), "| neck:", type(m.model[10]).__name__, "| 末层:", type(m.model[-1]).__name__)
    total = sum(p.numel() for p in m.parameters())
    neck = sum(p.numel() for p in m.model[10].parameters())
    print("neck 参数: %.3f M / 总参数: %.3f M" % (neck / 1e6, total / 1e6))
    m.train()
    x = torch.randn(1, 3, 640, 640)
    out = m(x)
    if isinstance(out, dict):
        print("前向输出 dict:", list(out.keys()))
    else:
        print("前向输出:", [tuple(o.shape) for o in out])
    load_pretrained(m, "yolov8s.pt")
    print("OK：BiFPN 接入 + 前向 + 权重载入 通过")
