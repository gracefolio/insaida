@echo off
rem Opens the app on the Android phone inside Orca. Run start_web.bat first.
set "ADB=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"
set "ORCA=%LOCALAPPDATA%\Programs\orca\resources\bin\orca.cmd"
echo Starting the phone. This can take about 30 seconds...
call "%ORCA%" emulator attach Medium_Phone_API_37.0 --focus
"%ADB%" wait-for-device
"%ADB%" reverse tcp:8503 tcp:8503
"%ADB%" reverse tcp:8505 tcp:8505
"%ADB%" shell am start -a android.intent.action.VIEW -d http://localhost:8503 com.android.chrome
if errorlevel 1 pause
