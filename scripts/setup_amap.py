"""高德 amap-gui key 引导式配置向导。

输入：交互式（开浏览器引导申请 + 粘贴 key）或非交互（--key/--secret 直接配）。
输出：写入项目根 .env（AMAP_KEY / AMAP_SECURITY_KEY）+ 轻量验证。

为什么脚本化：让开源用户一条命令完成 key 配置，避免手动查文档/拷贝/设环境变量。
gh auth login / gcloud auth 的套路——还是要用户自己申请 key（高德机制不允许授权代理），
但流程顺滑到一条命令。.env 被 .gitignore 忽略，key 不入库。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import Optional

AMAP_CONSOLE_URL = "https://console.amap.com/dev/key/app"


# --- 纯函数 ------------------------------------------------------------------
def validate_key_format(key: str) -> bool:
    """宽松校验：strip 后长度>=16 且字母数字。高德 key 通常 32 位 hex。"""
    k = (key or "").strip()
    return len(k) >= 16 and k.isalnum()


def mask_key(key: str) -> str:
    """打码显示：长 key 留首尾各 4，短 key 留首 2 + 星。"""
    k = (key or "").strip()
    if not k:
        return "***"
    if len(k) <= 8:
        return k[:2] + "***"
    return k[:4] + "*" * 6 + k[-4:]


def build_env_content(key: str, secret: str) -> str:
    return (f"# 高德 amap-gui 配置（setup_amap.py 生成）\n"
            f"# 申请：{AMAP_CONSOLE_URL}  服务平台选 Web端(JS API)\n"
            f"AMAP_KEY={key.strip()}\n"
            f"AMAP_SECURITY_KEY={secret.strip()}\n")


def write_env_file(path, key: str, secret: str) -> None:
    Path(path).write_text(build_env_content(key, secret), encoding="utf-8")


def parse_env_file(path) -> Optional[dict]:
    p = Path(path)
    if not p.exists():
        return None
    cfg = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        k, v = k.strip(), v.strip()
        if k == "AMAP_KEY":
            cfg["amap_key"] = v
        elif k == "AMAP_SECURITY_KEY":
            cfg["amap_security_key"] = v
    return cfg or None


def detect_config(env_file=None) -> Optional[dict]:
    """先查环境变量，再查 .env 文件（环境变量优先）。返回 dict 或 None。"""
    key = os.environ.get("AMAP_KEY")
    secret = os.environ.get("AMAP_SECURITY_KEY")
    file_cfg = parse_env_file(env_file) if env_file else None
    final_key = key or (file_cfg or {}).get("amap_key")
    final_secret = secret or (file_cfg or {}).get("amap_security_key")
    if not (final_key and final_secret):
        return None
    return {"amap_key": final_key, "amap_security_key": final_secret}


# --- 交互向导 ----------------------------------------------------------------
def _open_console() -> None:
    try:
        webbrowser.open(AMAP_CONSOLE_URL)
        print(f"  → 已打开浏览器：{AMAP_CONSOLE_URL}")
    except Exception:
        print(f"  → 浏览器没自动打开，手动访问：{AMAP_CONSOLE_URL}")


def _verify_lightweight(amap_cli: str = "amap-gui") -> bool:
    """轻量验证：amap-gui status 能跑通（只验证 CLI 装好，不依赖 key）。"""
    try:
        r = subprocess.run([amap_cli, "status"], capture_output=True,
                           text=True, encoding="utf-8", timeout=10)
        return r.returncode == 0
    except Exception:
        return False


def interactive_setup(env_path: Path, amap_cli: str = "amap-gui") -> int:
    print("\n🔧 高德 amap-gui 配置向导\n")
    print("需要申请 Web端(JS API) 的 Key + 安全密钥，约 5 分钟。\n")

    print("[1/4] 打开高德控制台（请在浏览器完成申请）...")
    _open_console()
    print("  流程：创建应用 → 添加 Key → 服务平台选「Web端(JS API)」→ 拿 Key + 安全密钥\n")

    print("[2/4] 把申请到的 Key 粘贴到这里（32 位字母数字）：")
    key = input("  Key > ").strip()
    if not validate_key_format(key):
        print("  ✗ Key 格式不对（太短或非字母数字），中止。检查后重跑。")
        return 1

    print("[3/4] 把安全密钥粘贴到这里：")
    secret = input("  安全密钥 > ").strip()
    if not secret:
        print("  ✗ 安全密钥为空，中止。")
        return 1

    print("[4/4] 写入 .env 并验证...")
    write_env_file(env_path, key, secret)
    print(f"  → 已写入 {env_path}（已被 .gitignore 忽略，不会进 git）")
    print(f"  → Key 打码：{mask_key(key)}  |  密钥打码：{mask_key(secret)}")
    if _verify_lightweight(amap_cli):
        print("  → amap-gui CLI 可调用 ✓")
    else:
        print("  → ⚠ amap-gui status 未通过（CLI 未装/不在 PATH），route/markers 暂不可用")
    print("\n✅ 配置完成。现在可以跑 sync_to_amap.py 的 route/markers 模式。")
    print("   验证：amap-gui start && python scripts/sync_to_amap.py --mode route --input route_plan.json")
    return 0


# --- CLI ---------------------------------------------------------------------
def main(argv=None) -> int:
    """CLI:
    交互向导： python3 scripts/setup_amap.py
    非交互：   python3 scripts/setup_amap.py --key KEY --secret SECRET
    检查现状： python3 scripts/setup_amap.py --check
    """
    parser = argparse.ArgumentParser(description="高德 amap-gui key 引导式配置向导")
    parser.add_argument("--key", help="非交互：直接传 Key")
    parser.add_argument("--secret", help="非交互：直接传安全密钥")
    parser.add_argument("--check", action="store_true", help="只检查当前配置，不修改")
    parser.add_argument("--env-file", help=".env 路径，默认项目根", default=None)
    parser.add_argument("--amap-cli", default="amap-gui", help="amap-gui 可执行路径")
    args = parser.parse_args(argv)

    project_root = Path(__file__).resolve().parent.parent
    env_path = Path(args.env_file) if args.env_file else project_root / ".env"

    if args.check:
        cfg = detect_config(env_file=env_path)
        if cfg:
            print(f"✅ 已配置（{env_path}）")
            print(f"   Key:   {mask_key(cfg['amap_key'])}")
            print(f"   密钥: {mask_key(cfg['amap_security_key'])}")
        else:
            print(f"❌ 未配置。运行 `python scripts/setup_amap.py` 开始向导。")
        return 0

    if args.key and args.secret:
        if not validate_key_format(args.key):
            print("✗ Key 格式不对，中止。")
            return 1
        write_env_file(env_path, args.key, args.secret)
        print(f"✅ 已写入 {env_path}，Key 打码 {mask_key(args.key)}")
        return 0

    # 默认：交互向导（已配置则确认覆盖）
    existing = detect_config(env_file=env_path)
    if existing:
        print(f"已检测到配置（Key: {mask_key(existing['amap_key'])}）。")
        ans = input(f"重新配置会覆盖 {env_path}，继续？(y/N) ").strip().lower()
        if ans != "y":
            print("已取消。")
            return 0
    return interactive_setup(env_path, amap_cli=args.amap_cli)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # Windows 命令行直接运行时强制 UTF-8 输出
    sys.exit(main())
