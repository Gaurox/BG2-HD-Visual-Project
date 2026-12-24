[CmdletBinding()]
param([string]$GameRoot = '.')

$ErrorActionPreference = 'Stop'
Add-Type -Path (Join-Path $PSScriptRoot 'BG2HDMapOpening.cs') -ReferencedAssemblies System.Web.Extensions
[BG2HDMapOpening]::Stage((Resolve-Path -LiteralPath $GameRoot).Path)
