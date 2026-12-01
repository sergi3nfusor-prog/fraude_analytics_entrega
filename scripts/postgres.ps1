[CmdletBinding()]
param([switch]$SoloPruebas, [switch]$SaltarPruebas, [ValidateRange(1,65535)][int]$Puerto=5000)
& (Join-Path $PSScriptRoot "iniciar.ps1") -Postgres @PSBoundParameters
exit $LASTEXITCODE
