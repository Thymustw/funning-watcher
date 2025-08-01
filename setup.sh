#!/bin/bash

# 檢查 venv 資料夾是否存在
if [ -d "venv" ]; then
    echo "🔁 已存在虛擬環境 venv，略過建立"
else
    echo "➕ 建立新的虛擬環境 venv..."
    python3 -m venv venv
fi

# 啟用虛擬環境
source venv/bin/activate

# 安裝 requirements.txt
pip install --upgrade pip
pip install -r requirements.txt

echo ""
echo "✅ 虛擬環境已準備完成，套件安裝完畢"