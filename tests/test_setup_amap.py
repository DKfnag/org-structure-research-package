"""setup_amap 测试 —— 高德 key 引导式配置向导。

纯函数（validate/mask/build/parse/write/detect）直接测；
交互流程（webbrowser/input）不测，靠独立运行测试覆盖脚本可执行性。
detect_config 用 monkeypatch 测环境变量分支。
"""
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.setup_amap import (
    validate_key_format, mask_key, build_env_content,
    write_env_file, parse_env_file, detect_config,
)


# --- validate_key_format -----------------------------------------------------
def test_validate_key_format_accepts_typical_32hex():
    assert validate_key_format("a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4")


def test_validate_key_format_rejects_empty_and_short():
    assert not validate_key_format("")
    assert not validate_key_format("abc")            # 太短


def test_validate_key_format_strips_whitespace():
    assert validate_key_format("  a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4  ")


# --- mask_key ----------------------------------------------------------------
def test_mask_key_hides_middle_keeps_ends():
    masked = mask_key("a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4")
    assert masked.startswith("a1b2")
    assert masked.endswith("c3d4")
    assert "*" in masked
    assert "e5f6a1b2c3d4e5f6" not in masked          # 中段不暴露


def test_mask_key_short_value_has_stars():
    assert "*" in mask_key("abc123")


# --- build_env_content -------------------------------------------------------
def test_build_env_content_format():
    content = build_env_content("mykey123", "mysecret456")
    assert "AMAP_KEY=mykey123" in content
    assert "AMAP_SECURITY_KEY=mysecret456" in content


# --- write_env_file / parse_env_file roundtrip -------------------------------
def test_write_env_file_creates_with_keys(tmp_path):
    env_path = tmp_path / ".env"
    write_env_file(env_path, "keyabc", "secretxyz")
    text = env_path.read_text(encoding="utf-8")
    assert "AMAP_KEY=keyabc" in text
    assert "AMAP_SECURITY_KEY=secretxyz" in text


def test_parse_env_file_reads_existing(tmp_path):
    env_path = tmp_path / ".env"
    env_path.write_text("AMAP_KEY=kkk\nAMAP_SECURITY_KEY=sss\nOTHER=1\n# 注释\n",
                        encoding="utf-8")
    cfg = parse_env_file(env_path)
    assert cfg["amap_key"] == "kkk"
    assert cfg["amap_security_key"] == "sss"


def test_parse_env_file_missing_returns_none(tmp_path):
    assert parse_env_file(tmp_path / ".env") is None


# --- detect_config -----------------------------------------------------------
def test_detect_config_from_env_var(monkeypatch):
    monkeypatch.setenv("AMAP_KEY", "envkey1234567890ab")
    monkeypatch.setenv("AMAP_SECURITY_KEY", "envsecret")
    cfg = detect_config(env_file=Path("/nonexistent/.env"))
    assert cfg["amap_key"] == "envkey1234567890ab"
    assert cfg["amap_security_key"] == "envsecret"


def test_detect_config_from_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("AMAP_KEY", raising=False)
    monkeypatch.delenv("AMAP_SECURITY_KEY", raising=False)
    env_path = tmp_path / ".env"
    env_path.write_text("AMAP_KEY=filekey\nAMAP_SECURITY_KEY=filesecret\n", encoding="utf-8")
    cfg = detect_config(env_file=env_path)
    assert cfg["amap_key"] == "filekey"


def test_detect_config_env_var_overrides_file(tmp_path, monkeypatch):
    """环境变量优先于 .env 文件。"""
    monkeypatch.setenv("AMAP_KEY", "envwins")
    monkeypatch.delenv("AMAP_SECURITY_KEY", raising=False)
    env_path = tmp_path / ".env"
    env_path.write_text("AMAP_KEY=filekey\nAMAP_SECURITY_KEY=filesecret\n", encoding="utf-8")
    cfg = detect_config(env_file=env_path)
    assert cfg["amap_key"] == "envwins"              # 环境变量赢
    assert cfg["amap_security_key"] == "filesecret"  # 文件补


def test_detect_config_returns_none_when_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("AMAP_KEY", raising=False)
    monkeypatch.delenv("AMAP_SECURITY_KEY", raising=False)
    assert detect_config(env_file=tmp_path / ".env") is None


# --- 独立运行 -----------------------------------------------------------------
def test_script_runs_standalone_via_command_line():
    root = Path(__file__).resolve().parent.parent
    r = subprocess.run(
        [sys.executable, str(root / "scripts" / "setup_amap.py"), "--help"],
        capture_output=True, text=True, cwd=str(root), encoding="utf-8")
    assert r.returncode == 0, f"命令行直接运行失败: {r.stderr}"
    assert "key" in r.stdout.lower() or "amap" in r.stdout.lower()
