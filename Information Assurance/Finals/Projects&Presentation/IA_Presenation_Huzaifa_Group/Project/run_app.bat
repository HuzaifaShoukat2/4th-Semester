@echo off
cd /d "%~dp0"
set "PYTHON_EXE=C:\Users\Huzaifa\AppData\Local\Python\pythoncore-3.15-64\python.exe"

if exist "%PYTHON_EXE%" (
    "%PYTHON_EXE%" -m streamlit run app.py
) else (
    python -m streamlit run app.py
)
pause
