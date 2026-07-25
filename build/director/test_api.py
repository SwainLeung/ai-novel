#!/usr/bin/env python3
"""Debug: test what director.py sends to the API"""
import json, urllib.request, urllib.error, sys, os

sys.stdout.reconfigure(encoding='utf-8')

prompt = open(sys.argv[1], 'r', encoding='utf-8').read()
content = '你是小说创作AI Director。严格遵循以下提示词生成JSON输出。\n\n' + prompt

messages = [{'role': 'system', 'content': content}]
payload = json.dumps({
    'model': 'agnes-2.0-flash',
    'messages': messages,
    'max_tokens': 16000,
    'temperature': 0.7
}).encode('utf-8')

print(f"Payload size: {len(payload)} bytes")
print(f"System content: {len(content)} chars")

req = urllib.request.Request(
    'https://apihub.agnes-ai.com/v1/chat/completions', payload)
req.add_header('Content-Type', 'application/json')
req.add_header('Authorization',
               'Bearer wk-BjrnwQkkj7F1tId7KMTQUnk93gNNuQf7ICrhUZrjvk6339az')

try:
    resp = urllib.request.urlopen(req, timeout=120)
    data = json.loads(resp.read())
    print('SUCCESS')
    print(data['choices'][0]['message']['content'][:300])
except urllib.error.HTTPError as e:
    print(f'HTTP ERROR {e.code}')
    print(e.read().decode('utf-8')[:500])
