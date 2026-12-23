@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2019\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d "%~dp0"
rc /nologo version.rc
cl.exe /nologo /std:c++17 /utf-8 /EHsc /O2 /MD /guard:cf /LD BG2HDOptions.cpp version.res /link /Brepro /guard:cf /CETCOMPAT /OUT:BG2HDOptions.dll
dumpbin /nologo /exports BG2HDOptions.dll
