[CmdletBinding()]
param(
    [string]$SourceRoot,
    [string]$ReasonixSkillsRoot,
    [string]$ReasonixExecutable,
    [switch]$SkipMcpSetup,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($ReasonixSkillsRoot)) {
    $ReasonixSkillsRoot = Join-Path $env:APPDATA 'reasonix\skills'
}

$temporaryRoot = $null

function Resolve-ReasonixExecutable {
    param([string]$Requested)
    if (-not [string]::IsNullOrWhiteSpace($Requested)) {
        if (-not (Test-Path -LiteralPath $Requested -PathType Leaf)) {
            throw "Reasonix executable not found: $Requested"
        }
        return (Resolve-Path -LiteralPath $Requested).Path
    }
    foreach ($name in @('reasonix', 'reasonix-cli')) {
        $command = Get-Command $name -ErrorAction SilentlyContinue
        if ($null -ne $command) {
            return $command.Source
        }
    }
    throw 'Reasonix CLI was not found. Install Reasonix or pass -ReasonixExecutable.'
}

function Resolve-PythonInvocation {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($null -ne $python) {
        return @{ executable = $python.Source; prefix = @() }
    }
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($null -ne $py) {
        return @{ executable = $py.Source; prefix = @('-3') }
    }
    throw 'Python was not found. Install Python 3.8+ before deploying the skill.'
}

function Resolve-SourceRoot {
    param([string]$Requested)
    if (-not [string]::IsNullOrWhiteSpace($Requested)) {
        return (Resolve-Path -LiteralPath $Requested -ErrorAction Stop).Path
    }
    $local = if ([string]::IsNullOrWhiteSpace($PSScriptRoot)) {
        $null
    } else {
        $PSScriptRoot
    }
    if ($null -ne $local -and (Test-Path -LiteralPath (Join-Path $local 'skills\lsdyna-kfile-deepseek\SKILL.md'))) {
        return $local
    }

    $script:temporaryRoot = Join-Path ([IO.Path]::GetTempPath()) ('k-agent-deepseek-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Force -Path $script:temporaryRoot | Out-Null
    $archive = Join-Path $script:temporaryRoot 'source.zip'
    Invoke-WebRequest -UseBasicParsing `
        -Uri 'https://github.com/LLK-LL/K-agent-Deepseek/archive/refs/heads/main.zip' `
        -OutFile $archive
    Expand-Archive -LiteralPath $archive -DestinationPath $script:temporaryRoot -Force
    return Join-Path $script:temporaryRoot 'K-agent-Deepseek-main'
}

try {
    $source = Resolve-SourceRoot $SourceRoot
    $skillSource = Join-Path $source 'skills\lsdyna-kfile-deepseek'
    if (-not (Test-Path -LiteralPath (Join-Path $skillSource 'SKILL.md') -PathType Leaf)) {
        throw "DeepSeek skill not found under $skillSource"
    }
    $destination = Join-Path $ReasonixSkillsRoot 'lsdyna-kfile-deepseek'
    $reasonix = Resolve-ReasonixExecutable $ReasonixExecutable

    if ($DryRun) {
        Write-Output "Would copy $skillSource to $destination"
        Write-Output "Would use Reasonix CLI: $reasonix"
        exit 0
    }

    New-Item -ItemType Directory -Force -Path $destination | Out-Null
    Get-ChildItem -LiteralPath $skillSource -Force | ForEach-Object {
        Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $destination $_.Name) -Recurse -Force
    }

    if (-not $SkipMcpSetup) {
        $python = Resolve-PythonInvocation
        $setup = Join-Path $destination 'scripts\setup_academic_mcp.py'
        $server = Join-Path $destination 'vendor\academic-search-mcp'
        $arguments = @($python.prefix) + @(
            $setup, 'ensure', '--client', 'reasonix', '--executable', $reasonix,
            '--server-dir', $server, '--json'
        )
        $mcpOutput = & $python.executable @arguments 2>&1
        if ($LASTEXITCODE -ne 0) {
            throw "academic-search MCP setup failed: $($mcpOutput -join [Environment]::NewLine)"
        }
        $result = ($mcpOutput -join [Environment]::NewLine) | ConvertFrom-Json
        if ($result.action -notin @('reused', 'registered')) {
            throw "academic-search MCP was not ready: $($mcpOutput -join [Environment]::NewLine)"
        }
        Write-Output "academic-search MCP: $($result.action)"
    }

    Write-Output "Installed independent skill: $destination"
    Write-Output "Original skill was not targeted: $(Join-Path $ReasonixSkillsRoot 'lsdyna-kfile')"
    Write-Output 'Set DEEPSEEK_API_KEY in the Reasonix process or credential store; it was not written by this installer.'
    Write-Output 'Invoke with:'
    Write-Output 'reasonix run --auto --model deepseek/deepseek-v4-pro --profile delivery --effort high "Use lsdyna-kfile-deepseek to build and validate the requested LS-DYNA deck."'
}
finally {
    if ($null -ne $temporaryRoot -and (Test-Path -LiteralPath $temporaryRoot)) {
        [IO.Directory]::Delete($temporaryRoot, $true)
    }
}
