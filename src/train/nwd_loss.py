# -*- coding: utf-8 -*-
"""NWD (Normalized Wasserstein Distance) bbox loss，替换 CIoU，针对极小目标。

原理：把 bbox 建模为二维高斯分布（中心 + 标准差），用 Wasserstein 距离度量两框相似度。
相比 IoU，小目标框只要偏一点 IoU 就暴跌（对定位极敏感），而 NWD 对小目标更宽容，
正好打在我们 recall≈0 的极小目标（Rice planthopper <5px）上。

参考：Wang et al., "A Normalized Gaussian Wasserstein Distance for Tiny Object Detection".
"""
import torch
import torch.nn.functional as F

from ultralytics.utils.loss import BboxLoss, bbox2dist


def bbox_xyxy_to_gaussian(boxes):
    """xyxy -> Gaussian 表示 (cx, cy, w/2, h/2)，其中 w/2, h/2 是标准差。"""
    x1, y1, x2, y2 = boxes.chunk(4, dim=-1)
    cx = (x1 + x2) / 2
    cy = (y1 + y2) / 2
    w = (x2 - x1).clamp(min=0.0)
    h = (y2 - y1).clamp(min=0.0)
    return torch.cat([cx, cy, w / 2, h / 2], dim=-1)


def nwd_iou(pred, target, C=12.8, eps=1e-7):
    """归一化 Wasserstein 相似度（1.0 = 完美重合），pred/target 为 xyxy（像素尺度）。

    返回形状 [N, 1]，与 ultralytics 的 bbox_iou 一致（避免广播错位）。
    """
    pg = bbox_xyxy_to_gaussian(pred)
    tg = bbox_xyxy_to_gaussian(target)
    diff = pg - tg
    w2 = (diff ** 2).sum(dim=-1, keepdim=True)  # [N, 1]，Wasserstein 距离的平方
    nwd = torch.exp(-torch.sqrt(w2.clamp(min=eps)) / C)
    return nwd


class NWDBboxLoss(BboxLoss):
    """把 BboxLoss 的 CIoU 换成 NWD，DFL 部分原样保留。"""

    def __init__(self, reg_max=16, C=12.8):
        super().__init__(reg_max)
        self.C = C

    def forward(self, pred_dist, pred_bboxes, anchor_points, target_bboxes, target_scores,
                target_scores_sum, fg_mask, imgsz, stride):
        fg_mask = fg_mask.nonzero(as_tuple=True)
        weight = target_scores[fg_mask].sum(-1, keepdim=True)
        # 转回像素尺度（特征图尺度 × stride），使 NWD 的 C 与尺度匹配（论文 C=12.8 为像素尺度）
        s = stride[fg_mask[1]]  # fg_mask 是 (batch_idx, anchor_idx) 元组，stride 按 anchor 排列
        iou = nwd_iou(pred_bboxes[fg_mask] * s, target_bboxes[fg_mask] * s, self.C)
        loss_iou = ((1.0 - iou) * weight).sum() / target_scores_sum

        if self.dfl_loss:
            target_ltrb = bbox2dist(anchor_points, target_bboxes, self.dfl_loss.reg_max - 1)
            loss_dfl = self.dfl_loss(pred_dist[fg_mask].view(-1, self.dfl_loss.reg_max), target_ltrb[fg_mask]) * weight
            loss_dfl = loss_dfl.sum() / target_scores_sum
        else:
            target_ltrb = bbox2dist(anchor_points, target_bboxes)
            target_ltrb = target_ltrb * stride
            target_ltrb[..., 0::2] /= imgsz[1]
            target_ltrb[..., 1::2] /= imgsz[0]
            pred_dist = pred_dist * stride
            pred_dist[..., 0::2] /= imgsz[1]
            pred_dist[..., 1::2] /= imgsz[0]
            loss_dfl = (
                F.l1_loss(pred_dist[fg_mask], target_ltrb[fg_mask], reduction="none").mean(-1, keepdim=True) * weight
            )
            loss_dfl = loss_dfl.sum() / target_scores_sum

        return loss_iou, loss_dfl
