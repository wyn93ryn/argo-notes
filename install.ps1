# Add "Argo Notes" to the Start menu of Windows, and let argo-notes:// addresses open it. Remove with: .\install.ps1 -Remove
param([switch]$Remove)
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$link = Join-Path ([Environment]::GetFolderPath("Programs")) "Argo Notes.lnk"
$key = "HKCU:\Software\Classes\argo-notes"
if ($Remove) {
    if (Test-Path -LiteralPath $link) { Remove-Item -LiteralPath $link }
    if (Test-Path -LiteralPath $key) { Remove-Item -LiteralPath $key -Recurse }
    Write-Output "removed $link"
    exit 0
}
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { Write-Output "install uv first: https://docs.astral.sh/uv/"; exit 1 }
if (-not (Get-Command pdftotext -ErrorAction SilentlyContinue)) { Write-Output "for PDFs: winget install oschwartz10612.Poppler" }
uv sync --quiet --project $root
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$python = Join-Path $root ".venv\Scripts\pythonw.exe"
$app = Join-Path $root "app\argo_notes.py"
$icon = Join-Path $root "assets\argo.ico"
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$shortcut.TargetPath = $python
$shortcut.Arguments = "`"$app`""
$shortcut.WorkingDirectory = $root
$shortcut.IconLocation = $icon
$shortcut.Save()
New-Item -Path "$key\shell\open\command" -Force | Out-Null
Set-ItemProperty -Path $key -Name "(Default)" -Value "URL:Argo Notes"
Set-ItemProperty -Path $key -Name "URL Protocol" -Value ""
Set-ItemProperty -Path "$key\shell\open\command" -Name "(Default)" -Value "`"$python`" `"$app`" `"%1`""
Write-Output "installed $link"
