<#
.SYNOPSIS
Checks and prepares the Python-C# RPC Bridge environment.

.DESCRIPTION
1. Writes the user-level RPC_PROJECT_ROOT environment variable.
2. Installs uv when missing, then uses uv to install Python and Python dependencies.
3. Checks .NET SDK 8+ and Zig 0.17.0. Each missing tool is only installed
   after the user confirms; otherwise the official download link is printed.

.PARAMETER CheckOnly
Only checks the current environment. Does not download, install, or change
environment variables.

.EXAMPLE
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -CheckOnly
#>
[CmdletBinding()]
param(
    [switch]$CheckOnly
)

$ErrorActionPreference = 'Continue'
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$EnvVarName = 'RPC_PROJECT_ROOT'
$DotNetLink = 'https://dotnet.microsoft.com/download/dotnet/8.0'
$ZigLink = 'https://ziglang.org/download/'
$ZigVersion = '0.17.0'
$ZigUrl = 'https://ziglang.org/download/0.17.0/zig-x86_64-windows-0.17.0.zip'
$ZigSha256 = 'b5663f69581dcf391293fbf16c06cb80d81d806545ce618b4d0bab7f0eb8c428'

function Write-Status {
    param([string]$Level, [string]$Message)
    $color = 'Gray'
    if ($Level -eq 'OK') { $color = 'Green' }
    elseif ($Level -eq 'WARN' -or $Level -eq 'MISSING') { $color = 'Yellow' }
    elseif ($Level -eq 'FAIL') { $color = 'Red' }
    Write-Host ('[{0}] {1}' -f $Level, $Message) -ForegroundColor $color
}

function Find-Uv {
    $command = Get-Command 'uv' -ErrorAction SilentlyContinue
    if ($command) { return $command.Source }
    $candidate = Join-Path $env:USERPROFILE '.local\bin\uv.exe'
    if (Test-Path -LiteralPath $candidate) { return $candidate }
    return $null
}

function Get-DotNetMajorVersions {
    $dotnet = Get-Command 'dotnet' -ErrorAction SilentlyContinue
    if (-not $dotnet) { return @() }
    $lines = & $dotnet.Source --list-sdks 2>$null
    if ($LASTEXITCODE -ne 0) { return @() }
    $majors = @()
    foreach ($line in $lines) {
        if ($line -match '^\s*(\d+)\.') { $majors += [int]$Matches[1] }
    }
    return $majors
}

function Get-ZigDirs {
    $toolchainDir = Join-Path $ProjectRoot 'toolchain'
    if (-not (Test-Path -LiteralPath $toolchainDir)) { return @() }
    $dirs = @()
    foreach ($dir in (Get-ChildItem -LiteralPath $toolchainDir -Directory -Filter 'zig-*' -ErrorAction SilentlyContinue)) {
        if (Test-Path -LiteralPath (Join-Path $dir.FullName 'zig.exe')) { $dirs += $dir }
    }
    return $dirs
}

Write-Host ''
Write-Host 'Python-C# RPC Bridge environment setup' -ForegroundColor Cyan
Write-Host ('Project root: {0}' -f $ProjectRoot)
if ($CheckOnly) { Write-Host 'Mode: check only (no downloads, no environment changes)' }
Write-Host ''

if (-not (Test-Path -LiteralPath (Join-Path $ProjectRoot 'src\csharp\ModulePlatform.csproj'))) {
    Write-Status 'FAIL' 'Run setup.ps1 from the repository root (src\csharp\ModulePlatform.csproj was not found).'
    exit 1
}

$failed = $false

# 1. User-level project root environment variable.
if ($CheckOnly) {
    $currentRoot = [Environment]::GetEnvironmentVariable($EnvVarName, 'User')
    if ($currentRoot -eq $ProjectRoot) {
        Write-Status 'OK' ('{0} (User) = {1}' -f $EnvVarName, $currentRoot)
    } elseif ([string]::IsNullOrWhiteSpace($currentRoot)) {
        Write-Status 'WARN' ('{0} (User) is not set (run setup.ps1 without -CheckOnly).' -f $EnvVarName)
    } else {
        Write-Status 'WARN' ('{0} (User) = {1} (expected {2})' -f $EnvVarName, $currentRoot, $ProjectRoot)
    }
} else {
    [Environment]::SetEnvironmentVariable($EnvVarName, $ProjectRoot, 'User')
    Set-Item -Path ('Env:' + $EnvVarName) -Value $ProjectRoot
    Write-Status 'OK' ('{0} (User) = {1}' -f $EnvVarName, $ProjectRoot)
}

# 2. uv (downloaded first when missing).
$uv = Find-Uv
if (-not $uv) {
    if ($CheckOnly) {
        Write-Status 'MISSING' 'uv is not installed. Install: https://docs.astral.sh/uv/getting-started/installation/'
        $failed = $true
    } else {
        Write-Status 'MISSING' 'uv is not installed; downloading https://astral.sh/uv/install.ps1 ...'
        try {
            $installer = Invoke-RestMethod -Uri 'https://astral.sh/uv/install.ps1' -UseBasicParsing -ErrorAction Stop
            Invoke-Expression $installer
        } catch {
            Write-Status 'FAIL' ('Failed to install uv: {0}' -f $_.Exception.Message)
        }
        $uv = Find-Uv
        if (-not $uv) {
            Write-Status 'FAIL' 'uv is still not available. Install manually: https://docs.astral.sh/uv/getting-started/installation/'
            $failed = $true
        }
    }
}
if ($uv) {
    $uvVersion = (& $uv --version 2>$null | Select-Object -First 1)
    Write-Status 'OK' ('uv: {0} ({1})' -f $uvVersion, $uv)
}

# 3. Python and Python dependencies installed by uv.
$pythonVersion = '3.14'
$versionFile = Join-Path $ProjectRoot '.python-version'
if (Test-Path -LiteralPath $versionFile) {
    $pythonVersion = (Get-Content -LiteralPath $versionFile -Raw).Trim()
}
if ($uv) {
    if ($CheckOnly) {
        $foundPython = & $uv python find $pythonVersion 2>$null
        if ($LASTEXITCODE -eq 0 -and $foundPython) {
            Write-Status 'OK' ('Python {0}: {1}' -f $pythonVersion, $foundPython)
        } else {
            Write-Status 'MISSING' ('Python {0} was not found by uv.' -f $pythonVersion)
            $failed = $true
        }
        $venvPython = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
        if (Test-Path -LiteralPath $venvPython) {
            & $venvPython -c 'import matplotlib, nuitka, pytest' 2>$null
            if ($LASTEXITCODE -eq 0) {
                Write-Status 'OK' 'Python dependencies (matplotlib, nuitka, pytest) are importable.'
            } else {
                Write-Status 'MISSING' 'Python dependencies are missing or out of date (run setup.ps1 or uv sync --locked).'
                $failed = $true
            }
        } else {
            Write-Status 'MISSING' 'Project virtual environment (.venv) was not found (run setup.ps1 or uv sync --locked).'
            $failed = $true
        }
    } else {
        Push-Location -LiteralPath $ProjectRoot
        try {
            $existingPython = & $uv python find $pythonVersion 2>$null
            if ($LASTEXITCODE -eq 0 -and $existingPython) {
                Write-Status 'OK' ('Python {0}: {1}' -f $pythonVersion, $existingPython)
            } else {
                Write-Host ('Installing Python {0} with uv...' -f $pythonVersion) -ForegroundColor Cyan
                & $uv python install $pythonVersion
                if ($LASTEXITCODE -ne 0) {
                    Write-Status 'FAIL' ('uv python install {0} failed.' -f $pythonVersion)
                    $failed = $true
                }
            }
            Write-Host 'Syncing Python dependencies with uv...' -ForegroundColor Cyan
            & $uv sync --locked
            $syncExit = $LASTEXITCODE
        } finally {
            Pop-Location
        }
        if ($syncExit -ne 0) {
            Write-Status 'FAIL' 'uv sync --locked failed.'
            $failed = $true
        } else {
            Write-Status 'OK' 'Python dependencies synced with uv (uv sync --locked).'
        }
    }
}

# 4. .NET SDK 8+ (ask before installing; otherwise print the download link).
$dotnetMajors = @(Get-DotNetMajorVersions)
$dotnetMissing = $true
if ($dotnetMajors.Count -gt 0 -and ($dotnetMajors | Measure-Object -Maximum).Maximum -ge 8) {
    $dotnetVersion = (& dotnet --version 2>$null | Select-Object -First 1)
    Write-Status 'OK' ('dotnet SDK {0} detected (SDK 8+ required).' -f $dotnetVersion)
    $dotnetMissing = $false
} else {
    Write-Status 'MISSING' ('dotnet SDK 8+ was not found. Download: {0}' -f $DotNetLink)
    if (-not $CheckOnly) {
        $answer = Read-Host 'Install Microsoft.DotNet.SDK.8 with winget now? (y/N)'
        if ($answer -match '^(y|yes)$') {
            $winget = Get-Command 'winget' -ErrorAction SilentlyContinue
            if (-not $winget) {
                Write-Status 'WARN' ('winget was not found. Download manually: {0}' -f $DotNetLink)
            } else {
                & $winget.Source install --id Microsoft.DotNet.SDK.8 -e --accept-package-agreements --accept-source-agreements
                if ($LASTEXITCODE -eq 0) {
                    Write-Status 'OK' '.NET SDK installation command completed. Reopen the terminal before use.'
                    $dotnetMissing = $false
                } else {
                    Write-Status 'FAIL' ('winget install failed. Download manually: {0}' -f $DotNetLink)
                }
            }
        } else {
            Write-Status 'WARN' ('Skipped .NET SDK installation. Download manually: {0}' -f $DotNetLink)
        }
    }
}
if ($dotnetMissing) { $failed = $true }

# 5. Zig 0.17.0 (only needed for pack; ask before downloading; otherwise print the link).
$zigDirs = @(Get-ZigDirs)
if ($zigDirs.Count -eq 1) {
    $zigExe = Join-Path $zigDirs[0].FullName 'zig.exe'
    $zigVersion = (& $zigExe version 2>$null | Select-Object -First 1)
    Write-Status 'OK' ('Zig {0} detected (pack only): {1}' -f $zigVersion, $zigDirs[0].FullName)
} elseif ($zigDirs.Count -gt 1) {
    Write-Status 'WARN' ('Found {0} Zig directories under toolchain\. Keep exactly one (pack only).' -f $zigDirs.Count)
} else {
    Write-Status 'WARN' ('Zig {0} was not found in toolchain\ (pack only). Download: {1}' -f $ZigVersion, $ZigLink)
    if (-not $CheckOnly) {
        $answer = Read-Host ('Download Zig {0} (x86_64-windows) into toolchain\ now? (y/N)' -f $ZigVersion)
        if ($answer -match '^(y|yes)$') {
            try {
                $zip = Join-Path $env:TEMP ('zig-{0}.zip' -f $ZigVersion)
                Write-Host ('Downloading {0} ...' -f $ZigUrl)
                Invoke-WebRequest -Uri $ZigUrl -OutFile $zip -UseBasicParsing -ErrorAction Stop
                $hash = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant()
                if ($hash -ne $ZigSha256) { throw ('SHA256 mismatch: {0}' -f $hash) }
                $toolchainDir = Join-Path $ProjectRoot 'toolchain'
                if (-not (Test-Path -LiteralPath $toolchainDir)) { New-Item -ItemType Directory -Path $toolchainDir | Out-Null }
                Expand-Archive -LiteralPath $zip -DestinationPath $toolchainDir -Force -ErrorAction Stop
                Remove-Item -LiteralPath $zip -ErrorAction SilentlyContinue
                $expected = Join-Path $toolchainDir 'zig-x86_64-windows-0.17.0'
                if (-not (Test-Path -LiteralPath (Join-Path $expected 'zig.exe'))) {
                    $found = Get-ChildItem -LiteralPath $toolchainDir -Recurse -Filter 'zig.exe' -ErrorAction SilentlyContinue |
                        Where-Object { $_.Directory.Name -like 'zig-*' } | Select-Object -First 1
                    if ($found -and $found.Directory.FullName -ne $expected) {
                        Move-Item -LiteralPath $found.Directory.FullName -Destination $expected -ErrorAction SilentlyContinue
                    }
                }
                if (Test-Path -LiteralPath (Join-Path $expected 'zig.exe')) {
                    Write-Status 'OK' ('Zig {0} extracted to {1}' -f $ZigVersion, $expected)
                } else {
                    Write-Status 'WARN' ('Zig archive extracted, but zig.exe was not found under {0}.' -f $toolchainDir)
                }
            } catch {
                Write-Status 'FAIL' ('Zig download failed: {0} Download manually: {1}' -f $_.Exception.Message, $ZigLink)
            }
        } else {
            Write-Status 'WARN' ('Skipped Zig download. Download manually: {0} (extract to toolchain\zig-*).' -f $ZigLink)
        }
    }
}

Write-Host ''
if ($failed) {
    Write-Status 'FAIL' 'Environment setup/check finished with missing required dependencies.'
    exit 1
}
if ($CheckOnly) {
    Write-Status 'OK' 'Environment check passed.'
} else {
    Write-Status 'OK' 'Environment setup completed. Reopen the terminal before using RPC_PROJECT_ROOT.'
    Write-Host 'Run build.bat from any directory: %RPC_PROJECT_ROOT%\examples\generation\build.bat'
}
exit 0