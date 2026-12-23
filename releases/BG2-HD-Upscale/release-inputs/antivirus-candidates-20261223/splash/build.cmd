@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2019\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
cd /d "%~dp0"
cmake -S src -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_TRY_COMPILE_CONFIGURATION=Release >build.log 2>&1 || (type build.log & exit /b 1)
cmake --build build >>build.log 2>&1 || (type build.log & exit /b 1)
copy /y build\BG2HD-Splash.exe out >nul
cl /nologo /std:c++17 /utf-8 /EHsc parity.cpp user32.lib /Fe:parity.exe >nul || exit /b 1
cl /nologo /std:c++17 /EHsc /MT fixture.cpp /Fe:fixture\InfinityLoader.exe >nul || exit /b 1
dumpbin /nologo /dependents out\BG2HD-Splash.exe | findstr /i ".dll"
