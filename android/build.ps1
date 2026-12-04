# Olivia Android shell -- built with the SDK's own aapt2 / d8 / apksigner, no gradle.
#
#   powershell -ExecutionPolicy Bypass -File build.ps1
#
# Output: build\Olivia-release.apk
#
# Version is read from pyproject.toml at the repo root (single source of truth)
# and stamped into both the manifest and the APK.
param(
    [string]$SdkRoot = "",
    [string]$Keystore = "keystore\olivia-release.jks",
    [string]$StorePass = "olivia-tarot",
    [string]$KeyAlias = "olivia"
)

$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here

# --- Version: single source of truth in pyproject.toml ------------------------
$pyproject = Join-Path $here "..\pyproject.toml"
if (-not (Test-Path $pyproject)) { throw "pyproject.toml not found next to android/" }
$pp = Get-Content $pyproject -Raw
if ($pp -notmatch '(?m)^\s*version\s*=\s*"(\d+)\.(\d+)\.(\d+)"') {
    throw "cannot parse version from pyproject.toml"
}
$major, $minor, $patch = $Matches[1], $Matches[2], $Matches[3]
$versionName = "$major.$minor.$patch"
$versionCode = [int]$major * 10000 + [int]$minor * 100 + [int]$patch
Write-Host "version: $versionName ($versionCode)"

# --- SDK: auto-detect ---------------------------------------------------------
if (-not $SdkRoot) {
    foreach ($cand in @($env:ANDROID_SDK_ROOT, $env:ANDROID_HOME, "..\..\android\sdk")) {
        if ($cand -and (Test-Path (Join-Path $cand "platforms"))) { $SdkRoot = $cand; break }
    }
    if (-not $SdkRoot) { throw "Android SDK not found: pass -SdkRoot or set ANDROID_SDK_ROOT" }
}
$sdk = (Resolve-Path $SdkRoot).Path

# build-tools: newest installed version, not a hardcoded one
$btDir = Join-Path $sdk "build-tools"
$bt = Get-ChildItem $btDir -Directory -ErrorAction SilentlyContinue |
    Sort-Object Name -Descending | Select-Object -First 1
if (-not $bt) { throw "no build-tools under $btDir" }
$btPath = $bt.FullName
Write-Host "build-tools: $($bt.Name)"

# platform jar: highest available platform
$platDir = Join-Path $sdk "platforms"
$plat = Get-ChildItem $platDir -Directory -ErrorAction SilentlyContinue |
    Where-Object { Test-Path (Join-Path $_.FullName "android.jar") } |
    Sort-Object { [int]($_.Name -replace 'android-', '') } -Descending | Select-Object -First 1
if (-not $plat) { throw "no platforms/android-*/android.jar under $platDir" }
$jar = Join-Path $plat.FullName "android.jar"
Write-Host "platform: $($plat.Name)"

# JDK: JAVA_HOME first, then sdk/jdk/*, then javac on PATH
$jdk = ""
if ($env:JAVA_HOME -and (Test-Path (Join-Path $env:JAVA_HOME "bin\javac.exe"))) {
    $jdk = (Resolve-Path $env:JAVA_HOME).Path
} else {
    $jdkCand = Get-ChildItem (Join-Path $sdk "jdk") -Directory -ErrorAction SilentlyContinue |
        Where-Object { Test-Path (Join-Path $_.FullName "bin\javac.exe") } |
        Sort-Object Name -Descending | Select-Object -First 1
    if ($jdkCand) { $jdk = $jdkCand.FullName }
}
if (-not $jdk) {
    $onPath = Get-Command javac -ErrorAction SilentlyContinue
    if ($onPath) { $jdk = Split-Path -Parent (Split-Path -Parent $onPath.Source) }
}
if (-not $jdk -or -not (Test-Path (Join-Path $jdk "bin\javac.exe"))) {
    throw "no JDK found: set JAVA_HOME or put jdk/ under the SDK root"
}
$javac = Join-Path $jdk "bin\javac.exe"
$keytool = Join-Path $jdk "bin\keytool.exe"
Write-Host "jdk: $jdk"

$aapt2 = Join-Path $btPath "aapt2.exe"
$d8    = Join-Path $btPath "d8.bat"
$zip   = Join-Path $btPath "zipalign.exe"
$sign  = Join-Path $btPath "apksigner.bat"

foreach ($p in @($javac, $aapt2, $d8, $zip, $sign, $jar)) {
    if (-not (Test-Path $p)) { throw "missing build tool: $p" }
}

# d8.bat / apksigner.bat look for java via JAVA_HOME
$env:JAVA_HOME = $jdk
$env:PATH = (Join-Path $jdk "bin") + ";" + $env:PATH

$build = Join-Path $here "build"
if (Test-Path $build) { Remove-Item -Recurse -Force $build }
New-Item -ItemType Directory -Path (Join-Path $build "classes") | Out-Null
New-Item -ItemType Directory -Path (Join-Path $build "dex")     | Out-Null

Write-Host "[1/6] javac"
& $javac -encoding UTF-8 -source 8 -target 8 -nowarn `
    -classpath $jar -d (Join-Path $build "classes") `
    (Join-Path $here "src\com\olivia\tarot\MainActivity.java")
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

Write-Host "[2/6] d8"
$classes = @(Get-ChildItem -Recurse -Filter *.class (Join-Path $build "classes") |
    ForEach-Object { $_.FullName })
& $d8 --lib $jar --min-api 24 --output (Join-Path $build "dex") $classes
if ($LASTEXITCODE -ne 0) { throw "d8 failed" }

Write-Host "[3/6] resources"
& $aapt2 compile --dir (Join-Path $here "res") -o (Join-Path $build "res.zip")
if ($LASTEXITCODE -ne 0) { throw "aapt2 compile failed" }
& $aapt2 link -o (Join-Path $build "base.apk") -I $jar `
    --manifest (Join-Path $here "AndroidManifest.xml") `
    --min-sdk-version 24 --target-sdk-version 34 `
    --version-code $versionCode --version-name $versionName `
    (Join-Path $build "res.zip")
if ($LASTEXITCODE -ne 0) { throw "aapt2 link failed" }

Write-Host "[4/6] merge classes.dex"
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { $py = "py" }
& $py (Join-Path $here "tools\merge_dex.py") `
    (Join-Path $build "base.apk") `
    (Join-Path $build "dex\classes.dex") `
    (Join-Path $build "unsigned.apk")
if ($LASTEXITCODE -ne 0) { throw "merge dex failed" }

Write-Host "[5/6] zipalign"
& $zip -f -p 4 (Join-Path $build "unsigned.apk") (Join-Path $build "aligned.apk")
if ($LASTEXITCODE -ne 0) { throw "zipalign failed" }

Write-Host "[6/6] sign"
$ks = Join-Path $here $Keystore
if (-not (Test-Path $ks)) {
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $ks) | Out-Null
    Write-Host "  generating signing key: $Keystore (pass: $StorePass)"
    & $keytool -genkeypair -v -keystore $ks -alias $KeyAlias `
        -keyalg RSA -keysize 2048 -validity 10000 `
        -storepass $StorePass -keypass $StorePass `
        -dname "CN=Olivia, OU=Personal, O=Olivia, L=Shanghai, ST=Shanghai, C=CN"
    if ($LASTEXITCODE -ne 0) { throw "keytool failed" }
}
& $sign sign --ks $ks --ks-key-alias $KeyAlias `
    --ks-pass "pass:$StorePass" --key-pass "pass:$StorePass" `
    --out (Join-Path $build "Olivia-release.apk") (Join-Path $build "aligned.apk")
if ($LASTEXITCODE -ne 0) { throw "apksigner failed" }

& $sign verify (Join-Path $build "Olivia-release.apk")
if ($LASTEXITCODE -ne 0) { throw "signature verify failed" }

$apk = Join-Path $build "Olivia-release.apk"
$kb = [math]::Round((Get-Item $apk).Length / 1KB, 1)
Write-Host ""
Write-Host "OK -> $apk  ($kb KB)  v$versionName ($versionCode)"
