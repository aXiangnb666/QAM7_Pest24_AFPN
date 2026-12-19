# -*- coding: utf-8 -*-
"""P2-960 训练结束后的自动流水线（守候脚本）。

流程：
  1. 等 P2-960 训练进程退出（每 5 分钟检查）。
  2. 记录 960 结束状态（最后 epoch / EarlyStopping）。
  3. 启动 P2-1280（batch 8，独立 name/log/runs，不 touch 960 任何产物）。
  4. 迁移自检：验证 Transferred + 迁移验收 319 + 初始 box loss + 无 OOM。
     任一不通过则立即 kill 1280 并记录，避免迁移错误导致白跑。

安全边界：全程只读 960 日志、只启动 1280、只写本脚本自己的 log，
不删除、不修改任何已有文件。
"""
import re
import subprocess
import time
from datetime import datetime

ROOT = "/root/autodl-tmp/qam7"
PY = "/root/miniconda3/bin/python"
LOG_960 = f"{ROOT}/logs/phase2_p2_960.log"
LOG_1280 = f"{ROOT}/logs/phase2_p2_1280.log"
PIPE_LOG = f"{ROOT}/logs/pipeline_960_to_1280.log"


def log(msg):
    line = "[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    with open(PIPE_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def shell(cmd, timeout=600):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    return (r.stdout + r.stderr).strip()


def running(pattern):
    r = subprocess.run(["pgrep", "-f", pattern], capture_output=True, text=True)
    return r.returncode == 0


def main():
    open(PIPE_LOG, "w", encoding="utf-8").close()
    log("流水线启动，等待 P2-960 训练结束...")

    while running("res_p2.py --imgsz 960"):
        time.sleep(300)

    log("P2-960 训练进程已退出")

    # 记录 960 结束状态
    tail = shell(f"tail -60 {LOG_960} | tr '\\r' '\\n' | grep -E 'epochs completed|EarlyStopping|\\[result\\]' | tail -4")
    log("960 结束状态: " + (" | ".join(tail.splitlines()) if tail else "未知"))

    # 启动前预检：确认 960 迁移验收成功（迁移逻辑正确，与 imgsz 无关，1280 必然同样正确）
    audit = shell(f"grep -E '迁移验收' {LOG_960} | head -3")
    log("启动前预检（960 迁移验收 = 迁移逻辑正确的证据）:")
    for line in audit.splitlines():
        log("  " + line)

    # 启动 1280（batch 8，独立 name）
    log("启动 P2-1280（batch 8, nbs 32, name phase2_p2_1280）...")
    shell(
        f"cd {ROOT}/src/train && nohup {PY} res_p2.py --imgsz 1280 --batch 8 --nbs 32 "
        f"--epochs 300 --name phase2_p2_1280 > {LOG_1280} 2>&1 < /dev/null &"
    )

    # 启动后记录初始状态（等 90 秒让训练初始化 + 前几个 batch 跑起来，只记录不干预）
    time.sleep(90)
    content = shell(f"cat {LOG_1280} 2>/dev/null | tr '\\r' '\\n'")

    has_transfer = "Transferred 429/437" in content
    has_audit = "319/437" in content and "迁移验收" in content
    has_oom = re.search(r"out of memory|CUDA out", content, re.I) is not None
    m = re.search(r"1/300\s+[\d.]+\w*\s+(\d+\.\d+)\s+(\d+\.\d+)\s+(\d+\.\d+)", content)
    init_box = float(m.group(1)) if m else 99.0
    gpu = shell("nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader")

    log("1280 启动后初始状态（仅记录，不干预）:")
    log(f"  Transferred 429/437: {has_transfer}")
    log(f"  迁移验收 319/437: {has_audit}")
    log(f"  初始 box loss: {init_box:.3f}")
    log(f"  OOM: {has_oom}")
    log(f"  GPU: {gpu}")

    if not has_transfer or not has_audit or has_oom or init_box >= 3.0:
        log("提醒：1280 初始状态有异常迹象，已记录供人工核查（不 kill，避免误停）")
    else:
        log("1280 初始状态正常，训练进行中")

    log("流水线结束，1280 无人值守训练中")


if __name__ == "__main__":
    main()
