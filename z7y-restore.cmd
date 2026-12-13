@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
title z7y 1.1.0 - GitHub Restore
echo 尼尔号 · z7y 版本 1.1.0　从 GitHub 私有备份恢复程序
echo.
echo 需要使用有仓库访问权限的账号登录 GitHub CLI。
echo 总下载量约 3.3 GB。不会下载、覆盖或迁移你的角色存档。
where.exe gh >nul 2>nul
if errorlevel 1 (
 echo 请先安装 GitHub CLI，在终端运行 gh auth login 登录，再双击本文件。
 goto error
)
if not exist "z7y-recovered" mkdir "z7y-recovered"
cd /d "z7y-recovered" || goto error
if not exist "z7y-Windows-x64.zip" (
 echo 正在下载启动器、服务端和 GM 工作台……
 gh release download v1.1.0 --repo Z7Y-CCCCC/nieo-z7y --pattern "z7y-Windows-x64.zip" --dir .
 if errorlevel 1 goto error
)
echo 正在核对程序包和解压后的文件……
powershell.exe -NoLogo -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop';$h=[Security.Cryptography.SHA256]::Create();function Digest($s){try{[BitConverter]::ToString($h.ComputeHash($s)).Replace('-','')}finally{$s.Dispose()}};$p=[IO.Path]::GetFullPath('z7y-Windows-x64.zip');if((Digest ([IO.File]::OpenRead($p))) -ne '30c853cb0334d53a513b5147a32df5bed0530675c89706aed27d16bb5c633b71'){throw 'ZIP mismatch'};Add-Type -AssemblyName System.IO.Compression.FileSystem;if(-not [IO.Directory]::Exists('z7y')){[IO.Compression.ZipFile]::ExtractToDirectory($p,[IO.Path]::GetFullPath('.'))};$z=[IO.Compression.ZipFile]::OpenRead($p);try{foreach($e in $z.Entries){$f=[IO.Path]::GetFullPath($e.FullName);if((Digest ($e.Open())) -ne (Digest ([IO.File]::OpenRead($f)))){throw 'File mismatch'}}}finally{$z.Dispose();$h.Dispose()}"
if errorlevel 1 (
 echo 程序包或解压目录校验失败。请将本恢复脚本放入新的空文件夹再试，不要覆盖旧目录。
 goto error
)
if not exist "z7y\runtime\python.exe" goto error
if not exist "z7y\app\packaging\restore-release.py" goto error
call "z7y\app\packaging\python.cmd" "z7y\app\packaging\restore-release.py"
if errorlevel 1 goto error
echo.
echo 恢复完成。请双击 z7y-recovered\z7y\z7y.cmd 开始游戏。
pause
exit /b 0
:error
echo.
echo 恢复未完成。请检查仓库权限、磁盘空间和网络。已核实的分卷可续用。
pause
exit /b 1
