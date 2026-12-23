$ErrorActionPreference='Stop'
$qaRoot245=Join-Path $PWD 'qa_review/iteration_24_5'
$env:BOUNVERSE_CHROMIUM=(Resolve-Path 'qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe').Path
function Invoke-Check245([string]$name,[scriptblock]$action){
 Write-Output "START $name $(Get-Date -Format o)"
 & $action *>&1 | Tee-Object -FilePath (Join-Path $qaRoot245 ($name+'.log'))
 if($LASTEXITCODE -ne 0){throw "$name failed with $LASTEXITCODE"}
 Write-Output "PASS $name $(Get-Date -Format o)"
}
$env:UNCAPPED='1';$env:LEGACY245='1';$env:BOUNVERSE_PHASE='walk-before-uncapped'
Invoke-Check245 'walk-before-uncapped' {node qa_review/iteration_24_5/walk.mjs}
Remove-Item Env:LEGACY245
$env:BOUNVERSE_PHASE='walk-after-uncapped'
Invoke-Check245 'walk-after-uncapped' {node qa_review/iteration_24_5/walk.mjs}
Remove-Item Env:UNCAPPED
$env:BOUNVERSE_PHASE='walk-after'
Invoke-Check245 'walk-after' {node qa_review/iteration_24_5/walk.mjs}
$env:ATMOSPHERE='production-bosphorus-night';$env:BOUNVERSE_PHASE='walk-night-after'
Invoke-Check245 'walk-night-after' {node qa_review/iteration_24_5/walk.mjs}
Remove-Item Env:ATMOSPHERE
Invoke-Check245 'modes-final' {node qa_review/iteration_24_5/mode-regression.mjs modes-final}
Invoke-Check245 'campus-final' {npm --prefix frontend run test:campus}
Invoke-Check245 'splats-final' {npm --prefix frontend run test:splats}
$env:BOUNVERSE_VIDEO='1';$env:BOUNVERSE_PHASE='video-day-final'
Invoke-Check245 'video-day-final' {node qa_review/iteration_24_5/walk.mjs}
$env:ATMOSPHERE='production-bosphorus-night';$env:BOUNVERSE_PHASE='video-night-final'
Invoke-Check245 'video-night-final' {node qa_review/iteration_24_5/walk.mjs}
Remove-Item Env:ATMOSPHERE;Remove-Item Env:BOUNVERSE_VIDEO
Invoke-Check245 'browser-final' {npm --prefix frontend run test:browser}
Invoke-Check245 'build-final' {npm --prefix frontend run build}
Write-Output 'All sequential checks completed. Encode media only after this queue exits.'
