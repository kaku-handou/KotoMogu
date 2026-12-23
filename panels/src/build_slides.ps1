# 説明スライド（slides.html）を横長 16:9 の PDF にする。
# PowerShell で： & C:\KotoMogu\panels\src\build_slides.ps1
# フォントとアイコンをネットから読むので、ネットにつないで実行する。
$chrome = "C:\Program Files\Google\Chrome\Application\chrome.exe"
$here = $PSScriptRoot
$out = Join-Path (Split-Path $here -Parent) "KOTOHA_slides_2127.pdf"
$page = "file:///" + ((Join-Path $here "slides.html") -replace "\\", "/")
& $chrome --headless=new --disable-gpu --no-pdf-header-footer --virtual-time-budget=20000 `
  --user-data-dir="$env:TEMP\kotoha-print" --print-to-pdf="$out" $page | Out-Null  # Chrome が終わるまで待つ
Write-Host "できた：$out"
