"""LLM呼び出しの抽象レイヤー。litellm経由で複数プロバイダーに対応する。

モデル指定例:
  anthropic/claude-sonnet-4-6   (Anthropic)
  openai/gpt-4o                 (OpenAI)
  gemini/gemini-1.5-pro         (Google)
  azure/gpt-4o                  (Azure OpenAI)
  openai/mistral-large           (OpenAI互換エンドポイント)

対応する環境変数:
  ANTHROPIC_API_KEY
  OPENAI_API_KEY
  GEMINI_API_KEY
  AZURE_API_KEY + AZURE_API_BASE + AZURE_API_VERSION
"""
from __future__ import annotations

import os

import litellm

# litellmのデバッグログを抑制
litellm.suppress_debug_info = True
litellm.set_verbose = False


def get_model() -> str:
    """環境変数 PSAUTO_MODEL からモデルを取得する。未設定時はデフォルトを返す。"""
    return os.environ.get("PSAUTO_MODEL", "anthropic/claude-sonnet-4-6")


async def chat(
    prompt: str,
    model: str | None = None,
    max_tokens: int = 1024,
) -> str:
    """単一のユーザープロンプトを送信し、テキスト応答を返す。"""
    m = model or get_model()
    response = await litellm.acompletion(
        model=m,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content.strip()


def render(template: str, **kwargs: str) -> str:
    """プロンプトテンプレートに値を差し込む。

    str.format() は使わない。プロンプト内のJSON例に含まれる
    リテラルの波括弧 {} を誤って置換対象にしてしまうため、
    既知のキー {key} のみを明示的に置換する。
    """
    result = template
    for key, value in kwargs.items():
        result = result.replace("{" + key + "}", str(value))
    return result


def strip_codeblock(text: str) -> str:
    """LLMがコードブロックで囲んで返す場合を除去する。"""
    if text.startswith("```"):
        lines = text.split("\n")
        # 最初と最後の```行を除く
        inner = lines[1:] if lines[-1].strip() == "```" else lines[1:]
        if inner and inner[-1].strip() == "```":
            inner = inner[:-1]
        return "\n".join(inner)
    return text
