#!/usr/bin/env python3
"""Windows 本地助手：为自有 CloudBase 云函数拆件生图准备参数、取回并归档结果。

不保存任何凭据，不直接调用云端生成接口；实际云函数调用由 WorkBuddy 通过
CloudBase MCP 的 manageFunctions(action="invokeFunction") 执行。
"""
import argparse
import json
import os
import shutil
import struct
import sys
import urllib.request
import uuid
from pathlib import Path

ENV_ID = "cloud1-d0gwnfk4q9e2898f0"
FUNCTION = "charRefGen"
DEFAULT_SIZE = "1024x1024"
# 默认云函数源码目录；可用 --func-dir 或环境变量 TCB_FUNC_DIR 覆盖
DEFAULT_FUNC_DIR = Path(r"E:\ty\工作\梦现漫剧\小峰和小颖的日常\cloudfunctions\charRefGen")


def image_size(path: Path):
    with path.open("rb") as f:
        head = f.read(24)
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return struct.unpack(">II", head[16:24])
    if head.startswith(b"\xff\xd8\xff"):
        return None  # JPEG 由 Pillow 另行确认
    raise ValueError("不是有效的 PNG/JPEG 文件: " + str(path))


def load_plan(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_plan(path: Path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def find_asset(data, aid):
    for a in data.get("assets", []):
        if a.get("id") == aid:
            return a
    raise ValueError("清单中找不到资产 " + aid)


def resolve_func_dir(arg):
    return Path(arg or os.environ.get("TCB_FUNC_DIR") or DEFAULT_FUNC_DIR).expanduser().resolve()


def cmd_init(args):
    plan = args.plan.resolve()
    if plan.exists():
        raise SystemExit("清单已存在，不覆盖: " + str(plan))
    plan.parent.mkdir(parents=True, exist_ok=True)
    sample = {
        "scene": "",
        "reference": "",
        "product": "",
        "budget": None,
        "generator": {"envId": ENV_ID, "function": FUNCTION},
        "assets": [{
            "id": "A01", "name": "", "mode": "generate", "copies": 1,
            "placement": "", "dimensions": "", "material": "", "contacts": "", "source": "",
            "images": [{"view": "front", "file": "", "review": "pending", "note": ""}],
            "model": "", "mesh_review": "pending", "mesh_note": ""
        }],
        "jobs": []
    }
    save_plan(plan, sample)
    print("已创建清单:", plan)


def cmd_prepare(args):
    """生成一次 invokeFunction 的参数文件，供 WorkBuddy 直接执行。"""
    plan = args.plan.resolve()
    data = load_plan(plan)
    asset = find_asset(data, args.asset)
    func_dir = resolve_func_dir(args.func_dir)
    if not (func_dir / "index.js").is_file():
        raise SystemExit("云函数源码目录缺少 index.js: " + str(func_dir))

    prompt = args.prompt or (
        "只取参考图中编号 " + asset["id"] + " 的「" + asset.get("name", "独立物件") + "」。"
        "保留原有轮廓、结构比例、材质与明暗特征；补全被遮挡部分并标为推断。"
        "单件完整、近正交三分之四视角、浅灰均匀底、四周留足边距、柔和中性散射光、"
        "真实表面细节。没有环境、支架、投影、说明文字或拼贴。"
    )
    size = args.size or DEFAULT_SIZE
    params = {"prompt": prompt, "size": size}

    refs = []
    for name in (args.ref or []):
        safe = Path(name).name
        if not (func_dir / safe).is_file():
            raise SystemExit("参考图不在云函数目录内，请先复制并随函数部署: " + str(func_dir / safe))
        refs.append(safe)
    if refs:
        params["refImages" if len(refs) > 1 else "refImage"] = refs if len(refs) > 1 else refs[0]

    invoke = {"envId": ENV_ID, "functionName": FUNCTION, "params": params}
    out = {
        "asset": args.asset,
        "view": args.view,
        "funcDir": str(func_dir),
        "invoke": invoke,
        "callVia": "CloudBase MCP: manageFunctions(action='invokeFunction', functionName='%s', params=..., envId='%s')" % (FUNCTION, ENV_ID),
        "return": "取 res.choices[0].delta.image.url（有效期约 12 小时），随后用 save 子命令立即下载归档",
        "review": "打开下载图核对边界、比例、厚度、方向、背景污染与视角一致性后再把 review 改为 pass"
    }
    target = args.out.resolve() if args.out else (plan.parent / ("gen_%s_%s.json" % (args.asset, args.view)))
    target.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_save(args):
    """下载云函数返回的图片 URL，校验文件头并写入 plan.json。"""
    plan = args.plan.resolve()
    data = load_plan(plan)
    asset = find_asset(data, args.asset)
    dest = (plan.parent / args.file).resolve() if not Path(args.file).is_absolute() else Path(args.file)
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(args.url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r, dest.open("wb") as f:
        shutil.copyfileobj(r, f)
    if dest.stat().st_size < 1024:
        raise SystemExit("下载文件过小，可能不是图片: " + str(dest))
    with dest.open("rb") as f:
        head = f.read(24)
    if not (head.startswith(b"\x89PNG\r\n\x1a\n") or head.startswith(b"\xff\xd8\xff")):
        raise SystemExit("下载内容不是 PNG/JPEG: " + str(dest))

    rel = str(dest.relative_to(plan.parent)).replace("\\", "/")
    views = asset.setdefault("images", [])
    found = None
    for v in views:
        if v.get("view") == args.view:
            found = v
            break
    if found is None:
        found = {"view": args.view}
        views.append(found)
    found["file"] = rel
    found["review"] = "pending"
    found["note"] = args.note or ("由 " + FUNCTION + " 生成，待人工核对")
    found["generator"] = FUNCTION

    data.setdefault("jobs", []).append({
        "submitId": "cb-" + uuid.uuid4().hex[:12],
        "state": "settled",
        "actual": 0,
        "envId": ENV_ID,
        "function": FUNCTION,
        "asset": args.asset,
        "view": args.view
    })
    save_plan(plan, data)
    print("已归档:", dest, "大小", dest.stat().st_size, "bytes；review=pending，请核对后改为 pass")


def cmd_status(args):
    import subprocess
    plan = args.plan.resolve()
    for phase in ("images", "meshes"):
        r = subprocess.run([sys.executable, str(Path(__file__).with_name("plan.py")), "check", str(plan), phase],
                           capture_output=True, text=True)
        print("===", phase, "exit", r.returncode, "===")
        print(r.stdout.strip() or r.stderr.strip())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    a = sub.add_parser("init"); a.add_argument("plan", type=Path); a.set_defaults(func=cmd_init)
    a = sub.add_parser("prepare")
    a.add_argument("plan", type=Path); a.add_argument("asset"); a.add_argument("--view", default="front")
    a.add_argument("--prompt"); a.add_argument("--size", default=DEFAULT_SIZE)
    a.add_argument("--ref", action="append", help="云函数目录内的参考图文件名，可重复")
    a.add_argument("--func-dir", help="charRefGen 函数源码目录")
    a.add_argument("--out", type=Path)
    a.set_defaults(func=cmd_prepare)
    a = sub.add_parser("save")
    a.add_argument("plan", type=Path); a.add_argument("asset"); a.add_argument("view")
    a.add_argument("url"); a.add_argument("file"); a.add_argument("--note")
    a.set_defaults(func=cmd_save)
    a = sub.add_parser("status"); a.add_argument("plan", type=Path); a.set_defaults(func=cmd_status)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
