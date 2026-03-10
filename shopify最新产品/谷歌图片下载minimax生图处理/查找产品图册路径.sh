#!/bin/bash
# 在常见位置查找「产品图册」文件夹，便于传给 upload_资料库到Drive.py
echo "正在查找「产品图册」…"
for base in "$HOME/Desktop" "$HOME/Documents" "$HOME/Downloads" "$HOME" "/Users/dora/Desktop/cursor——ai系统构建"; do
  if [ -d "$base/产品图册" ]; then
    echo "找到: $base/产品图册"
  fi
  find "$base" -maxdepth 3 -type d -name "*产品图册*" 2>/dev/null | head -20
done
echo "若上面有路径，复制后运行："
echo "  python3 upload_资料库到Drive.py --product-catalog \"<路径>\""
