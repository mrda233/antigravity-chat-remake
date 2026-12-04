param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$RemakeArgs
)

$ErrorActionPreference = 'Stop'
$scriptPath = Join-Path $PSScriptRoot 'remake_chat.py'

function Test-RealPython([string]$exe) {
    if (-not $exe -or -not (Test-Path -LiteralPath $exe -PathType Leaf)) {
        return $false
    }
    if ($exe -match '\\WindowsApps\\python(\d+(\.\d+)?)?\.exe$') {
        return $false
    }
    return $true
}

$pythonExe = $null

# 1. Fast check common real Python locations on Windows (skips Microsoft Store stub)
$knownCandidates = @(
    (Join-Path $env:USERPROFILE 'miniconda3\python.exe'),
    (Join-Path $env:USERPROFILE 'anaconda3\python.exe'),
    (Join-Path $env:USERPROFILE 'miniforge3\python.exe'),
    (Join-Path $env:USERPROFILE 'mambaforge\python.exe'),
    'C:\ProgramData\miniconda3\python.exe',
    'C:\ProgramData\anaconda3\python.exe'
)

foreach ($cand in $knownCandidates) {
    if (Test-RealPython $cand) {
        $pythonExe = $cand
        break
    }
}

# 2. Check AppData\Local\Programs\Python\Python*\python.exe
if (-not $pythonExe) {
    $localPyRoot = Join-Path $env:LOCALAPPDATA 'Programs\Python'
    if (Test-Path -LiteralPath $localPyRoot) {
        $found = Get-ChildItem -Path $localPyRoot -Filter 'python.exe' -Recurse -ErrorAction SilentlyContinue |
            Sort-Object FullName -Descending |
            Select-Object -First 1
        if ($found -and (Test-RealPython $found.FullName)) {
            $pythonExe = $found.FullName
        }
    }
}

# 3. Fallback: scan PATH excluding WindowsApps
if (-not $pythonExe) {
    foreach ($dir in ($env:PATH -split ';')) {
        if (-not $dir) { continue }
        $cand = Join-Path $dir.Trim() 'python.exe'
        if (Test-RealPython $cand) {
            $pythonExe = $cand
            break
        }
    }
}

# 4. Final fallback: py launcher
if (-not $pythonExe) {
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        & $pyLauncher.Source -3 -X utf8 $scriptPath @RemakeArgs
        exit $LASTEXITCODE
    }
    Write-Error "No real Python 3 interpreter found (Microsoft Store WindowsApps stub is excluded)."
    exit 1
}

& $pythonExe -X utf8 $scriptPath @RemakeArgs
exit $LASTEXITCODE
