# Links this clone into the skill folders of Claude Code, VS Code/Copilot/Codex and Antigravity.
# Junctions need no admin rights. -Zielbasis (target base) is optional, for separate profiles and install tests.
param([string]$Zielbasis = $HOME)
$ErrorActionPreference = 'Stop'
$Name = 'pagecite'
$Src = $PSScriptRoot
$Conflicts = 0

foreach ($dir in "$Zielbasis\.claude\skills", "$Zielbasis\.agents\skills", "$Zielbasis\.gemini\config\skills", "$Zielbasis\.gemini\antigravity-cli\skills") {
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $target = Join-Path $dir $Name
    $item = Get-Item -LiteralPath $target -Force -ErrorAction SilentlyContinue
    if ($item) {
        if ($item.LinkType -and @($item.Target)[0] -eq $Src) {
            Write-Host "already linked: $target"
        } else {
            Write-Warning "Conflict: $target stays unchanged; check the existing copy or foreign link first"
            $Conflicts++
        }
        continue
    }
    New-Item -ItemType Junction -Path $target -Target $Src | Out-Null
    Write-Host "linked: $target -> $Src"
}

Write-Host "Requires Python packages: python -m pip install -r `"$Src\scripts\requirements.txt`""
if ($Conflicts) { exit 1 }
