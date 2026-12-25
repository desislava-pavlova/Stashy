# Installs Stashy, or updates it, in one folder: the one this script (as
# "Install or update Stashy.bat") is in, or the one PowerShell is in.
#
# It only ever replaces the program folder, "Stashy". Stashes and backups
# are beside it, in "Stashy data", which this script never touches.

& {
    $ErrorActionPreference = "Stop"
    $ProgressPreference = "SilentlyContinue"
    $release = "https://github.com/desislava-pavlova/Stashy/releases/latest/download/Stashy.zip"

    $folder = if ($env:STASHY_FOLDER) { $env:STASHY_FOLDER } else { (Get-Location).ProviderPath }
    $folder = [IO.Path]::GetFullPath($folder)
    $program = Join-Path $folder "Stashy"
    $staging = Join-Path $folder "Stashy.new"
    $previous = Join-Path $folder "Stashy.old"

    function Test-Program($path) {
        (Test-Path (Join-Path $path "Stashy.exe")) -and (Test-Path (Join-Path $path "_internal"))
    }

    # Refuses to touch anything that isn't only the program.
    function Assert-Replaceable($path) {
        if (-not (Test-Program $path)) {
            throw "$path isn't the Stashy program, so nothing was changed."
        }
        if (Get-ChildItem $path -Recurse -Filter *.sqlite3 -Force) {
            throw "$path holds a database. Move it out first; nothing was changed."
        }
    }

    try {
        $updating = Test-Path $program
        if ($updating) {
            Assert-Replaceable $program
            $exe = Join-Path $program "Stashy.exe"
            if (Get-Process Stashy -ErrorAction SilentlyContinue | Where-Object Path -EQ $exe) {
                throw "Stashy is running. Press Quit in its window, then try again."
            }
        }
        # Leftovers of a run that was cut off. Only the program is removed.
        if (Test-Path $previous) {
            Assert-Replaceable $previous
            Remove-Item $previous -Recurse -Force
        }
        if (Test-Path $staging) {
            Assert-Replaceable (Join-Path $staging "Stashy")
            if (@(Get-ChildItem $staging -Force).Count -ne 1) {
                throw "$staging holds more than the program. Move it away first; nothing was changed."
            }
            Remove-Item $staging -Recurse -Force
        }

        # A Stashy.zip beside the .bat is used; otherwise it is downloaded.
        $zip = Join-Path $folder "Stashy.zip"
        $downloaded = -not ($env:STASHY_FOLDER -and (Test-Path $zip))
        if ($downloaded) {
            $zip = Join-Path ([IO.Path]::GetTempPath()) "Stashy-download.zip"
            Write-Host "Downloading Stashy..."
            Invoke-WebRequest $release -OutFile $zip -UseBasicParsing
        }

        Write-Host "Unpacking $zip ($((Get-Item -LiteralPath $zip).LastWriteTime))..."
        $unpacking = $true
        Expand-Archive -LiteralPath $zip -DestinationPath $staging -Force
        $unpacked = Join-Path $staging "Stashy"
        if (-not (Test-Program $unpacked)) {
            throw "That zip doesn't hold the Stashy program. Nothing was changed."
        }

        if ($updating) { Rename-Item $program "Stashy.old" }
        try {
            Move-Item $unpacked $program
        } catch {
            if ($updating) { Rename-Item $previous "Stashy" }
            throw
        }
        Remove-Item $staging -Recurse -Force
        if ($updating) { Remove-Item $previous -Recurse -Force }
        if ($downloaded) { Remove-Item $zip -Force }

        $done = if ($updating) { "updated" } else { "installed" }
        Write-Host "Stashy is $done in $program. Start it with Stashy.exe there."
    } catch {
        Write-Host "Stashy wasn't installed: $($_.Exception.Message)" -ForegroundColor Red
        # Only what this run unpacked.
        if ($unpacking -and (Test-Path $staging)) { Remove-Item $staging -Recurse -Force }
    }
}
