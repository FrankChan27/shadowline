from __future__ import annotations

from .catalog import by_id, load_catalog
from .planner import plan_project


REQUIRED_CLASSES = {
    "CLIPLoader",
    "VAELoader",
    "CLIPTextEncode",
    "KSampler",
    "VAEDecode",
    "CreateVideo",
    "SaveVideo",
}


def build_workflow(project: dict, shot_id: str, catalog: dict | None = None) -> dict:
    catalog = catalog or load_catalog()
    shot = by_id(project["shots"], shot_id)
    model = by_id(catalog["models"], project["model_id"])
    if not model["runnable"]:
        raise ValueError(f"{model['id']} has no local workflow")
    weights = model["weights"]
    loader = "UnetLoaderGGUF" if model["loader"] == "gguf" else "UNETLoader"
    unet_key = "unet_name" if loader == "UNETLoader" else "unet_name"
    graph = {
        "1": {
            "class_type": loader,
            "inputs": {unet_key: weights["unet"], "weight_dtype": "default"},
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": weights["clip"], "type": weights["clip_type"]},
        },
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": weights["vae"]}},
        "4": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": shot["clean_prompt"], "clip": ["2", 0]},
        },
        "5": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": project["negative"], "clip": ["2", 0]},
        },
        "6": {
            "class_type": model["latent_node"],
            "inputs": {
                "width": shot["width"],
                "height": shot["height"],
                "length": shot["frames"],
                "batch_size": 1,
                "vae": ["3", 0],
            },
        },
        "7": {
            "class_type": "KSampler",
            "inputs": {
                "seed": shot["seed"],
                "steps": project["steps"],
                "cfg": project["cfg"],
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1,
                "model": ["1", 0],
                "positive": ["4", 0],
                "negative": ["5", 0],
                "latent_image": ["6", 0],
            },
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["7", 0], "vae": ["3", 0]},
        },
        "9": {
            "class_type": "CreateVideo",
            "inputs": {"images": ["8", 0], "fps": shot["fps"]},
        },
        "10": {
            "class_type": "SaveVideo",
            "inputs": {
                "video": ["9", 0],
                "filename_prefix": shot["id"],
                "codec": "h264",
            },
        },
    }
    return {
        "client_id": "shadowline",
        "extra_data": {
            "model_id": model["id"],
            "note": "ComfyUI API prompt. 节点名对齐 2026-12 常见 Wan 模板；若本机 Comfy 改过类名，用模板节点替换同名 class_type。",
        },
        "prompt": graph,
    }


def workflow_classes(workflow: dict) -> set[str]:
    return {node["class_type"] for node in workflow["prompt"].values()}


def assert_workflow(workflow: dict) -> None:
    found = workflow_classes(workflow)
    missing = REQUIRED_CLASSES - found
    if missing:
        raise AssertionError(f"workflow missing {sorted(missing)}")
    loaders = found & {"UNETLoader", "UnetLoaderGGUF"}
    if len(loaders) != 1:
        raise AssertionError(f"expected one unet loader, found {loaders}")
    latent = found & {"Wan22ImageToVideoLatent", "EmptyHunyuanLatentVideo"}
    if len(latent) != 1:
        raise AssertionError(f"expected one latent node, found {latent}")


def workflow_for_brief(brief: str, shot_id: str = "shot_01", **kwargs) -> dict:
    project = plan_project(brief, **kwargs)
    return build_workflow(project, shot_id)
