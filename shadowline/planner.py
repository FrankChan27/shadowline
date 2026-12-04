from __future__ import annotations

import math

from .catalog import by_id, load_catalog

FIT_RANK = {"fit": 0, "tight": 1, "blocked": 2}


def fnv1a(text: str) -> int:
    value = 2166136261
    for byte in text.encode("utf-8"):
        value ^= byte
        value = (value * 16777619) & 0xFFFFFFFF
    return value


def fit_status(hardware: dict, variant: dict, offload: bool) -> str:
    need = variant["offload_vram_gb"] if offload else variant["peak_vram_gb"]
    usable = hardware["vram_gb"] - hardware["headroom_gb"]
    if need <= usable:
        return "fit"
    if need <= hardware["vram_gb"]:
        return "tight"
    return "blocked"


def variant_of(model: dict, variant_id: str) -> dict:
    return by_id(model["variants"], variant_id)


def model_fit(catalog: dict, hardware: dict, model: dict, offload: bool = True) -> dict:
    variant = model["variants"][0]
    status = fit_status(hardware, variant, offload)
    need = variant["offload_vram_gb"] if offload else variant["peak_vram_gb"]
    return {
        "model_id": model["id"],
        "name": model["name"],
        "status": status,
        "need_gb": need,
        "runnable": model["runnable"],
        "why": model["why"],
        "license": model["license"],
        "kind": model["kind"],
    }


def recommend_profile(catalog: dict, hardware: dict) -> str:
    order = (
        ["draft", "balance", "stretch"]
        if hardware["form"] == "laptop"
        else ["balance", "draft", "stretch"]
    )
    scored: list[tuple[str, str]] = []
    for profile_id in order:
        profile = by_id(catalog["profiles"], profile_id)
        model = by_id(catalog["models"], profile["model"])
        variant = variant_of(model, profile["variant"])
        scored.append((fit_status(hardware, variant, profile["offload"]), profile_id))
    for want in ("fit", "tight"):
        for status, profile_id in scored:
            if status == want:
                return profile_id
    return order[0]


def round_half_up(value: float) -> int:
    return int(math.floor(value + 0.5))


def wan_frames(seconds: float, fps: int) -> int:
    raw = round_half_up(seconds * fps)
    groups = max(1, round_half_up((raw - 1) / 4))
    return 4 * groups + 1


def style_lock_for(catalog: dict, brief: str) -> str:
    extra = [item["line"] for item in catalog["modifiers"] if item["key"] in brief]
    if not extra:
        return catalog["style_lock"]
    return catalog["style_lock"] + "，" + "，".join(extra)


def prop_line(catalog: dict, brief: str) -> str:
    for item in catalog["props"]:
        if item["key"] in brief:
            return item["line"]
    return "画面里被重复看到的那一件物件"


def beats_for(catalog: dict, brief: str) -> list[dict]:
    count = (
        catalog["shot_counts"]["short"]
        if len(brief.strip()) < catalog["shot_counts"]["short_below"]
        else catalog["shot_counts"]["long"]
    )
    if count == catalog["shot_counts"]["long"]:
        return list(catalog["beats"])
    wanted = set(catalog["short_beats"])
    return [beat for beat in catalog["beats"] if beat["id"] in wanted]


def estimate_seconds(hardware: dict, variant: dict, profile: dict, frames: int) -> int:
    ref = wan_frames(5, variant["fps"])
    seconds = (
        variant["seconds_on_16gb_desktop"]
        * (frames / ref)
        * (profile["steps"] / 20)
        * hardware["time_factor"]
    )
    if profile["offload"] and profile["model"] != "wan22-ti2v-5b":
        seconds *= 1.35
    return max(1, round_half_up(seconds))


def ffmpeg_command(shot_ids: list[str], seconds: float, fps: int) -> list[str]:
    inputs: list[str] = []
    for shot_id in shot_ids:
        inputs.extend(["-i", f"shots/{shot_id}.mp4"])
    if len(shot_ids) < 2:
        return [
            "ffmpeg",
            "-y",
            *inputs,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            "output/cut.mp4",
        ]
    fade_cs = 35 if seconds >= 2 else 12
    step_cs = int(round(seconds * 100))
    offset_cs = step_cs - fade_cs
    parts: list[str] = []
    prev = "[0:v]"
    last = len(shot_ids) - 1
    for index in range(1, len(shot_ids)):
        out = "[vout]" if index == last else f"[v{index}]"
        parts.append(
            f"{prev}[{index}:v]xfade=transition=fade:duration={fade_cs / 100:.2f}:offset={offset_cs / 100:.2f}{out}"
        )
        prev = out
        offset_cs += step_cs - fade_cs
    return [
        "ffmpeg",
        "-y",
        *inputs,
        "-filter_complex",
        ";".join(parts),
        "-map",
        "[vout]",
        "-r",
        str(fps),
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "output/cut.mp4",
    ]


def clean_prompt(style: str, character: str, scene: str, prop: str, beat: dict, brief: str) -> str:
    return (
        f"{style}。角色定版只参考这一句：{character}。"
        f"场景定版只参考这一句：{scene}。道具保持：{prop}。"
        f"单一连续镜头。{beat['camera']}。动作依据：{brief.strip()}。无字幕，无水印，无分格。"
    )


def plan_project(
    brief: str,
    hardware_id: str = "omen-5070ti-12",
    profile_id: str | None = None,
    catalog: dict | None = None,
) -> dict:
    catalog = catalog or load_catalog()
    text = brief.strip()
    if not text:
        raise ValueError("brief is empty")
    hardware = by_id(catalog["hardware"], hardware_id)
    chosen = profile_id or recommend_profile(catalog, hardware)
    profile = by_id(catalog["profiles"], chosen)
    model = by_id(catalog["models"], profile["model"])
    if not model["runnable"]:
        raise ValueError(f"{model['id']} is reference-only")
    variant = variant_of(model, profile["variant"])
    status = fit_status(hardware, variant, profile["offload"])
    style = style_lock_for(catalog, text)
    character = f"主角外观锁定：{text[:28]}"
    scene = f"场景布局锁定：{text[:28]}"
    prop = prop_line(catalog, text)
    frames = wan_frames(profile["seconds"], variant["fps"])
    per_shot = estimate_seconds(hardware, variant, profile, frames)
    shots = []
    for index, beat in enumerate(beats_for(catalog, text), start=1):
        shot_id = f"shot_{index:02d}"
        seed = fnv1a(f"{text}|{shot_id}|{profile['id']}") % (2**31)
        shots.append(
            {
                "id": shot_id,
                "index": index,
                "title": beat["title"],
                "beat": beat["id"],
                "camera": beat["camera"],
                "board_prompt": f"九宫格第{index}格。{style}。{beat['camera']}。{text}",
                "clean_prompt": clean_prompt(style, character, scene, prop, beat, text),
                "seed": seed,
                "seconds": profile["seconds"],
                "frames": frames,
                "width": variant["width"],
                "height": variant["height"],
                "fps": variant["fps"],
            }
        )
    warnings: list[str] = []
    if status == "tight":
        warnings.append("这一档贴着显存顶。先关掉浏览器和游戏，插电，把机器垫高。")
    if status == "blocked":
        warnings.append("这一档装不进当前显存，不要开始批量。")
    if hardware["form"] == "laptop":
        warnings.append(
            f"显卡功耗大约 {hardware['max_gpu_w']}W。连续出片时避开桌布和被子，温度上去会掉速。"
        )
    if profile["id"] == "stretch":
        warnings.append("画质拉伸只适合单镜对比，不适合一次跑完整条九宫格。")
    need = variant["offload_vram_gb"] if profile["offload"] else variant["peak_vram_gb"]
    return {
        "framework": "shadowline",
        "version": 1,
        "brief": text,
        "hardware_id": hardware["id"],
        "hardware_label": hardware["label"],
        "profile_id": profile["id"],
        "profile_label": profile["label"],
        "model_id": model["id"],
        "model_name": model["name"],
        "fit": status,
        "need_gb": need,
        "vram_gb": hardware["vram_gb"],
        "style_lock": style,
        "character": character,
        "scene": scene,
        "prop": prop,
        "negative": catalog["negative"],
        "width": variant["width"],
        "height": variant["height"],
        "fps": variant["fps"],
        "frames": frames,
        "steps": profile["steps"],
        "cfg": profile["cfg"],
        "offload": profile["offload"],
        "seconds_each": per_shot,
        "seconds_total": per_shot * len(shots),
        "shots": shots,
        "ffmpeg": ffmpeg_command([shot["id"] for shot in shots], profile["seconds"], variant["fps"]),
        "warnings": warnings,
        "library": [model_fit(catalog, hardware, item) for item in catalog["models"]],
    }
