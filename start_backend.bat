@echo off
cd /d "D:\Pramaan AI"
call ".\venv310\Scripts\activate.bat"
python -m uvicorn api:app --host 127.0.0.1 --port 8000
