param(
    [ValidateSet("musepose", "magic-animate")]
    [string]$Provider = "musepose",
    [string]$Python = "python",
    [switch]$ForceCpu
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$AiDir = Join-Path $Root "ai_models"
$VenvDir = Join-Path $Root ".venv-ai"

Write-Host "CharacterForge pose AI installer"
Write-Host "Provider: $Provider"
Write-Host "Root: $Root"

$nvidia = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if (-not $nvidia -and -not $ForceCpu) {
    Write-Error "No NVIDIA CUDA GPU detected. Use a CUDA machine/cloud GPU, or pass -ForceCpu only for dependency inspection. CPU inference will be too slow for production."
}

$pyVersion = & $Python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ([version]$pyVersion -ge [version]"3.13") {
    Write-Error "Python $pyVersion is too new for these AI stacks. Use Python 3.10 or 3.11, for example: -Python C:\Python311\python.exe"
}

New-Item -ItemType Directory -Force -Path $AiDir | Out-Null
if (-not (Test-Path $VenvDir)) {
    & $Python -m venv $VenvDir
}

$Pip = Join-Path $VenvDir "Scripts\pip.exe"
& $Pip install --upgrade pip wheel setuptools

if ($Provider -eq "musepose") {
    $Repo = Join-Path $AiDir "MusePose"
    if (-not (Test-Path $Repo)) {
        git clone https://github.com/TMElyralab/MusePose.git $Repo
    }
    & $Pip install -r (Join-Path $Repo "requirements.txt")
    & $Pip install --no-cache-dir -U openmim
    & (Join-Path $VenvDir "Scripts\mim.exe") install mmengine
    & (Join-Path $VenvDir "Scripts\mim.exe") install "mmcv>=2.0.1"
    & (Join-Path $VenvDir "Scripts\mim.exe") install "mmdet>=3.1.0"
    & (Join-Path $VenvDir "Scripts\mim.exe") install "mmpose>=1.1.0"
}
else {
    $Repo = Join-Path $AiDir "magic-animate"
    if (-not (Test-Path $Repo)) {
        git clone https://github.com/magic-research/magic-animate.git $Repo
    }
    if (Test-Path (Join-Path $Repo "requirements.txt")) {
        & $Pip install -r (Join-Path $Repo "requirements.txt")
    }
}

Write-Host ""
Write-Host "Code installed. Model weights are still required and must be downloaded according to the selected project's README."
Write-Host "Do not run this worker from the normal FastAPI .venv."
