param([string]$Base = (Join-Path $PSScriptRoot '../../database/carsystem.db'))

$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitProcess) { throw 'Abre PowerShell de 64 bits para registrar el DSN.' }
$database = (Resolve-Path -LiteralPath $Base).Path
if (-not (Test-Path -LiteralPath $database -PathType Leaf)) { throw 'El archivo SQLite debe existir.' }
$drivers = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\ODBC\ODBCINST.INI\ODBC Drivers'
$driver = $drivers.PSObject.Properties | Where-Object { $_.Name -eq 'SQLite3 ODBC Driver' } | Select-Object -First 1
if (-not $driver) { throw 'Instala un controlador SQLite3 ODBC de 64 bits compatible antes de crear el DSN.' }
$existing = Get-OdbcDsn -Name Carsystem360 -DsnType User -Platform '64-bit' -ErrorAction SilentlyContinue
if ($existing) { throw 'El DSN Carsystem360 ya existe. Revisa su ruta y opciones antes de reutilizarlo.' }
Add-OdbcDsn -Name Carsystem360 -DsnType User -Platform '64-bit' -DriverName $driver.Name -SetPropertyValue @("Database=$database", 'ReadOnly=1', 'NoCreat=1')
$check = [System.Data.Odbc.OdbcConnection]::new('DSN=Carsystem360;ReadOnly=1;')
try {
    $check.Open()
    $query = $check.CreateCommand()
    $query.CommandText = 'PRAGMA query_only=ON'
    $null = $query.ExecuteNonQuery()
    $query.CommandText = 'SELECT COUNT(*) FROM hist_cotizaciones'
    $count = $query.ExecuteScalar()
    Write-Output "DSN Carsystem360 conectado. Cotizaciones históricas: $count"
} finally { $check.Dispose() }
