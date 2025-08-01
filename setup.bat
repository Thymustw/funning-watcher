@echo off
setlocal

REM 檢查 venv 資料夾是否存在
if exist venv (
    echo 🔁 已存在虛擬環境 venv，略過建立
) else (
    echo ➕ 建立新的虛擬環境 venv...
    python -m venv venv
)

REM 啟用虛擬環境
call venv\Scripts\activate

REM 安裝 requirements.txt
pip install --upgrade pip
pip install -r requirements.txt

echo.
echo ✅ 虛擬環境已準備完成，套件安裝完畢
pause