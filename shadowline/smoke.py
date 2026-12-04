from __future__ import annotations

from .catalog import load_catalog
from .doctor import classify_gpu, doctor, parse_smi_line
from .planner import plan_project, recommend_profile, wan_frames
from .workflow import assert_workflow, build_workflow


def run_checks() -> list[dict]:
    catalog = load_catalog()
    long_brief = catalog["sample_brief"]
    short_brief = catalog["short_brief"]
    long = plan_project(long_brief)
    short = plan_project(short_brief)
    again = plan_project(long_brief)
    workflow = build_workflow(long, "shot_01", catalog)
    desktop = plan_project(long_brief, hardware_id="desktop-5070ti-16", profile_id="balance")
    checks: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append((name, ok, detail))

    add("默认硬件", long["hardware_id"] == "omen-5070ti-12", long["hardware_label"])
    add("默认档位", long["profile_id"] == "draft", long["profile_label"])
    add("推荐档", recommend_profile(catalog, catalog["hardware"][0]) == "draft", "笔记本先试错")
    add("长故事九镜", len(long["shots"]) == 9, str(len(long["shots"])))
    add("短故事六镜", len(short["shots"]) == 6, str(len(short["shots"])))
    add(
        "试错放得下",
        long["fit"] == "fit" and long["model_id"] == "wan22-ti2v-5b",
        f"{long['need_gb']}GB / {long['vram_gb']}GB",
    )
    add(
        "质感锁进干净提示",
        all(long["style_lock"] in shot["clean_prompt"] for shot in long["shots"]),
        "每镜 clean 都带同一句质感",
    )
    add(
        "clean 去掉格号",
        all("九宫格" not in shot["clean_prompt"] and "箭头" not in shot["clean_prompt"] for shot in long["shots"]),
        "喂给视频模型的句子不再提九宫格",
    )
    add(
        "故事板保留格号",
        all(f"九宫格第{shot['index']}格" in shot["board_prompt"] for shot in long["shots"]),
        "分镜阶段仍然看得到格",
    )
    add(
        "帧数对齐",
        all(shot["frames"] % 4 == 1 and shot["frames"] == wan_frames(shot["seconds"], shot["fps"]) for shot in long["shots"]),
        str(long["frames"]),
    )
    add("种子稳定", long["shots"][0]["seed"] == again["shots"][0]["seed"], str(long["shots"][0]["seed"]))
    ffmpeg = long["ffmpeg"]
    add(
        "终剪命令",
        ffmpeg[0] == "ffmpeg" and all(f"shots/{shot['id']}.mp4" in ffmpeg for shot in long["shots"]) and "[vout]" in ffmpeg,
        "九镜交叉淡化",
    )
    try:
        assert_workflow(workflow)
        workflow_ok = True
        workflow_detail = "UNET / CLIP / VAE / 采样 / 保存齐全"
    except AssertionError as exc:
        workflow_ok = False
        workflow_detail = str(exc)
    add("工作流", workflow_ok, workflow_detail)
    blocked = {item["model_id"] for item in long["library"] if item["status"] == "blocked"}
    add(
        "大模型被挡住",
        {"ltx-2.3", "hunyuan-1.5", "minimax-h3"} <= blocked and long["model_id"] not in blocked,
        "、".join(sorted(blocked)),
    )
    add("桌面平衡档", desktop["fit"] in {"fit", "tight"} and desktop["profile_id"] == "balance", desktop["fit"])
    parsed = parse_smi_line("NVIDIA GeForce RTX 5070 Ti Laptop GPU, 12288 MiB")
    add(
        "识别 12GB",
        parsed is not None and classify_gpu(*parsed) == "omen-5070ti-12",
        "12288 MiB",
    )
    desktop_gpu = parse_smi_line("NVIDIA GeForce RTX 5070 Ti, 16384 MiB")
    add(
        "识别 16GB",
        desktop_gpu is not None and classify_gpu(*desktop_gpu) == "desktop-5070ti-16",
        "16384 MiB",
    )
    report = doctor("NVIDIA GeForce RTX 5070 Ti Laptop GPU, 12288 MiB")
    add("doctor", report["hardware_id"] == "omen-5070ti-12" and report["profile_id"] == "draft", report["hardware_id"])
    return [{"name": name, "ok": ok, "detail": detail} for name, ok, detail in checks]


def smoke_passed(checks: list[dict] | None = None) -> bool:
    rows = checks if checks is not None else run_checks()
    return all(row["ok"] for row in rows)
