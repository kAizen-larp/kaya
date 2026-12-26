@echo off
powershell -NoProfile -Command "foreach($d in 'Desktop','Startup'){ Remove-Item -ErrorAction SilentlyContinue (Join-Path ([Environment]::GetFolderPath($d)) 'Kaya.lnk') }"
echo Kaya will no longer start by itself. Quit it from its window, then you can delete this folder.
pause
