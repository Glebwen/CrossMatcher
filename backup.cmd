@echo off
setlocal

set "ROOT=%~dp0"
set "PG_BIN=C:\Program Files\PostgreSQL\17\bin"
set "BACKUP_ROOT=%ROOT%backups"

if not exist "%BACKUP_ROOT%" mkdir "%BACKUP_ROOT%"
if not exist "%BACKUP_ROOT%" exit /b 1

set "STAMP="
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HH-mm-ss"') do set "STAMP=%%i"

if not defined STAMP exit /b 1

set "TARGET=%BACKUP_ROOT%\%STAMP%"
set "LOG=%BACKUP_ROOT%\backup.log"

mkdir "%TARGET%"
if errorlevel 1 goto failed

echo [%date% %time%] Backup started >> "%LOG%"

echo Backing up knowledge database...

"%PG_BIN%\pg_dump.exe" ^
    -h localhost ^
    -p 5432 ^
    -U sputnik_knowledge_user ^
    -d sputnik_knowledge ^
    -w ^
    -F c ^
    -f "%TARGET%\sputnik_knowledge.dump" >> "%LOG%" 2>&1

if errorlevel 1 goto failed

echo Backing up shop database...

"%PG_BIN%\pg_dump.exe" ^
    -h localhost ^
    -p 5432 ^
    -U sputnik_shop_user ^
    -d sputnik_shop ^
    -w ^
    -F c ^
    -f "%TARGET%\sputnik_shop.dump" >> "%LOG%" 2>&1

if errorlevel 1 goto failed

echo Checking backup archives...

"%PG_BIN%\pg_restore.exe" -l "%TARGET%\sputnik_knowledge.dump" > nul 2>> "%LOG%"

if errorlevel 1 goto failed

"%PG_BIN%\pg_restore.exe" -l "%TARGET%\sputnik_shop.dump" > nul 2>> "%LOG%"

if errorlevel 1 goto failed

echo Backing up media files...

robocopy "%ROOT%sputnik-shop\backend\media" "%TARGET%\media" /E /R:2 /W:2 >> "%LOG%" 2>&1

if errorlevel 8 goto failed

echo [%date% %time%] Backup completed: %TARGET% >> "%LOG%"

echo %STAMP% > "%TARGET%\SUCCESS.txt"
echo %STAMP% > "%BACKUP_ROOT%\last_success.txt"

echo Backup completed successfully.
echo %TARGET%

exit /b 0

:failed

echo [%date% %time%] Backup failed: %TARGET% >> "%LOG%"

echo Backup failed.
echo See %LOG%

exit /b 1