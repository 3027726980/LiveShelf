# LHF · 2026-12-25 · 使用已安装锁定依赖的 Python 3.12 环境生成 Windows 目录版。
param(
    [string]$Python = 'python.exe',
    [string]$BuildRoot = (Join-Path $PSScriptRoot 'build')
)
$ErrorActionPreference='Stop'
if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'tools\exiftool.exe'))) {
    throw '请先将 ExifTool Windows 版及 exiftool_files 放到 tools 下。'
}
$job = Join-Path $BuildRoot ('package-' + [guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $job | Out-Null
$job = (Resolve-Path -LiteralPath $job).Path
$env:PYINSTALLER_CONFIG_DIR = Join-Path $job 'pyinstaller'
$env:PYTHONDONTWRITEBYTECODE='1'
& $Python (Join-Path $PSScriptRoot 'tools\make_icon.py')
if ($LASTEXITCODE -ne 0) {throw '无法生成图标。'}
$heifLibrary = & $Python -c "import pathlib,sysconfig;print(next(pathlib.Path(sysconfig.get_path('platlib')).glob('libheif*.dll')))"
if ($LASTEXITCODE -ne 0) {throw '缺少 pillow-heif DLL。'}
$arguments = @(
    '-m','PyInstaller','--clean','--onedir','--windowed','--noupx',
    '--name','LiveShelf','--icon',(Join-Path $PSScriptRoot 'tools\liveshelf.ico'),
    '--distpath',(Join-Path $job 'dist'),'--specpath',$job,'--workpath',(Join-Path $job 'tmp'),
    '--hidden-import','_pillow_heif','--add-binary',($heifLibrary + ';.'),
    '--copy-metadata','pillow-heif','--copy-metadata','Pillow','--copy-metadata','PySide6-Essentials',
    (Join-Path $PSScriptRoot 'src\liveshelf.py')
)
& $Python @arguments
if ($LASTEXITCODE -ne 0) {throw '打包失败。'}
$distribution = Join-Path $job 'dist\LiveShelf'
$toolDir = New-Item -ItemType Directory -Path (Join-Path $distribution 'tools')
foreach ($name in @('exiftool.exe','exiftool_files','liveshelf.ico','exiftool-LICENSE.txt','exiftool-README.txt')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot "tools\$name") -Destination $toolDir.FullName -Recurse
}
$instructions = Join-Path $PSScriptRoot 'README.md'
if (Test-Path -LiteralPath $instructions) { Copy-Item -LiteralPath $instructions -Destination $distribution }
Write-Output $distribution
