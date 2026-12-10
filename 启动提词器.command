#!/bin/bash
# 提词器 Mac 版：双击启动。关掉这个终端窗口（或按 Ctrl+C）就停止。
cd "$(dirname "$0")/app" || exit 1
printf '\033]0;提词器（关掉这个窗口就停止）\007'
echo
echo "  正在启动提词器，几秒钟就好 ..."
echo
PY=""
for p in python3 /usr/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3; do
  if command -v "$p" >/dev/null 2>&1 && "$p" -c "import ssl, http.server" >/dev/null 2>&1; then PY="$p"; break; fi
done
if [ -z "$PY" ]; then
  echo "  这台 Mac 还没有 Python 3。"
  echo "  · 如果刚才弹出「需要安装命令行开发者工具」，点「安装」，装好后重新双击本文件；"
  echo "  · 没弹的话，打开「终端」输入：xcode-select --install  回车，按提示装好再来。"
  echo
  read -n 1 -s -r -p "  按任意键关闭 ..."
  exit 1
fi
"$PY" -u server.py "$@"
echo
echo "  提词器已经停了。如果上面有报错，把这个窗口截图发到项目 Issues。"
read -n 1 -s -r -p "  按任意键关闭 ..."
