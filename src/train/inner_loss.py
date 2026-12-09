# -*- coding: utf-8 -*-
"""Inner-IoU 家族 bbox 损失，替换 CIoU，针对小目标。

原理：把 GT 框和预测框各自以中心缩放（比例 ratio）生成"辅助框"，在辅助框上算 CIoU。
相比普通 IoU，小目标框偏一点 IoU 就暴跌（对定位极敏感），Inner-IoU 通过缩放辅助框
扩大/收缩回归有效范围：ratio<1 聚焦高 IoU 样本收敛，ratio>1 扩大低 IoU 回归范围。

Pest24 文献（YOLO-DCPG）用 ratio=1.05 时小目标精度最佳。
参考：Zhang et al., "Inner-IoU: More Effective Intersection over Union Loss with Auxiliary Bounding Box".
"""
import torch
import torch.nn.functional as F

from ultralytics.utils.loss import BboxLoss, bbox2dist
from ultralytics.utils.metrics import bbox_iou


def _scale_box(xyxy, ratio):
    """以中心点缩放 xyxy 框，生成辅助框（[N,4] -> [N,4]）。"""
    cx = (xyxy[:, 0:1] + xyxy[:, 2:3]) / 2
    cy = (xyxy[:, 1:2] + xyxy[:, 3:4]) / 2
    w = (xyxy[:, 2:3] - xyxy[:, 0:1]) * ratio
    h = (xyxy[:, 3:4] - xyxy[:, 1:2]) * ratio
    return torch.cat([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2], dim=-1)


def inner_ciou(pred, target, ratio=1.05):
    """Inner-CIoU：缩放辅助框后算 CIoU，返回 [N,1]（与 bbox_iou 对齐）。"""
    pred_in = _scale_box(pred, ratio)
    target_in = _scale_box(target, ratio)
    return bbox_iou(pred_in, target_in, xywh=False, CIoU=True)


class InnerBboxLoss(BboxLoss):
    """把 BboxLoss 的 CIoU 换成 Inner-CIoU，DFL 部分原样保留。"""

    def __init__(self, reg_max=16, ratio=1.05):
        super().__init__(reg_max)
        self.ratio = ratio

    def forward(self, pred_dist, pred_bboxes, anchor_points, target_bboxes, target_scores,
                target_scores_sum, fg_mask, imgsz, stride):
        fg_mask = fg_mask.nonzero(as_tuple=True)
        weight = target_scores[fg_mask].sum(-1, keepdim=True)
        iou = inner_ciou(pred_bboxes[fg_mask], target_bboxes[fg_mask], self.ratio)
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
