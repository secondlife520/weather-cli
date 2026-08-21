import pathlib
import httpx
from typing import Optional


API_KEY_DEFAULT_PATH = pathlib.Path("C:/Users/yawu hu/Desktop/learn/hermes-agent/agentlearn/notes/api-keys.txt")


class DeepSeekError(Exception):
    pass


async def call_deepseek_async(
    prompt: str,
    api_key_path: Optional[pathlib.Path] = None,
    timeout: float = 30.0,
):
    """异步调用 DeepSeek Chat-completions API 并返回文本结果。

    读取 API key（首行）并使用 httpx.AsyncClient 发起 POST 请求。
    抛出 DeepSeekError 用于上层友好提示。
    """
    if api_key_path is None:
        api_key_path = API_KEY_DEFAULT_PATH

    # 读取 API key（同步读取足够快；若需要完全异步可使用 aiofiles）
    try:
        with api_key_path.open("r", encoding="utf-8") as f:
            api_key = f.readline().strip()
    except FileNotFoundError as exc:
        raise DeepSeekError(f"API key file not found: {api_key_path}") from exc

    if not api_key:
        raise DeepSeekError("API key is empty")

    url = "https://api.deepseek.com/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}"}
    payload = {
        "model": "deepseek-chat",
        "messages": [{"role": "user", "content": prompt}],
    }

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
    except httpx.HTTPStatusError as exc:
        # 将状态码信息封装上层可理解的错误
        raise DeepSeekError(f"DeepSeek returned HTTP {exc.response.status_code}") from exc
    except httpx.RequestError as exc:
        raise DeepSeekError(f"Network error when calling DeepSeek: {exc}") from exc

    try:
        data = resp.json()
    except ValueError as exc:
        raise DeepSeekError("DeepSeek returned non-JSON response") from exc

    # 兼容 OpenAI 风格的响应：choices[0].message.content
    try:
        return data["choices"][0]["message"]["content"]
    except Exception as exc:
        raise DeepSeekError("Unexpected DeepSeek response shape") from exc


# 方便同步调用的外层包装（供 CLI 使用）
def call_deepseek(prompt: str, api_key_path: Optional[str] = None, timeout: float = 30.0) -> str:
    api_path = pathlib.Path(api_key_path) if api_key_path else None
    return __import__("asyncio").run(call_deepseek_async(prompt, api_key_path=api_path, timeout=timeout))
