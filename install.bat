@echo off
setlocal
cd /d "%~dp0"
title Installing Kaya
set "PY="
for %%v in (3.13 3.12 3.11 3.10) do if not defined PY (
  py -%%v -c "import sys" >nul 2>&1 && set "PY=py -%%v"
)
if not defined PY (
  echo Python was not found. Installing Python 3.12 from Microsoft's package manager...
  winget install --id Python.Python.3.12 -e --scope user --accept-package-agreements --accept-source-agreements
  if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set "PY="%LocalAppData%\Programs\Python\Python312\python.exe""
)
if not defined PY goto nopython

echo [1/3] Setting up a private Python for Kaya...
if not exist ".venv\Scripts\python.exe" %PY% -m venv .venv
if errorlevel 1 goto failed
echo [2/3] Installing parts...
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
echo [3/3] Downloading the offline speech model, about 40 MB...
".venv\Scripts\python.exe" -c "from vosk import Model; Model(model_name='vosk-model-small-en-us-0.15')"
if errorlevel 1 goto failed

powershell -NoProfile -Command "foreach($d in 'Desktop','Startup'){ Remove-Item -ErrorAction SilentlyContinue (Join-Path ([Environment]::GetFolderPath($d)) 'Nex.lnk') }; $s=New-Object -ComObject WScript.Shell; foreach($d in 'Desktop','Startup'){ $l=$s.CreateShortcut((Join-Path ([Environment]::GetFolderPath($d)) 'Kaya.lnk')); $l.TargetPath=(Join-Path $pwd '.venv\Scripts\pythonw.exe'); $l.Arguments=$(if($d -eq 'Desktop'){'kaya.py --show'}else{'kaya.py'}); $l.WorkingDirectory=$pwd.Path; $l.Save() }"
echo.
echo Done. Kaya is listening now, out of sight, and will be every time you sign in to Windows.
start "" ".venv\Scripts\pythonw.exe" kaya.py
timeout /t 6 >nul
exit /b 0

:nopython
echo Could not install Python. Get Python 3.12 from python.org, then run this again.
pause
exit /b 1
:failed
echo.
echo Setup stopped. The message above says why.
pause
exit /b 1
