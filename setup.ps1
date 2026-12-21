<#
.SYNOPSIS
Checks and prepares the Python-C# RPC Bridge environment.

.DESCRIPTION
Checks all components first, lists missing items with fixed indices, then lets
the user choose items to install by index. Domestic mirrors are preferred and
official sources are used as fallbacks.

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
$ZigMirrorUrl = 'https://fs.liujiacai.net/zigbuilds/0.17.0/zig-x86_64-windows-0.17.0.zip'
$ZigUrl = 'https://ziglang.org/download/0.17.0/zig-x86_64-windows-0.17.0.zip'
$ZigSha256 = 'b5663f69581dcf391293fbf16c06cb80d81d806545ce618b4d0bab7f0eb8c428'
$PyPiMirrors = @(
    'https://pypi.tuna.tsinghua.edu.cn/simple',
    'https://mirrors.aliyun.com/pypi/simple'
)
$UvPythonMirror = 'https://registry.npmmirror.com/-/binary/python-build-standalone'
$script:DotNetInstalledPendingReload = $false

function Write-Status {
    param([string]$Level, [string]$Message)
    $color = 'Gray'
    if ($Level -eq 'OK') { $color = 'Green' }
    elseif ($Level -eq 'WARN' -or $Level -eq 'MISSING') { $color = 'Yellow' }
    elseif ($Level -eq 'FAIL') { $color = 'Red' }
    Write-Host ('[{0}] {1}' -f $Level, $Message) -ForegroundColor $color
}

function Add-DirectoryToPath {
    param([string]$Directory)
    if ([string]::IsNullOrWhiteSpace($Directory)) { return }
    $parts = $env:Path -split ';'
    if ($parts -notcontains $Directory) {
        $env:Path = "$Directory;$env:Path"
    }
}

function Find-Uv {
    $command = Get-Command 'uv' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($command) { return $command.Source }

    $candidates = @()
    if ($env:USERPROFILE) {
        $candidates += (Join-Path $env:USERPROFILE '.local\bin\uv.exe')
    }
    if ($env:LOCALAPPDATA) {
        $candidates += (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\uv.exe')
    }
    if ($env:APPDATA) {
        $pythonRoot = Join-Path $env:APPDATA 'Python'
        if (Test-Path -LiteralPath $pythonRoot) {
            foreach ($dir in (Get-ChildItem -LiteralPath $pythonRoot -Directory -Filter 'Python*' -ErrorAction SilentlyContinue)) {
                $candidates += (Join-Path $dir.FullName 'Scripts\uv.exe')
            }
        }
    }
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate) {
            Add-DirectoryToPath (Split-Path -Parent $candidate)
            return $candidate
        }
    }
    return $null
}

function Get-DotNetMajorVersions {
    $dotnet = Get-Command 'dotnet' -ErrorAction SilentlyContinue | Select-Object -First 1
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

function Get-PythonVersion {
    $versionFile = Join-Path $ProjectRoot '.python-version'
    if (Test-Path -LiteralPath $versionFile) {
        $value = (Get-Content -LiteralPath $versionFile -Raw).Trim()
        if ($value) { return $value }
    }
    return '3.14'
}

function Get-UvPython {
    param([string]$UvPath, [string]$Version)
    if (-not $UvPath) { return $null }
    $found = & $UvPath python find $Version 2>$null
    if ($LASTEXITCODE -eq 0 -and $found) {
        return (($found | Select-Object -First 1).ToString()).Trim()
    }
    return $null
}

function Test-PythonDependencies {
    $venvPython = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venvPython)) { return $false }
    & $venvPython -c 'import matplotlib, nuitka, pytest' 2>$null | Out-Null
    return ($LASTEXITCODE -eq 0)
}

function Get-EnvironmentStatus {
    param([string]$Version)
    $uvPath = Find-Uv
    $pythonPath = $null
    $uvVersion = $null
    if ($uvPath) {
        $uvVersion = (& $uvPath --version 2>$null | Select-Object -First 1)
        $pythonPath = Get-UvPython -UvPath $uvPath -Version $Version
    }

    $dotnetMajors = @(Get-DotNetMajorVersions)
    $dotnetVersion = $null
    $dotnetCommand = Get-Command 'dotnet' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($dotnetCommand) {
        $dotnetVersion = (& $dotnetCommand.Source --version 2>$null | Select-Object -First 1)
    }
    $dotnetOk = $false
    if ($script:DotNetInstalledPendingReload) {
        $dotnetOk = $true
    } elseif ($dotnetMajors.Count -gt 0 -and ($dotnetMajors | Measure-Object -Maximum).Maximum -ge 8) {
        $dotnetOk = $true
    }

    $zigDirs = @(Get-ZigDirs)
    $userRoot = [Environment]::GetEnvironmentVariable($EnvVarName, 'User')
    [pscustomobject]@{
        UvPath = $uvPath
        UvVersion = $uvVersion
        UvOk = [bool]$uvPath
        PythonPath = $pythonPath
        PythonOk = [bool]$pythonPath
        PythonDepsOk = (Test-PythonDependencies)
        DotNetOk = $dotnetOk
        DotNetMajors = $dotnetMajors
        DotNetVersion = $dotnetVersion
        ZigDirs = $zigDirs
        RootOk = ($userRoot -eq $ProjectRoot)
        RootValue = $userRoot
    }
}

function Show-EnvironmentStatus {
    param($Status)
    Write-Host ''
    Write-Host 'Environment status:' -ForegroundColor Cyan
    if ($Status.UvOk) {
        Write-Status 'OK' ('uv: {0} ({1})' -f $Status.UvVersion, $Status.UvPath)
    } else {
        Write-Status 'MISSING' 'uv is not installed.'
    }

    if ($Status.PythonOk) {
        Write-Status 'OK' ('Python: {0}' -f $Status.PythonPath)
    } else {
        Write-Status 'MISSING' 'Python 3.14 was not found by uv.'
    }

    if ($Status.PythonDepsOk) {
        Write-Status 'OK' 'Python dependencies (matplotlib, nuitka, pytest) are importable.'
    } else {
        Write-Status 'MISSING' 'Python dependencies or .venv are missing/out of date.'
    }

    if ($Status.DotNetOk) {
        if ($script:DotNetInstalledPendingReload -and $Status.DotNetMajors.Count -eq 0) {
            Write-Status 'OK' '.NET SDK installation completed; reopen the terminal to refresh PATH.'
        } else {
            Write-Status 'OK' ('dotnet SDK {0} detected (SDK 8+ required).' -f $Status.DotNetVersion)
        }
    } else {
        Write-Status 'MISSING' ('dotnet SDK 8+ was not found. Download: {0}' -f $DotNetLink)
    }

    if ($Status.ZigDirs.Count -eq 1) {
        $zigExe = Join-Path $Status.ZigDirs[0].FullName 'zig.exe'
        $zigVersion = (& $zigExe version 2>$null | Select-Object -First 1)
        Write-Status 'OK' ('Zig {0} detected (pack only): {1}' -f $zigVersion, $Status.ZigDirs[0].FullName)
    } elseif ($Status.ZigDirs.Count -gt 1) {
        Write-Status 'WARN' ('Found {0} Zig directories under toolchain\. Keep exactly one (pack only).' -f $Status.ZigDirs.Count)
    } else {
        Write-Status 'WARN' ('Zig {0} was not found in toolchain\ (optional, pack only).' -f $ZigVersion)
    }

    if ($Status.RootOk) {
        Write-Status 'OK' ('{0} (User) = {1}' -f $EnvVarName, $Status.RootValue)
    } else {
        if ([string]::IsNullOrWhiteSpace($Status.RootValue)) {
            Write-Status 'WARN' ('{0} (User) is not set.' -f $EnvVarName)
        } else {
            Write-Status 'WARN' ('{0} (User) = {1} (expected {2})' -f $EnvVarName, $Status.RootValue, $ProjectRoot)
        }
    }
    Write-Host ''
}

function Get-MissingItems {
    param($Status)
    $items = @()
    if (-not $Status.UvOk) {
        $items += [pscustomobject]@{ Index = 1; Key = 'uv'; Name = 'uv'; Required = $true }
    }
    if (-not $Status.PythonOk) {
        $items += [pscustomobject]@{ Index = 2; Key = 'python'; Name = 'Python 3.14'; Required = $true }
    }
    if (-not $Status.PythonDepsOk) {
        $items += [pscustomobject]@{ Index = 3; Key = 'deps'; Name = 'Python dependencies (.venv)'; Required = $true }
    }
    if (-not $Status.DotNetOk) {
        $items += [pscustomobject]@{ Index = 4; Key = 'dotnet'; Name = '.NET SDK 8+'; Required = $true }
    }
    if ($Status.ZigDirs.Count -eq 0) {
        $items += [pscustomobject]@{ Index = 5; Key = 'zig'; Name = 'Zig 0.17.0 (pack only)'; Required = $false }
    }
    return $items
}

function Show-MissingItems {
    param($Missing, [switch]$NoPromptHint)
    if ($Missing.Count -eq 0) {
        Write-Host 'Missing items: none.' -ForegroundColor Green
        return
    }
    Write-Host 'Missing items:' -ForegroundColor Yellow
    foreach ($item in $Missing) {
        $suffix = if ($item.Required) { '' } else { ' (optional)' }
        Write-Host ('  [{0}] {1}{2}' -f $item.Index, $item.Name, $suffix)
    }
    if (-not $NoPromptHint) {
        Write-Host 'Enter index(es) such as 1,3; all=all missing; 0=exit.'
    }
}

function Install-Uv {
    if (Find-Uv) { return }

    $python = Get-Command 'python' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($python) {
        & $python.Source -m pip --version *> $null
        if ($LASTEXITCODE -eq 0) {
            foreach ($mirror in $PyPiMirrors) {
                Write-Host ('Downloading uv with pip from {0} ...' -f $mirror) -ForegroundColor Cyan
                & $python.Source -m pip install --user uv -i $mirror
                if ($LASTEXITCODE -eq 0) {
                    $found = Find-Uv
                    if ($found) {
                        Write-Status 'OK' ('uv installed from {0}: {1}' -f $mirror, $found)
                        return
                    }
                }
            }
        } else {
            Write-Status 'WARN' 'Python exists but pip is unavailable; trying winget/official installer.'
        }
    }

    $winget = Get-Command 'winget' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($winget) {
        Write-Host 'Downloading uv with winget (Microsoft source) ...' -ForegroundColor Cyan
        & $winget.Source install --id astral-sh.uv -e --accept-package-agreements --accept-source-agreements
        $found = Find-Uv
        if ($found) {
            Write-Status 'OK' ('uv installed with winget: {0}' -f $found)
            return
        }
    }

    Write-Host 'Downloading uv from official astral.sh installer (fallback) ...' -ForegroundColor Cyan
    try {
        $installer = Invoke-RestMethod -Uri 'https://astral.sh/uv/install.ps1' -UseBasicParsing -ErrorAction Stop
        Invoke-Expression $installer
        $found = Find-Uv
        if ($found) {
            Write-Status 'OK' ('uv installed from official installer: {0}' -f $found)
            return
        }
    } catch {
        Write-Status 'FAIL' ('Failed to install uv: {0}' -f $_.Exception.Message)
    }
    Write-Status 'FAIL' ('uv is still not available. Install manually: https://docs.astral.sh/uv/getting-started/installation/')
}

function Install-Python {
    param([string]$Version)
    $uv = Find-Uv
    if (-not $uv) {
        Install-Uv
        $uv = Find-Uv
    }
    if (-not $uv) {
        Write-Status 'FAIL' 'Cannot install Python because uv is unavailable.'
        return
    }

    Write-Host ('Downloading Python {0} from {1} ...' -f $Version, $UvPythonMirror) -ForegroundColor Cyan
    & $uv python install $Version --mirror $UvPythonMirror
    if ($LASTEXITCODE -eq 0 -and (Get-UvPython -UvPath $uv -Version $Version)) {
        Write-Status 'OK' ('Python {0} installed from npmmirror.' -f $Version)
        return
    }

    Write-Host 'Falling back to default uv Python source ...' -ForegroundColor Yellow
    & $uv python install $Version
    if ($LASTEXITCODE -eq 0 -and (Get-UvPython -UvPath $uv -Version $Version)) {
        Write-Status 'OK' ('Python {0} installed from default uv source.' -f $Version)
    } else {
        Write-Status 'FAIL' ('Python {0} installation failed.' -f $Version)
    }
}

function Install-PythonDependencies {
    param([string]$Version)
    $uv = Find-Uv
    if (-not $uv) {
        Install-Uv
        $uv = Find-Uv
    }
    if (-not $uv) {
        Write-Status 'FAIL' 'Cannot sync Python dependencies because uv is unavailable.'
        return
    }
    if (-not (Get-UvPython -UvPath $uv -Version $Version)) {
        Install-Python -Version $Version
        $uv = Find-Uv
        if (-not $uv) {
            Write-Status 'FAIL' 'Cannot sync Python dependencies because Python is unavailable.'
            return
        }
    }

    $hadDefaultIndex = ($null -ne $env:UV_DEFAULT_INDEX)
    $oldDefaultIndex = $env:UV_DEFAULT_INDEX
    $installed = $false
    Push-Location -LiteralPath $ProjectRoot
    try {
        foreach ($mirror in $PyPiMirrors) {
            $env:UV_DEFAULT_INDEX = $mirror
            Write-Host ('Syncing Python dependencies from {0} ...' -f $mirror) -ForegroundColor Cyan
            & $uv sync --locked
            if ($LASTEXITCODE -eq 0) {
                $installed = $true
                Write-Status 'OK' ('Python dependencies synced from {0}.' -f $mirror)
                break
            }
        }
        if (-not $installed) {
            if ($hadDefaultIndex) { $env:UV_DEFAULT_INDEX = $oldDefaultIndex }
            else { Remove-Item Env:UV_DEFAULT_INDEX -ErrorAction SilentlyContinue }
            Write-Host 'Falling back to default uv index (PyPI) ...' -ForegroundColor Yellow
            & $uv sync --locked
            if ($LASTEXITCODE -eq 0) {
                $installed = $true
                Write-Status 'OK' 'Python dependencies synced from default uv index.'
            }
        }
    } finally {
        if ($hadDefaultIndex) { $env:UV_DEFAULT_INDEX = $oldDefaultIndex }
        else { Remove-Item Env:UV_DEFAULT_INDEX -ErrorAction SilentlyContinue }
        Pop-Location
    }
    if (-not $installed) {
        Write-Status 'FAIL' 'uv sync --locked failed from all configured sources.'
    }
}

function Install-DotNet {
    $winget = Get-Command 'winget' -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($winget) {
        Write-Host 'Installing Microsoft.DotNet.SDK.8 with winget (Microsoft source) ...' -ForegroundColor Cyan
        & $winget.Source install --id Microsoft.DotNet.SDK.8 -e --accept-package-agreements --accept-source-agreements
        if ($LASTEXITCODE -eq 0) {
            $script:DotNetInstalledPendingReload = $true
            Write-Status 'OK' '.NET SDK installation command completed. Reopen the terminal before use.'
            return
        }
    }
    Write-Status 'WARN' ('Automatic .NET SDK installation is unavailable. Download manually: {0}' -f $DotNetLink)
}

function Install-ZigFromUrl {
    param([string]$Url, [string]$Label)
    $zip = Join-Path $env:TEMP ('zig-{0}.zip' -f $ZigVersion)
    try {
        Write-Host ('Downloading Zig {0} from {1} ...' -f $ZigVersion, $Label) -ForegroundColor Cyan
        Invoke-WebRequest -Uri $Url -OutFile $zip -UseBasicParsing -ErrorAction Stop
        $hash = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($hash -ne $ZigSha256) {
            throw ('SHA256 mismatch: {0}' -f $hash)
        }
        $toolchainDir = Join-Path $ProjectRoot 'toolchain'
        if (-not (Test-Path -LiteralPath $toolchainDir)) {
            New-Item -ItemType Directory -Path $toolchainDir | Out-Null
        }
        Expand-Archive -LiteralPath $zip -DestinationPath $toolchainDir -Force -ErrorAction Stop
        $expected = Join-Path $toolchainDir 'zig-x86_64-windows-0.17.0'
        if (-not (Test-Path -LiteralPath (Join-Path $expected 'zig.exe'))) {
            $found = Get-ChildItem -LiteralPath $toolchainDir -Recurse -Filter 'zig.exe' -ErrorAction SilentlyContinue |
                Where-Object { $_.Directory.Name -like 'zig-*' } |
                Select-Object -First 1
            if ($found -and $found.Directory.FullName -ne $expected) {
                Move-Item -LiteralPath $found.Directory.FullName -Destination $expected -ErrorAction SilentlyContinue
            }
        }
        if (Test-Path -LiteralPath (Join-Path $expected 'zig.exe')) {
            return $true
        }
        Write-Status 'WARN' ('Zig archive extracted, but zig.exe was not found under {0}.' -f $toolchainDir)
        return $false
    } catch {
        Write-Status 'WARN' ('Zig download from {0} failed: {1}' -f $Label, $_.Exception.Message)
        return $false
    } finally {
        Remove-Item -LiteralPath $zip -ErrorAction SilentlyContinue
    }
}

function Install-Zig {
    $sources = @(
        @{ Label = 'liujiacai mirror (domestic)'; Url = $ZigMirrorUrl },
        @{ Label = 'official ziglang.org'; Url = $ZigUrl }
    )
    foreach ($source in $sources) {
        if (Install-ZigFromUrl -Url $source.Url -Label $source.Label) {
            Write-Status 'OK' ('Zig {0} extracted from {1}.' -f $ZigVersion, $source.Label)
            return
        }
    }
    Write-Status 'FAIL' ('Zig installation failed. Download manually: {0}' -f $ZigLink)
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

$pythonVersion = Get-PythonVersion
$status = Get-EnvironmentStatus -Version $pythonVersion

if ($CheckOnly) {
    Show-EnvironmentStatus -Status $status
    $missing = @(Get-MissingItems -Status $status)
    Show-MissingItems -Missing $missing -NoPromptHint
    $requiredMissing = @($missing | Where-Object { $_.Required })
    if ($requiredMissing.Count -gt 0) {
        Write-Status 'FAIL' 'Environment check finished with missing required dependencies.'
        exit 1
    }
    Write-Status 'OK' 'Environment check passed.'
    exit 0
}

# RPC_PROJECT_ROOT is configuration, not a download item. Set it automatically in setup mode.
if (-not $status.RootOk) {
    [Environment]::SetEnvironmentVariable($EnvVarName, $ProjectRoot, 'User')
    Set-Item -Path ('Env:' + $EnvVarName) -Value $ProjectRoot
    Write-Status 'OK' ('{0} (User) = {1}' -f $EnvVarName, $ProjectRoot)
    $status = Get-EnvironmentStatus -Version $pythonVersion
}

while ($true) {
    Show-EnvironmentStatus -Status $status
    $missing = @(Get-MissingItems -Status $status)
    if ($missing.Count -eq 0) {
        Write-Status 'OK' 'Environment setup completed.'
        exit 0
    }

    Show-MissingItems -Missing $missing
    $requiredMissing = @($missing | Where-Object { $_.Required })
    if ($requiredMissing.Count -eq 0) {
        Write-Status 'OK' 'All required components are ready; only optional Zig is missing.'
    }

    $choice = Read-Host 'Select index(es) (e.g. 1 or 1,3; all=all missing; 0=exit)'
    if ($choice -match '^\s*0\s*$') {
        if ($requiredMissing.Count -gt 0) {
            Write-Status 'FAIL' 'Setup exited with missing required dependencies.'
            exit 1
        }
        Write-Status 'OK' 'Setup completed (optional Zig skipped).'
        exit 0
    }

    $selected = @()
    if ($choice -match '^\s*all\s*$') {
        $selected = @($missing | ForEach-Object { $_.Index })
    } else {
        $tokens = @($choice -split '[, ]+' | Where-Object { $_ -ne '' })
        $valid = $tokens.Count -gt 0
        foreach ($token in $tokens) {
            $number = 0
            if (-not [int]::TryParse($token, [ref]$number)) {
                Write-Status 'WARN' ('Invalid index: {0}' -f $token)
                $valid = $false
                break
            }
            if (@($missing | Where-Object { $_.Index -eq $number }).Count -eq 0) {
                Write-Status 'WARN' ('Index {0} is not currently missing.' -f $number)
                $valid = $false
                break
            }
            $selected += $number
        }
        if (-not $valid) { continue }
        $selected = @($selected | Select-Object -Unique)
    }

    foreach ($index in @($selected | Sort-Object)) {
        switch ($index) {
            1 { Install-Uv }
            2 { Install-Python -Version $pythonVersion }
            3 { Install-PythonDependencies -Version $pythonVersion }
            4 { Install-DotNet }
            5 { Install-Zig }
        }
    }

    $status = Get-EnvironmentStatus -Version $pythonVersion
}

