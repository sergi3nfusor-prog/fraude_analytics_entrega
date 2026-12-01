[CmdletBinding()]
param([switch]$Postgres, [switch]$SoloPruebas, [switch]$SaltarPruebas, [ValidateRange(1,65535)][int]$Puerto=5000)
$ErrorActionPreference = "Stop"
$raiz = Split-Path $PSScriptRoot -Parent
$opciones = @("--puerto", "$Puerto")
if ($Postgres) { $opciones += "--postgres" }
if ($SoloPruebas) { $opciones += "--solo-pruebas" }
if ($SaltarPruebas) { $opciones += "--saltar-pruebas" }
$interpretes = @(
    @{bin=(Join-Path $raiz ".venv/Scripts/python.exe"); argumentos=@()},
    @{bin="python"; argumentos=@()},
    @{bin="py"; argumentos=@("-3.13")}, @{bin="py"; argumentos=@("-3.12")}
)
foreach ($candidato in $interpretes) {
    $bin = $candidato.bin
    if (-not (Get-Command $bin -ErrorAction SilentlyContinue)) { continue }
    $argumentos = $candidato.argumentos
    $ErrorActionPreference = "Continue"
    & $bin @argumentos -c "import sys; sys.exit(sys.version_info[:2] not in [(3,12),(3,13)])" 2>$null
    $ErrorActionPreference = "Stop"
    if ($LASTEXITCODE -eq 0) {
        & $bin @argumentos (Join-Path $PSScriptRoot "arranque.py") @opciones
        exit $LASTEXITCODE
    }
}
Write-Error "Instala Python 3.12 o 3.13 y vuelve a ejecutar el script."
exit 1
