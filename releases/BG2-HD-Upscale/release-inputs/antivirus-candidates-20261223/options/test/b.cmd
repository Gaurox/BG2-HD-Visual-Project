@call "C:\Program Files (x86)\Microsoft Visual Studio\2019\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
@cd /d "%~dp0"
@cl /nologo /LD common.cpp /Fe:InfinityLoaderCommon.dll
@cl /nologo /EHsc /LD provider.cpp /Fe:LuaProvider.dll
@cl /nologo /EHsc host.cpp /Fe:host.exe
@dumpbin /nologo /exports LuaProvider.dll | findstr /i "pcallk openlibs newstate"
@dumpbin /nologo /dependents /exports ..\BG2HDOptions.dll
