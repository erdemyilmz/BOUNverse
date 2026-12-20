$ErrorActionPreference='Stop'
$qa='qa_review/iteration_24b'
$env:BOUNVERSE_CHROMIUM=(Resolve-Path 'qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe').Path
while (!(Test-Path "$qa/optimized.json") -or !((Get-Content "$qa/optimized.json" -Raw|ConvertFrom-Json).PSObject.Properties.Name -contains 'pass')) { Start-Sleep -Seconds 2 }
$final=Get-Content "$qa/optimized.json" -Raw|ConvertFrom-Json
if (!$final.pass) { throw 'Final still capture failed; inspect its retained errors before continuing.' }
$results=[System.Collections.Generic.List[object]]::new()
function Save-Result($name,$code) {
 $results.Add(@{stage=$name;exit=$code;time=(Get-Date -Format o)})
 $results|ConvertTo-Json|Set-Content "$qa/verification-optimized.json"
 Write-Output "$name exit=$code"
 if ($code -ne 0) { throw "Failed $name; retained log in $qa" }
}
Write-Output 'Unit tests'
npm --prefix frontend test *> "$qa/unit-optimized.log"
Save-Result 'unit' $LASTEXITCODE
Write-Output 'Private build'
npm --prefix frontend run build *> "$qa/build-optimized.log"
Save-Result 'build' $LASTEXITCODE
Write-Output 'Browser and streaming regression'
npm --prefix frontend run test:browser *> "$qa/browser-optimized.log"
Save-Result 'browser' $LASTEXITCODE
Write-Output 'Campus regression'
npm --prefix frontend run test:campus *> "$qa/campus-optimized.log"
Save-Result 'campus' $LASTEXITCODE
Write-Output 'Native splat regression'
npm --prefix frontend run test:splats *> "$qa/splats-optimized.log"
Save-Result 'splats' $LASTEXITCODE
Write-Output 'Unrecorded matched continuous walk'
$env:BOUNVERSE_PHASE='walk-optimized'
node "$qa/walk.mjs" *> "$qa/walk-optimized.log"
Save-Result 'walk-optimized' $LASTEXITCODE
Write-Output 'Visual modes and quality/collision parity'
node "$qa/mode-regression.mjs" mode-optimized *> "$qa/mode-optimized.log"
Save-Result 'mode-optimized' $LASTEXITCODE
Write-Output 'Day continuous walking recording'
$env:BOUNVERSE_VIDEO='1'
$env:BOUNVERSE_PHASE='video-day'
node "$qa/walk.mjs" *> "$qa/video-day.log"
Save-Result 'video-day' $LASTEXITCODE
Write-Output 'Night continuous walking recording'
$env:BOUNVERSE_PHASE='video-night'
$env:ATMOSPHERE='production-bosphorus-night'
$env:SHORT='1'
node "$qa/walk.mjs" *> "$qa/video-night.log"
Save-Result 'video-night' $LASTEXITCODE
Write-Output 'Sunset continuous walking recording'
$env:BOUNVERSE_PHASE='video-sunset'
$env:ATMOSPHERE='production-sunset'
node "$qa/walk.mjs" *> "$qa/video-sunset.log"
Save-Result 'video-sunset' $LASTEXITCODE
Remove-Item Env:BOUNVERSE_VIDEO,Env:BOUNVERSE_PHASE,Env:ATMOSPHERE,Env:SHORT
Write-Output 'All GPU captures finished. Encoding may now run.'


