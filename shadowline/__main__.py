from __future__ import annotations

import argparse
import json
import sys

from .doctor import doctor
from .planner import plan_project
from .smoke import run_checks, smoke_passed
from .workflow import build_workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="shadowline", description="暗影精灵本地视频框架")
    sub = parser.add_subparsers(dest="cmd", required=True)

    doctor_cmd = sub.add_parser("doctor", help="看显卡、ffmpeg，并给出建议档位")
    doctor_cmd.add_argument("--smi", default="", help="测试用的 nvidia-smi 一行，不传就真的查")

    plan_cmd = sub.add_parser("plan", help="把一句话拆成九宫格计划")
    plan_cmd.add_argument("--brief", required=True)
    plan_cmd.add_argument("--hardware", default="omen-5070ti-12")
    plan_cmd.add_argument("--profile", default="")
    plan_cmd.add_argument("--out", default="")

    flow_cmd = sub.add_parser("workflow", help="导出单镜的 ComfyUI API 工作流")
    flow_cmd.add_argument("--brief", required=True)
    flow_cmd.add_argument("--shot", default="shot_01")
    flow_cmd.add_argument("--hardware", default="omen-5070ti-12")
    flow_cmd.add_argument("--profile", default="")
    flow_cmd.add_argument("--out", default="")

    sub.add_parser("smoke", help="不占用显卡的框架烟测")

    args = parser.parse_args(argv)
    if args.cmd == "doctor":
        print(json.dumps(doctor(args.smi), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "plan":
        project = plan_project(args.brief, args.hardware, args.profile or None)
        text = json.dumps(project, ensure_ascii=False, indent=2)
        if args.out:
            open(args.out, "w", encoding="utf-8").write(text + "\n")
        else:
            print(text)
        return 0
    if args.cmd == "workflow":
        project = plan_project(args.brief, args.hardware, args.profile or None)
        payload = build_workflow(project, args.shot)
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        if args.out:
            open(args.out, "w", encoding="utf-8").write(text + "\n")
        else:
            print(text)
        return 0
    checks = run_checks()
    for row in checks:
        mark = "PASS" if row["ok"] else "FAIL"
        print(f"{mark}  {row['name']}  {row['detail']}")
    print(f"{sum(row['ok'] for row in checks)}/{len(checks)}")
    return 0 if smoke_passed(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
