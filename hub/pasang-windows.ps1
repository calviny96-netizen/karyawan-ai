# Pasang / perbarui bot Kantor AI di laptop Windows.
#   Buka PowerShell, lalu jalankan:   irm __HUB_URL__/pasang.ps1 | iex
# Yang dibutuhkan: kode kantor (dari admin) dan token Notion bot (dari CTO). Program diambil dari server kantor.
$ErrorActionPreference = "Stop"
$HUB = "__HUB_URL__"
$DIR = if ($env:KANTOR_DIR) { $env:KANTOR_DIR } else { Join-Path $HOME "Kantor AI" }

Write-Host ""
Write-Host "Pasang bot Kantor AI di laptop ini"
Write-Host "   Folder: $DIR"
Write-Host ""

# Python asli (bukan pintasan Microsoft Store yang kosong)
$PY = $null
foreach ($c in @(@("py", "-3"), @("python"), @("python3"))) {
  try {
    $exe = & $c[0] $c[1..9] -c "import sys; print(sys.executable if sys.version_info >= (3, 9) else '')" 2>$null
    if ($LASTEXITCODE -eq 0 -and $exe -and (Test-Path $exe.Trim())) { $PY = $exe.Trim(); break }
  } catch {}
}
if (-not $PY) {
  Write-Host "Python belum ada. Memasang Python 3.12 lewat winget..."
  try {
    winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
  } catch {}
  Write-Host ""
  Write-Host "Setelah selesai, TUTUP jendela PowerShell ini, buka lagi, lalu jalankan perintah pasang yang sama."
  Write-Host "(Kalau winget tidak ada: unduh Python di https://www.python.org/downloads/ dan centang 'Add python.exe to PATH'.)"
  return
}

# Semua file kantor ditulis UTF-8 (emoji & huruf Indonesia aman)
$env:PYTHONUTF8 = "1"
[Environment]::SetEnvironmentVariable("PYTHONUTF8", "1", "User")

$KODE = $env:KANTOR_HUB_KODE
$ENVF = Join-Path $DIR ".env"
if (-not $KODE -and (Test-Path $ENVF)) {
  $baris = Select-String -Path $ENVF -Pattern '^KANTOR_HUB_KODE=' | Select-Object -First 1
  if ($baris) { $KODE = $baris.Line.Substring(16) }
}
if (-not $KODE) {
  $aman = Read-Host "Kode kantor (dari admin, tidak tampil saat diketik)" -AsSecureString
  $KODE = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($aman))
}

$TMP = Join-Path ([IO.Path]::GetTempPath()) ("kantor-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $TMP | Out-Null
try {
  $paket = Join-Path $TMP "paket.tgz"
  try {
    Invoke-WebRequest -UseBasicParsing -Headers @{ Authorization = "Bearer $KODE" } -Uri "$HUB/v1/paket" -OutFile $paket
  } catch {
    Write-Host "Gagal mengambil program dari server kantor. Cek kode kantor dan koneksi internet."
    return
  }
  New-Item -ItemType Directory -Force -Path $DIR | Out-Null
  tar -xzf $paket -C $DIR
  if ($LASTEXITCODE -ne 0) { Write-Host "Gagal membuka paket program."; return }
  Write-Host "Program terbaru sudah diambil"
} finally {
  Remove-Item -Recurse -Force $TMP -ErrorAction SilentlyContinue
}

$env:KANTOR_HUB_KODE = $KODE
& $PY (Join-Path $DIR "hub\pasang_laptop.py") --hub $HUB
Remove-Item Env:KANTOR_HUB_KODE -ErrorAction SilentlyContinue
