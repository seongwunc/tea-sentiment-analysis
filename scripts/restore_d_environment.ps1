param(
  [Parameter(Mandatory=$true)][ValidateSet('tfidf','bert','topics')][string]$Environment,
  [Parameter(Mandatory=$true)][string]$Python
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$target = Join-Path $projectRoot ('.venv-' + $Environment)
if (Test-Path -LiteralPath $target) { throw "Target exists; choose a clean checkout or preserve the existing environment first: $target" }
& $Python -m venv $target
if ($LASTEXITCODE -ne 0) { throw 'venv creation failed' }
$exe = Join-Path $target 'Scripts/python.exe'
$wheel = Join-Path $projectRoot '.local/wheels/torch-2.11.0+cu128-cp314-cp314-win_amd64.whl'
if ($Environment -ne 'tfidf') {
  if (!(Test-Path -LiteralPath $wheel)) { throw 'Restore the verified local CUDA torch wheel from the delivery archive first.' }
  $actual = (Get-FileHash -LiteralPath $wheel -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($actual -ne 'd6c21797ff75271b4fbdd905e2d703be4ecea5ea5bbdde4d1c201e9c71bc411d') { throw 'Wheel hash mismatch' }
  & $exe -m pip install $wheel
  if ($LASTEXITCODE -ne 0) { throw 'Torch installation failed' }
}
$lock = Join-Path $projectRoot ('docs/d_delivery_20261215/requirements-' + $Environment + '.portable.txt')
& $exe -m pip install -r $lock
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
