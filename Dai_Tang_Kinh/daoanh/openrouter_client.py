"""Adapter OpenRouter cho luồng PHÂN LOẠI THỬ (không phải bản dịch chính thức).

Quy tắc (CLAUDE.md §22): dịch chính thức chỉ bằng Codex. Kết quả OpenRouter chỉ ghi vào
bảng openrouter_trial, không bao giờ vào translation_cache.

Cấu hình:
  OPENROUTER_API_KEY  : đọc từ môi trường (không ghi vào code/DB/log)
  OPENROUTER_MODEL    : mặc định nvidia/nemotron-3.5-lightning:free
"""
import json
import os
import urllib.error
import urllib.request

OPENROUTER_URL = 'https://openrouter.ai/api/v1/chat/completions'
DEFAULT_MODEL = 'nvidia/nemotron-3.5-lightning:free'


class OpenRouterError(Exception):
    pass


def get_model():
    return os.environ.get('OPENROUTER_MODEL') or DEFAULT_MODEL


def chat(prompt, timeout=300, model=None, _opener=None):
    """Gọi chat completions. Trả (text, model_id). Lỗi → OpenRouterError (không lộ key)."""
    key = os.environ.get('OPENROUTER_API_KEY', '')
    if not key:
        raise OpenRouterError('missing_api_key')
    model = model or get_model()
    body = json.dumps({
        'model': model,
        'messages': [{'role': 'user', 'content': prompt}],
    }).encode('utf-8')
    req = urllib.request.Request(OPENROUTER_URL, data=body, method='POST', headers={
        'Authorization': 'Bearer ' + key,
        'Content-Type': 'application/json',
    })
    opener = _opener or urllib.request.urlopen
    try:
        with opener(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        raise OpenRouterError(f'http_{e.code}') from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise OpenRouterError('network_error') from None
    try:
        text = data['choices'][0]['message']['content']
    except (KeyError, IndexError, TypeError):
        raise OpenRouterError('bad_response') from None
    if not isinstance(text, str) or not text.strip():
        raise OpenRouterError('empty_response')
    return text, model
