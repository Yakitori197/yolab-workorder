# Use the upstream platform-independent wheel on Windows under Application Control.
param([Parameter(Mandatory)][string]$Python)
$env:PIP_DISABLE_PIP_VERSION_CHECK='1'
$lock=Join-Path $PSScriptRoot '../backend/requirements.lock'
$version=(Select-String -Path $lock -Pattern '^sqlalchemy==([\d.]+) ').Matches[0].Groups[1].Value
& $Python -m pip download --no-deps --only-binary=:all: --platform any "sqlalchemy==$version" -d $env:TEMP
if($LASTEXITCODE){throw 'Download failed'}
$wheel=Join-Path $env:TEMP "sqlalchemy-$version-py3-none-any.whl"
if(!(Select-String -Path $lock -SimpleMatch (Get-FileHash $wheel).Hash)){throw 'Wheel hash mismatch'}
& $Python -m pip install --no-deps --force-reinstall $wheel
if($LASTEXITCODE){throw 'Wheel install failed'}
