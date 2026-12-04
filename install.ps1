# 安装：把插件放进 DSH、起服务、可选开桌面窗口
# 用法：
#   powershell -ExecutionPolicy Bypass -File install.ps1 -DshRoot "C:\path\to\dsh"
#   powershell -ExecutionPolicy Bypass -File install.ps1 -DshRoot ... -ModelDir "D:\models\xxx"
param(
  [Parameter(Mandatory = $true)][string]$DshRoot,
  [string]$ModelDir = '',
  [switch]$NoDesktop
)

$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path

if (-not (Test-Path $DshRoot)) { throw "DSH 目录不存在：$DshRoot" }

$pluginDir = Join-Path $DshRoot 'plugins\body'
$liveDir = Join-Path $DshRoot 'live2d'

New-Item -ItemType Directory -Force -Path $pluginDir | Out-Null
New-Item -ItemType Directory -Force -Path $liveDir | Out-Null

Copy-Item (Join-Path $here 'plugins\body\*') $pluginDir -Force
Copy-Item (Join-Path $here 'live2d\body.js') $liveDir -Force
Copy-Item (Join-Path $here 'live2d\body-server.mjs') $liveDir -Force
Copy-Item (Join-Path $here 'live2d\index.html') $liveDir -Force
Copy-Item (Join-Path $here 'live2d\playground.html') $liveDir -Force
Copy-Item (Join-Path $here 'live2d\vocab.json') $liveDir -Force
Copy-Item (Join-Path $here 'live2d\lexicon.json') $liveDir -Force
Copy-Item (Join-Path $here 'live2d\launch-desktop.ps1') $liveDir -Force
New-Item -ItemType Directory -Force -Path (Join-Path $liveDir 'desktop') | Out-Null
Copy-Item (Join-Path $here 'live2d\desktop\*') (Join-Path $liveDir 'desktop') -Force

# vendor（pixi / cubism4 / Cubism Core）：有就一起搬过去，没有就提示先跑 get-vendor.ps1
$vendorSrc = Join-Path $here 'live2d\vendor'
$vendorDst = Join-Path $liveDir 'vendor'
New-Item -ItemType Directory -Force -Path $vendorDst | Out-Null
if (Test-Path $vendorSrc) { Copy-Item (Join-Path $vendorSrc '*.js') $vendorDst -Force -ErrorAction SilentlyContinue }
$missing = @('pixi.min.js', 'cubism4.min.js', 'live2dcubismcore.min.js') | Where-Object { -not (Test-Path (Join-Path $vendorDst $_)) }
if ($missing.Count -gt 0) {
  Write-Host ("[!] 缺 vendor：{0}" -f ($missing -join ', ')) -ForegroundColor Yellow
  Write-Host '    先跑：powershell -ExecutionPolicy Bypass -File "' -NoNewline
  Write-Host ((Join-Path $here 'scripts\get-vendor.ps1') + '"') -NoNewline
  Write-Host '（Cubism Core 要你自己从 Live2D 官网下，见 live2d\vendor\README.md）'
  Write-Host '    下完再重跑本脚本，vendor 会一起搬过去。'
}
$animsDst = Join-Path $liveDir 'anims'
if (Test-Path (Join-Path $here 'live2d\anims')) {
  New-Item -ItemType Directory -Force -Path $animsDst | Out-Null
  Copy-Item (Join-Path $here 'live2d\anims\*.json') $animsDst -Force
  Write-Host "[ok] 动作 $(@(Get-ChildItem $animsDst -File).Count) 段 -> $animsDst"
}

# body-server 需要 ws；装到渲染目录里，Node 才找得到
$pkg = Join-Path $liveDir 'package.json'
if (-not (Test-Path $pkg)) {
  $pkgSrc = Join-Path $here 'package.json'
  if (Test-Path $pkgSrc) {
    # 直接用仓库里那份（带 version，服务端的 /capabilities 要读它）
    Copy-Item -LiteralPath $pkgSrc -Destination $pkg -Force
  } else {
    $json = '{ "name": "live2d-body-runtime", "private": true, "version": "0.0.0", "dependencies": { "ws": "^8.18.0" } }'
    [System.IO.File]::WriteAllText($pkg, $json, (New-Object System.Text.UTF8Encoding($false)))
  }
}
if (-not (Test-Path (Join-Path $liveDir 'node_modules\ws'))) {
  Write-Host '[get] 安装 ws（body-server 的唯一依赖）...'
  Push-Location $liveDir
  try { & npm install --omit=dev --no-audit --no-fund } finally { Pop-Location }
}

Write-Host "[ok] 插件 -> $pluginDir"
Write-Host "[ok] 渲染 -> $liveDir"

if ($ModelDir) {
  if (-not (Test-Path $ModelDir)) { throw "模型目录不存在：$ModelDir" }
  $env:LIVE2D_MODEL_DIR = $ModelDir
  Write-Host "[ok] 本次进程内已设 LIVE2D_MODEL_DIR=$ModelDir"
  Write-Host ('     要长期生效：setx LIVE2D_MODEL_DIR "' + $ModelDir + '"')
}

Write-Host ''
Write-Host '下一步：'
$getVendor = Join-Path $here 'scripts\get-vendor.ps1'
Write-Host ('  0) 缺 vendor 就先跑：powershell -ExecutionPolicy Bypass -File "' + $getVendor + '"')
Write-Host ('     （pixi / cubism4 自动下；Cubism Core 要你自己从 Live2D 官网下，见 live2d\vendor\README.md）')
Write-Host "  1) 起服务：node `"$(Join-Path $liveDir 'body-server.mjs')`""
Write-Host '  2) 打开  http://127.0.0.1:17901/      试播台：http://127.0.0.1:17901/playground'
if (-not $NoDesktop) {
  Write-Host "  3) 桌面窗口：powershell -ExecutionPolicy Bypass -File `"$(Join-Path $liveDir 'launch-desktop.ps1')`""
}
Write-Host '  4) 重启 DSH，让插件加载；工具的 baseUrl 在 plugins\body\plugin.json 里改'
