# Dot-source from the checkout root in Windows PowerShell 5.1 or later. Secrets stay outside Git.
param([ValidateSet('test','development')][string]$Mode='test')
$env:PIP_DISABLE_PIP_VERSION_CHECK='1'
$root=(Resolve-Path "$PSScriptRoot/..").Path
$t='D:/tools/yolab-workorder'
$env:PATH="$root\.venv\Scripts;D:\tools\pgsql\bin;C:\Program Files\nodejs;"+$env:PATH
$env:TEMP=$env:TMP="$t/tmp"
$env:PIP_CACHE_DIR="$t/pip"
$env:npm_config_cache="$t/npm"
$env:APP_ENV=$Mode
$db=if($Mode -eq 'test'){'yolab_workorder_test'}else{'yolab_workorder'}
$env:DATABASE_URL="postgresql+psycopg://wo_app:$(Get-Content $t/wo_app.pw -ErrorAction Stop)@127.0.0.1:5432/$db"
$env:MIGRATION_URL="postgresql+psycopg://wo_owner:$(Get-Content $t/wo_owner.pw -ErrorAction Stop)@127.0.0.1:5432/$db"
