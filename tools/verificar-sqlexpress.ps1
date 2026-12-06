$ErrorActionPreference = 'Stop'
Get-Command sqlcmd -ErrorAction Stop | Out-Null
sqlcmd -S '.\SQLEXPRESS' -E -C -l 5 -b -Q "SET NOCOUNT ON; SELECT CAST(SERVERPROPERTY('Edition') AS nvarchar(128)) AS edicion, DB_NAME() AS base_actual;"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
