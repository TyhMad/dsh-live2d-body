#!/usr/bin/env bash
# 一把跑完身体的四个接口：能力 → 词表 → 单个动作 → 一整句（带标记，按字位排期）
#
#   BODY_TOKEN=你的令牌 ./demo.sh
#
set -euo pipefail

URL="${BODY_URL:-http://127.0.0.1:17901}"
TOKEN="${BODY_TOKEN:-}"
AUTH=()
if [ -n "$TOKEN" ]; then AUTH=(-H "Authorization: Bearer $TOKEN"); fi

say() { printf '\n\033[1m== %s ==\033[0m\n' "$1"; }

say "1. 它有什么"
curl -sS "${AUTH[@]}" "$URL/capabilities" | head -c 600; echo

say "2. 词表（前 40 行）"
curl -sS "${AUTH[@]}" "$URL/prompt" | head -40

say "3. 立刻做个姿态"
curl -sS "${AUTH[@]}" -H 'Content-Type: application/json' \
  -d '{"type":"pose","name":"歪头","holdMs":2000}' "$URL/cmd"; echo

say "4. 一整句话 + 标记 + 动作（动作落在字位上）"
curl -sS "${AUTH[@]}" -H 'Content-Type: application/json' \
  -d '{
        "text": "主人主人[[前倾 眯眼]]，我有句话想跟你说，就是……[[脸红]]，我爱你",
        "acts": [{"type":"pose","name":"歪头","holdMs":2000}]
      }' "$URL/turn"; echo

say "5. 现在什么样"
curl -sS "${AUTH[@]}" "$URL/state" | head -c 400; echo
