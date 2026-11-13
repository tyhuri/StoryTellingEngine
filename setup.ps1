$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "=== Storytelling Engine / XTTS-v2 setup ===" -ForegroundColor Cyan
$py311 = $null
try { $py311 = & py -3.11 -c "import sys; print(sys.executable)" 2>$null } catch {}
if (-not $py311) {
    Write-Host "Python 3.11 not found. Installing it for this Windows user..."
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        throw "Install Python 3.11 from https://www.python.org/downloads/release/python-3119/ then run setup.ps1 again."
    }
    winget install --id Python.Python.3.11 -e --scope user --silent --accept-package-agreements --accept-source-agreements
    $py311 = & py -3.11 -c "import sys; print(sys.executable)"
}
Write-Host "Using Python: $py311"
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    & py -3.11 -m venv .venv
}
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $python -m pip install --upgrade pip setuptools wheel
Write-Host "Installing CUDA-enabled PyTorch for the GTX 1070..."
& $python -m pip install torch==2.5.1 torchaudio==2.5.1 --index-url https://download.pytorch.org/whl/cu121
Write-Host "Installing Coqui XTTS and web app dependencies..."
& $python -m pip install -r requirements.txt
Write-Host "Checking CUDA..."
& $python -c "import torch; print('Torch:',torch.__version__,'CUDA available:',torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU fallback')"
Write-Host ""
Write-Host "Setup complete. Run .\start.ps1" -ForegroundColor Green

[executed on device: DESKTOP-8R8F2QC (2f3a2701-f849-4861-bbe4-270bdf22fdda)]