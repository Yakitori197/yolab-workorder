# Dot-source from the checkout root in PowerShell 7. Secrets stay outside Git.
param([ValidateSet('test','development')][string]$Mode='test')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$t='D:/tools/yolab-workorder'
$env:PATH="$root\.venv\Scripts;D:\tools\pgsql\bin;C:\Program Files\nodejs;"+$env:PATH
$env:TEMP=$env:TMP="$t/tmp"
$env:PIP_CACHE_DIR="$t/pip"
$env:npm_config_cache="$t/npm"
$env:APP_ENV=$Mode
$db=if($Mode -eq 'test'){'yolab_workorder_test'}else{'yolab_workorder'}
$env:DATABASE_URL="postgresql+psycopg://wo_app:$(Get-Content $t/wo_app.pw)@127.0.0.1:5432/$db"
$env:MIGRATION_URL="postgresql+psycopg://wo_owner:$(Get-Content $t/wo_owner.pw)@127.0.0.1:5432/$db"
