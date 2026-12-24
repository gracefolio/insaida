@echo off
rem Turns off the design A demo and the Android phone. The main app stays on.
for /f "tokens=5" %%p in ('netstat -ano ^| findstr "127.0.0.1:8505" ^| findstr "LISTENING"') do taskkill /F /T /PID %%p
call "%LOCALAPPDATA%\Programs\orca\resources\bin\orca.cmd" emulator shutdown --device emulator-5554
echo Done. The main app is still on: http://localhost:8503
timeout /t 5 >nul 2>&1
