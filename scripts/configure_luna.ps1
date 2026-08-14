param(
    [Parameter(Mandatory = $true)]
    [string]$LunaRoot,
    [Parameter(Mandatory = $true)]
    [string]$LlamaServer,
    [Parameter(Mandatory = $true)]
    [string]$SakuraModel,
    [string]$Glossary = (Join-Path (Split-Path $PSScriptRoot) 'data\bakumatsu_glossary.csv'),
    [switch]$EnableBing
)

$ErrorActionPreference = 'Stop'
$configPath = Join-Path $LunaRoot 'userconfig\config.json'
$translatorPath = Join-Path $LunaRoot 'userconfig\translatorsetting.json'
foreach ($path in @($configPath, $translatorPath, $LlamaServer, $SakuraModel, $Glossary)) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Required file not found: $path"
    }
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
Copy-Item -LiteralPath $configPath -Destination "$configPath.backup-$stamp"
Copy-Item -LiteralPath $translatorPath -Destination "$translatorPath.backup-$stamp"

$config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
$translator = Get-Content -LiteralPath $translatorPath -Raw -Encoding UTF8 | ConvertFrom-Json
$terms = Import-Csv -LiteralPath $Glossary -Encoding UTF8 | ForEach-Object {
    [ordered]@{
        use = $true
        src = $_.source
        dst = $_.target
        info = $_.category
        'case-sensitive' = $true
        'whole-word' = $false
    }
}

$config.history.autosave = $true
$config.history.showorigin = $true
$config.history.showtrans = $true
$config.history.showtransname = $true
$config.history.showtime = $true
$config.transoptimi.noundict = $true
$config.noundictconfig_ex = @($terms)
$config.fanyi.sakura.use = $true
$config.fanyi.bing.use = [bool]$EnableBing
$config.fix_translate_rank_rank = if ($EnableBing) { @('sakura', 'bing') } else { @('sakura') }
$config.'llama.cpp' = [ordered]@{
    'llama-server.exe.dir' = Split-Path $LlamaServer
    'llama-server.exe' = Split-Path $LlamaServer -Leaf
    models = Split-Path $SakuraModel
    model = Split-Path $SakuraModel -Leaf
    autolaunch = $false
    autoupdate = $false
    host = '127.0.0.1'
    port = 8080
    'gpu-layers-which' = 'number'
    'gpu-layers' = 99
    'ctx-size-use' = $true
    'ctx-size' = 4096
    'parallel-use' = $true
    parallel = 1
    'flash-attn' = 'on'
    mmap = $true
    mlock = $false
    device = 'auto'
}

$translator.sakura.args.'API接口地址' = 'http://127.0.0.1:8080/'
$translator.sakura.args.model = Split-Path $SakuraModel -Leaf
$translator.sakura.args.modellistcache = @(Split-Path $SakuraModel -Leaf)
$translator.sakura.args.'流式输出' = $false
$translator.sakura.args.Temperature = 0.1
$translator.sakura.args.'Temperature.use' = $true
$translator.sakura.args.top_p = 0.8
$translator.sakura.args.prompt_version_1 = 'SakuraLLM v1.0'

$utf8 = [System.Text.UTF8Encoding]::new($false)
function Write-JsonAtomically([string]$Path, $Value) {
    $temporary = "$Path.tmp"
    [System.IO.File]::WriteAllText($temporary, ($Value | ConvertTo-Json -Depth 100), $utf8)
    Move-Item -LiteralPath $temporary -Destination $Path -Force
}
Write-JsonAtomically $configPath $config
Write-JsonAtomically $translatorPath $translator

Write-Host "Configured LunaTranslator with $($terms.Count) glossary terms. Backups use suffix backup-$stamp."
