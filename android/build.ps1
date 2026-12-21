# Olivia Android native app build script (pure ASCII header).
# Builds a native multi-activity APK with local data + SQLite memory.

param(
    [string]$SdkRoot = "",
    [string]$JavaHome = "",
    [string]$Keystore = "",
    [bool]$SkipSign = $false
)

$ErrorActionPreference = "Stop"

# ---- Resolve SDK ----
if (-not $SdkRoot) {
    $candidates = @(
        "$env:LOCALAPPDATA\Android\Sdk",
        "$env:USERPROFILE\Android\Sdk",
        "$env:ANDROID_HOME"
    )
    foreach ($c in $candidates) {
        if ($c -and (Test-Path "$c\build-tools")) { $SdkRoot = $c; break }
    }
}
if (-not $SdkRoot) { throw "Android SDK not found. Pass -SdkRoot." }

$BuildTools = Get-ChildItem "$SdkRoot\build-tools" -Directory | Sort-Object Name -Descending | Select-Object -First 1
if (-not $BuildTools) { throw "No build-tools found in $SdkRoot" }
$BT = $BuildTools.FullName

# ---- Resolve JDK ----
if (-not $JavaHome) {
    $candidates = @(
        "C:\Program Files\Eclipse Adoptium\jdk-17.0.21.10002-hotspot",
        "C:\Program Files\Java\jdk-17"
    )
    foreach ($c in $candidates) {
        if (Test-Path "$c\bin\javac.exe") { $JavaHome = $c; break }
    }
    if (-not $JavaHome) {
        # 任意 jdk-17* 安装目录（版本号因安装器而异，不锁死具体小版本）
        $found = Get-ChildItem "C:\Program Files\Eclipse Adoptium" -Directory -Filter "jdk-17*" -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if ($found -and (Test-Path "$($found.FullName)\bin\javac.exe")) { $JavaHome = $found.FullName }
    }
}
if (-not $JavaHome) { throw "JDK not found. Pass -JavaHome." }
$env:JAVA_HOME = $JavaHome

# ---- Paths ----
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Src = "$Root\src"
$Res = "$Root\res"
$Assets = "$Root\app\src\main\assets"
$Build = "$Root\build"
$AndroidJar = "$SdkRoot\platforms\android-34\android.jar"
$Manifest = "$Root\AndroidManifest.xml"

New-Item -ItemType Directory -Force -Path $Build, $Assets | Out-Null

# ---- Clean build dir ----
Remove-Item "$Build\*" -Recurse -Force -ErrorAction SilentlyContinue

# ---- Copy data.json + card images ----
$CardSrc = "$Root\..\agent\cards"
if (Test-Path "$CardSrc\*.jpeg") {
    Copy-Item "$CardSrc\*.jpeg" $Assets -Force
    Write-Host "Copied card images to assets"
}

# ---- Step 1: Compile resources ----
Write-Host "Compiling resources..."
& "$BT\aapt2.exe" compile --dir "$Res" -o "$Build\compiled_res.zip"
if ($LASTEXITCODE -ne 0) { throw "aapt2 compile failed" }

# ---- Step 2: Link resources + generate R.java ----
Write-Host "Linking resources..."
& "$BT\aapt2.exe" link --java "$Build\gen" -o "$Build\base.apk" -I $AndroidJar --manifest $Manifest "$Build\compiled_res.zip"
if ($LASTEXITCODE -ne 0) { throw "aapt2 link failed" }

# ---- Step 3: Compile Java (including R.java) ----
$GenFiles = Get-ChildItem "$Build\gen" -Recurse -Filter "*.java" | ForEach-Object { $_.FullName }
$JavaFiles = Get-ChildItem $Src -Recurse -Filter "*.java" | ForEach-Object { $_.FullName }
$AllFiles = @($GenFiles) + $JavaFiles
Write-Host "Compiling $($AllFiles.Count) Java files..."
& "$JavaHome\bin\javac.exe" -encoding UTF-8 -source 11 -target 11 -classpath $AndroidJar -d "$Build\classes" $AllFiles
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

# ---- Step 4: DEX ----
Write-Host "Converting to DEX..."
$ClassFiles = Get-ChildItem "$Build\classes" -Recurse -Filter "*.class" | ForEach-Object { $_.FullName }
& "$BT\d8.bat" --release --min-api 24 --output "$Build" $ClassFiles
if ($LASTEXITCODE -ne 0) { throw "d8 failed" }

# ---- Step 5: Add dex + assets to base.apk ----
Write-Host "Packaging APK..."
& python "$Root\tools\package_apk.py" "$Build" "$Assets"

# ---- Step 6: Align + Sign ----
& "$BT\zipalign.exe" -f 4 "$Build\unsigned.apk" "$Build\aligned.apk"
if ($LASTEXITCODE -ne 0) { throw "zipalign failed" }

if (-not $SkipSign) {
    if (-not $Keystore) { $Keystore = "$Root\keystore\olivia-release.jks" }
    & "$BT\apksigner.bat" sign --ks $Keystore --ks-key-alias olivia --ks-pass pass:olivia123 --out "$Build\Olivia-release.apk" "$Build\aligned.apk"
    if ($LASTEXITCODE -ne 0) { throw "apksigner failed" }
    Write-Host "APK built: $Build\Olivia-release.apk"
} else {
    Copy-Item "$Build\aligned.apk" "$Build\Olivia-release.apk" -Force
    Write-Host "APK built (unsigned): $Build\Olivia-release.apk"
}
