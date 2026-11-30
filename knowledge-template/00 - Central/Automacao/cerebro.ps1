$ErrorActionPreference = 'Stop'
$pythonPath = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) { throw 'Runtime Python indisponivel; atualizar o launcher.' }
& $pythonPath (Join-Path $PSScriptRoot 'cerebro.py') @args
exit $LASTEXITCODE
