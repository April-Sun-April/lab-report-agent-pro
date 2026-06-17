param(
  [Parameter(Mandatory=$true)][string]$LabTitle,
  [Parameter(Mandatory=$true)][string]$PdfPath,
  [Parameter(Mandatory=$true)][string]$RepoPath,
  [Parameter(Mandatory=$true)][string]$ShotsPath
)

Write-Host "Running Lab Report Agent Pro..." -ForegroundColor Cyan
lab-agent run --lab-title "$LabTitle" --pdf "$PdfPath" --repo "$RepoPath" --shots "$ShotsPath"
