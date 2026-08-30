@echo off
setlocal enabledelayedexpansion

echo ============================================
echo   LLM Notebook - Document Generator
echo ============================================
echo.

REM Step 1: Check Node.js
echo [Step 1/4] Checking Node.js...
where node >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Node.js is not installed or not in PATH.
    echo Please install Node.js from https://nodejs.org/
    goto :fail
)
for /f "tokens=*" %%v in ('node -v') do echo   Node.js version: %%v

REM Step 2: Check/Install docx package
echo.
echo [Step 2/4] Checking docx package...
node -e "require('docx')" >nul 2>&1
if %ERRORLEVEL% equ 0 (
    echo   docx package is already available.
) else (
    echo   docx package not found. Installing locally...
    cd /d "%~dp0"
    if exist package.json (
        call npm install --production 2>&1
    ) else (
        call npm install docx 2>&1
    )
    if !ERRORLEVEL! neq 0 (
        echo   [ERROR] Failed to install docx package.
        goto :fail
    )
    echo   docx package installed successfully.
)

REM Step 3: Run the generator script
echo.
echo [Step 3/4] Running generate-doc.js...
cd /d "%~dp0"
node generate-doc.js
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Script execution failed.
    goto :fail
)

REM Step 4: Verify output
echo.
echo [Step 4/4] Verifying output file...
if exist "%~dp0project-document.docx" (
    for %%A in ("%~dp0project-document.docx") do (
        set "size=%%~zA"
        set /a "sizeKB=%%~zA/1024"
    )
    echo   [SUCCESS] project-document.docx generated!
    echo   File size: !sizeKB! KB ^(!size! bytes^)
    echo   Location: %~dp0project-document.docx
) else (
    echo [ERROR] project-document.docx was not created.
    goto :fail
)

echo.
echo ============================================
echo   Document generation complete!
echo ============================================
goto :end

:fail
echo.
echo [FAILED] Document generation failed.
echo Please check the error messages above.

:end
pause
