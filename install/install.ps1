# Installs mneva and connects it to your AI tools. Windows PowerShell 5.1 or later.
#
#   irm https://raw.githubusercontent.com/mneva-ai/mneva/main/install/install.ps1 | iex
#
# In mainland China, set $env:MNEVA_MIRROR='cn' first (README.zh-CN.md has
# the full line): uv, Python and packages then all come from mirrors.
# Safe to run again: what is already installed is left as it is.
#
# Runs inside `iex`, so it never calls `exit` (that would close the user's
# window) and keeps its variables inside the script block.

& {
    $ErrorActionPreference = 'Stop'
    # PowerShell 5.1 draws a progress bar per downloaded chunk, which makes
    # Invoke-WebRequest many times slower.
    $ProgressPreference = 'SilentlyContinue'
    [Net.ServicePointManager]::SecurityProtocol =
        [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

    $cn = $env:MNEVA_MIRROR -eq 'cn'
    # A Chinese display language gets Chinese messages, like the profile
    # template `mneva setup` writes. Read the user's chosen display language,
    # not Get-UICulture: PowerShell 5.1 reports en-US for a Chinese display
    # language on a Windows installed in English. The Chinese text is written
    # as \u escapes: PowerShell 5.1 reads this script as ANSI, not UTF-8, when
    # it is saved to disk or served without charset=utf-8, and would garble it.
    $ui = (Get-ItemProperty 'HKCU:\Control Panel\Desktop' -ErrorAction SilentlyContinue).PreferredUILanguages |
        Select-Object -First 1
    if (-not $ui) { $ui = [Globalization.CultureInfo]::InstalledUICulture.Name }
    $zh = $ui -like 'zh*'
    function Msg([string]$en, [string]$zhEscaped) {
        if ($zh) { return [regex]::Unescape($zhEscaped) }
        return $en
    }
    if ($cn) {
        if (-not $env:UV_DEFAULT_INDEX) {
            # A mirror can be down for hours; take the first that answers.
            # uv records the chosen one, so `mneva upgrade` keeps using it.
            foreach ($candidate in 'https://pypi.tuna.tsinghua.edu.cn/simple',
                                   'https://mirrors.cloud.tencent.com/pypi/simple') {
                try {
                    Invoke-WebRequest -UseBasicParsing -TimeoutSec 20 "$candidate/mneva/" | Out-Null
                    $env:UV_DEFAULT_INDEX = $candidate
                    break
                } catch {
                    Write-Host (Msg "$candidate is not reachable, trying the next mirror." ('{0} \u8fde\u4e0d\u4e0a\uff0c\u6362\u4e0b\u4e00\u4e2a\u955c\u50cf\u3002' -f $candidate))
                }
            }
            if (-not $env:UV_DEFAULT_INDEX) { throw (Msg 'No PyPI mirror is reachable. Check the network and run this again.' '\u6240\u6709 PyPI \u955c\u50cf\u90fd\u8fde\u4e0d\u4e0a\u3002\u8bf7\u68c0\u67e5\u7f51\u7edc\u540e\u91cd\u65b0\u8fd0\u884c\u8fd9\u6761\u547d\u4ee4\u3002') }
        }
        if (-not $env:UV_PYTHON_INSTALL_MIRROR) {
            $env:UV_PYTHON_INSTALL_MIRROR = 'https://registry.npmmirror.com/-/binary/python-build-standalone'
        }
    }
    # CI installs the wheel it just built; users get the published package.
    $package = if ($env:MNEVA_PACKAGE) { $env:MNEVA_PACKAGE } else { 'mneva' }
    $localBin = Join-Path $HOME '.local\bin'

    function Find-Uv {
        $onPath = Get-Command uv -ErrorAction SilentlyContinue
        if ($onPath) { return $onPath.Source }
        # Where the official installer puts uv, in its own order. A fresh
        # install is not on this window's PATH yet.
        $dirs = @($env:UV_INSTALL_DIR, $env:XDG_BIN_HOME, $localBin) | Where-Object { $_ }
        foreach ($dir in $dirs) {
            $exe = Join-Path $dir 'uv.exe'
            if (Test-Path $exe) { return $exe }
        }
        return $null
    }

    function Assert-Success([string]$what) {
        if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)." }
    }

    # GitHub and astral.sh are slow or blocked in mainland China, so uv comes
    # from the wheel astral publishes to PyPI, through the PyPI mirror.
    function Install-UvFromIndex([string]$index) {
        $arch = if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { 'win_arm64' } else { 'win_amd64' }
        $page = "$($index.TrimEnd('/'))/uv/"
        $html = (Invoke-WebRequest -UseBasicParsing $page).Content
        $pattern = 'href="([^"]*?uv-(\d+\.\d+\.\d+)-py3-none-' + $arch + '\.whl)#sha256=([0-9a-f]{64})"'
        $best = [regex]::Matches($html, $pattern) |
            Sort-Object { [version]$_.Groups[2].Value } -Descending |
            Select-Object -First 1
        if (-not $best) { throw "No uv wheel for $arch at $page." }
        $version = $best.Groups[2].Value
        $url = [Uri]::new([Uri]$page, $best.Groups[1].Value).AbsoluteUri
        $wheel = Join-Path ([IO.Path]::GetTempPath()) "uv-$version-$arch.zip"
        Write-Host (Msg "Downloading uv $version from $page" ('\u6b63\u5728\u4ece {0} \u4e0b\u8f7d uv {1}' -f $page, $version))
        Invoke-WebRequest -UseBasicParsing $url -OutFile $wheel
        $hash = (Get-FileHash $wheel -Algorithm SHA256).Hash.ToLower()
        if ($hash -ne $best.Groups[3].Value) {
            Remove-Item $wheel
            throw "uv download is corrupt (sha256 $hash does not match the index)."
        }
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        New-Item -ItemType Directory -Force $localBin | Out-Null
        $zip = [IO.Compression.ZipFile]::OpenRead($wheel)
        try {
            foreach ($name in 'uv.exe', 'uvx.exe') {
                $entry = $zip.GetEntry("uv-$version.data/scripts/$name")
                if (-not $entry) { throw "The uv wheel has no $name." }
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, (Join-Path $localBin $name), $true)
            }
        } finally {
            $zip.Dispose()
            Remove-Item $wheel
        }
    }

    $uv = Find-Uv
    if (-not $uv) {
        Write-Host (Msg 'Installing uv, which installs mneva and the Python it needs...' '\u6b63\u5728\u5b89\u88c5 uv\uff0c\u5b83\u4f1a\u5b89\u88c5 mneva \u548c\u9700\u8981\u7684 Python...')
        if ($cn) {
            Install-UvFromIndex $env:UV_DEFAULT_INDEX
        } else {
            # A child process: the official installer may `exit`, and must
            # not take this script down with it. Its own output ends with
            # PATH advice that this script handles itself, so only its errors
            # are shown.
            powershell -NoProfile -ExecutionPolicy ByPass -Command 'irm https://astral.sh/uv/install.ps1 | iex' | Out-Null
            Assert-Success 'Installing uv'
        }
        $uv = Find-Uv
        if (-not $uv) { throw (Msg 'uv was installed but cannot be found. Open a new terminal and run this again.' 'uv \u5df2\u7ecf\u88c5\u597d\uff0c\u4f46\u627e\u4e0d\u5230\u5b83\u3002\u8bf7\u6253\u5f00\u4e00\u4e2a\u65b0\u7684\u7ec8\u7aef\u7a97\u53e3\uff0c\u518d\u8fd0\u884c\u4e00\u6b21\u8fd9\u6761\u547d\u4ee4\u3002') }
    }

    $bin = (& $uv tool dir --bin | Out-String).Trim()
    Assert-Success 'Finding the mneva command'
    # On this window's PATH before the install, so uv does not warn that the
    # folder is missing from PATH (a fresh uv install has just added it to
    # the user's PATH for later windows). `irm | iex` runs in the user's own
    # window, so mneva also works here right away.
    if (($env:Path -split ';') -notcontains $bin) { $env:Path = "$bin;$env:Path" }

    Write-Host (Msg 'Installing mneva (the first time takes a minute or two)...' '\u6b63\u5728\u5b89\u88c5 mneva\uff0c\u7b2c\u4e00\u6b21\u5927\u7ea6\u9700\u8981\u4e00\u5230\u4e24\u5206\u949f...')
    & $uv tool install $package
    Assert-Success 'Installing mneva'

    & (Join-Path $bin 'mneva.exe') setup
    $setupFailed = $LASTEXITCODE -ne 0

    # Later terminals find `mneva` (and uv, which shares the folder by default).
    & $uv tool update-shell
    Assert-Success 'Adding mneva to PATH'

    if ($setupFailed) {
        Write-Warning (Msg 'mneva is installed, but setup reported a problem above. Fix it, then run: mneva setup' 'mneva \u5df2\u7ecf\u88c5\u597d\uff0c\u4f46\u4e0a\u9762\u7684\u8bbe\u7f6e\u6b65\u9aa4\u62a5\u4e86\u9519\u3002\u5904\u7406\u597d\u4ee5\u540e\u8fd0\u884c\uff1amneva setup')
    } else {
        Write-Host ''
        Write-Host (Msg 'mneva is installed. Open a new terminal to use the mneva command.' 'mneva \u5df2\u7ecf\u88c5\u597d\u3002\u6253\u5f00\u4e00\u4e2a\u65b0\u7684\u7ec8\u7aef\u7a97\u53e3\uff0c\u5c31\u80fd\u4f7f\u7528 mneva \u547d\u4ee4\u3002')
    }
}
