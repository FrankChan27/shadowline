from __future__ import annotations

import shutil
import subprocess

from .catalog import by_id, load_catalog
from .planner import recommend_profile


def parse_smi_line(line: str) -> tuple[str, int] | None:
    if "," not in line:
        return None
    name, memory = line.rsplit(",", 1)
    digits = "".join(ch for ch in memory if ch.isdigit())
    if not digits or not name.strip():
        return None
    return name.strip(), int(digits)


def classify_gpu(name: str, memory_mib: int) -> str:
    if "5070 Ti" not in name and "5070Ti" not in name.replace(" ", ""):
        return "unknown"
    if memory_mib <= 14000:
        return "omen-5070ti-12"
    if memory_mib >= 15000:
        return "desktop-5070ti-16"
    return "unknown"


def read_smi(override: str = "") -> list[str]:
    if override:
        return [line for line in override.splitlines() if line.strip()]
    binary = shutil.which("nvidia-smi")
    if not binary:
        return []
    try:
        completed = subprocess.run(
            [
                binary,
                "--query-gpu=name,memory.total",
                "--format=csv,noheader",
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=8,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if completed.returncode != 0:
        return []
    return [line for line in completed.stdout.splitlines() if line.strip()]


def doctor(smi_override: str = "") -> dict:
    catalog = load_catalog()
    lines = read_smi(smi_override)
    parsed = [parse_smi_line(line) for line in lines]
    gpus = [item for item in parsed if item]
    hardware_id = "omen-5070ti-12"
    gpu_name = ""
    memory_mib = 0
    matched = False
    if gpus:
        gpu_name, memory_mib = gpus[0]
        found = classify_gpu(gpu_name, memory_mib)
        if found != "unknown":
            hardware_id = found
            matched = True
    hardware = by_id(catalog["hardware"], hardware_id)
    profile_id = recommend_profile(catalog, hardware)
    checks = [
        {
            "name": "python",
            "ok": True,
            "detail": "解释器可用",
        },
        {
            "name": "ffmpeg",
            "ok": shutil.which("ffmpeg") is not None,
            "detail": "终剪需要 ffmpeg" if shutil.which("ffmpeg") else "还没找到 ffmpeg，终剪那一步先别跑",
        },
        {
            "name": "nvidia-smi",
            "ok": bool(gpus) or not lines,
            "detail": gpu_name or "这台机器没有 NVIDIA 驱动。烟测仍然可以跑，出片要换到暗影精灵上。",
        },
        {
            "name": "gpu-profile",
            "ok": matched or not gpus,
            "detail": (
                f"识别为 {hardware['label']}（{memory_mib} MiB）"
                if matched
                else "没有匹配到 5070 Ti，计划仍按暗影精灵 12GB 来排"
            ),
        },
    ]
    return {
        "ok": all(item["ok"] for item in checks if item["name"] != "ffmpeg"),
        "hardware_id": hardware_id,
        "profile_id": profile_id,
        "gpu_name": gpu_name,
        "memory_mib": memory_mib,
        "checks": checks,
        "note": "doctor 不下载模型，也不占用显存。",
    }
