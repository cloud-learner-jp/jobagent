"""
LLM への接続（全エージェント共通）

LLM_PROVIDER で接続先を切り替える：demo / anthropic / bedrock。
未設定なら、ANTHROPIC_API_KEY があれば anthropic、無ければ demo（APIキー無しで画面を確認できる）。
"""
from __future__ import annotations

import os


def env_int(name: str, default: int) -> int:
    """整数の環境変数を読む。未設定・空・数字でない場合は既定値"""
    try:
        return int(os.getenv(name) or default)
    except ValueError:
        return default


def provider() -> str:
    """LLM の接続先を決める。キーが無ければデモモード"""
    p = os.getenv("LLM_PROVIDER")
    if p:
        return p
    if os.getenv("ANTHROPIC_API_KEY"):
        return "anthropic"
    return "demo"


def model_name() -> str:
    """記録用のモデル名（採点結果などに残す）"""
    p = provider()
    if p == "anthropic":
        return os.getenv("ANTHROPIC_MODEL_ID") or "claude-sonnet-5-5"
    if p == "bedrock":
        return os.getenv("BEDROCK_MODEL_ID") or "bedrock"
    return p


def build_model(max_tokens: int):
    """Strands のモデルを作る（デモモードでは呼ばない）"""
    p = provider()
    if p == "anthropic":
        from strands.models.anthropic import AnthropicModel

        return AnthropicModel(
            client_args={"api_key": os.environ["ANTHROPIC_API_KEY"]},
            # `or` で既定値：.env に「ANTHROPIC_MODEL_ID=」と空で書かれていても既定モデルを使う
            model_id=model_name(),
            max_tokens=max_tokens,
        )
    if p == "bedrock":
        from strands.models import BedrockModel

        # モデルIDはリージョンで異なる。Bedrock コンソールの「モデルカタログ」で確認して設定する
        return BedrockModel(
            model_id=os.environ["BEDROCK_MODEL_ID"],
            region_name=os.getenv("AWS_REGION", "ap-northeast-1"),
            max_tokens=max_tokens,
        )
    raise RuntimeError(f"unknown LLM_PROVIDER: {p}")
