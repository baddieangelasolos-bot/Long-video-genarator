#!/usr/bin/env python3
"""Groq and Kilo Gateway (free, OpenAI-compatible) as extra model tiers next to Gemini (owner, 26 Dec 2026).
A chain entry 'groq:<model id>' or 'kilo:<model id>' is served here; an entry without such a prefix is a Gemini model.
Keys come from GROQ_API_KEY / KILO_API_KEY only; they are never printed."""
import base64
import os
import re

import requests

BASES = {'groq': 'https://api.groq.com/openai/v1', 'kilo': 'https://api.kilo.ai/api/gateway'}
GROQ_TPM = 8000            # free plan, tokens per minute per model (console.groq.com/docs/rate-limits, 26 Dec 2026)


class TooBig(Exception):
    """The request can never fit the provider's free tokens-per-minute limit: do not send it."""


def split(entry):
    """('groq'|'kilo', model) or (None, entry) for a Gemini model."""
    p, sep, m = entry.partition(':')
    return (p, m) if sep and p in BASES else (None, entry)


def key(provider):
    return os.environ.get(provider.upper() + '_API_KEY', '').strip()


def base(provider):
    return os.environ.get(provider.upper() + '_API_BASE', BASES[provider])


def headers(provider):
    return {'Authorization': 'Bearer ' + key(provider)}


def list_models(provider, timeout=30):
    r = requests.get(base(provider) + '/models', headers=headers(provider), timeout=timeout)
    r.raise_for_status()
    return r.json().get('data', [])


def request(provider, model, prompt, images=(), timeout=120):
    """One chat completion; returns the HTTP response."""
    content = prompt
    if images:
        content = [{'type': 'text', 'text': prompt}]
        for p in images:
            with open(p, 'rb') as f:
                url = 'data:image/jpeg;base64,' + base64.b64encode(f.read()).decode()
            content.append({'type': 'image_url', 'image_url': {'url': url}})
    body = {'model': model, 'messages': [{'role': 'user', 'content': content}], 'temperature': 0.2}
    extra = {}
    if provider == 'groq':
        size = len(prompt) // 3 + 2500 * len(images)                # rough token count, on the safe side
        if size > GROQ_TPM - 1500:
            raise TooBig('request is bigger than the free 8K tokens/minute')
        body['max_completion_tokens'] = min(2500 if images else 4000, GROQ_TPM - size - 200)
        if 'gpt-oss' in model:
            extra['reasoning_effort'] = 'low'
        elif 'qwen' in model:
            extra['reasoning_effort'] = 'none'
    else:
        body['max_tokens'] = 8000
    url = base(provider) + '/chat/completions'
    r = requests.post(url, headers=headers(provider), json={**body, **extra}, timeout=timeout)
    if r.status_code == 400 and extra:                               # a model that does not know the option
        r = requests.post(url, headers=headers(provider), json=body, timeout=timeout)
    return r


def text_of(response):
    """The answer text without any <think> block. Raises when the model returned none."""
    t = response.json()['choices'][0]['message'].get('content') or ''
    t = re.sub(r'<think>.*?</think>', '', t, flags=re.S).strip()
    if not t:
        raise ValueError('empty answer')
    return t
