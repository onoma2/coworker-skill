# Coworker Skill Ecosystem - Windows PowerShell Installer

$SkillsDir = Join-Path $HOME ".gemini\skills"
$SourceDir = "DROP_TO_SKILLS_FOLDER"

Write-Host "=== Coworker Installer ==="
Write-Host "Installing skills to $SkillsDir..."

if (-not (Test-Path $SkillsDir)) {
    New-Item -ItemType Directory -Force -Path $SkillsDir
}

Copy-Item -Path "$SourceDir\*" -Destination $SkillsDir -Recurse -Force

Write-Host "=== Installation Complete ==="
Write-Host "To use the universal 'coworker' command, add the following to your PowerShell Profile:"
Write-Host "function coworker { python3 `"$SkillsDir\coworker-main\scripts\coworker.py`" `$args }"
