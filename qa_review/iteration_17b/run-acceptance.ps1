$ErrorActionPreference = 'Continue'
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD 'qa_review/.browser-cache'
$env:BOUNVERSE_CHROMIUM = Join-Path $PWD 'qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'
$checks = @()
foreach ($task in @('walking-interactive','comparison','walking-recorded','inspection','geometry-proof','presets','loading','fallback','performance','browser','campus','splats')) {
 $start = Get-Date
 if ($task -eq 'comparison') { $env:BOUNVERSE_RECAPTURE_PRODUCTION='1'; node qa_review/iteration_17b/comparison.mjs *> qa_review/iteration_17b/comparison.log; Remove-Item Env:BOUNVERSE_RECAPTURE_PRODUCTION -ErrorAction SilentlyContinue }
 elseif ($task -eq 'walking-recorded') { $env:BOUNVERSE_VIDEO='1'; node qa_review/iteration_17b/walking.mjs *> qa_review/iteration_17b/walking-recorded.log }
 elseif ($task -eq 'walking-interactive') { Remove-Item Env:BOUNVERSE_VIDEO -ErrorAction SilentlyContinue; node qa_review/iteration_17b/walking.mjs *> qa_review/iteration_17b/walking-interactive.log }
 elseif ($task -in @('browser','campus','splats')) { npm run "test:$task" --prefix frontend *> "qa_review/iteration_17b/regression-$task.log" }
 else { node "qa_review/iteration_17b/$task.mjs" *> "qa_review/iteration_17b/$task.log" }
 $checks += @{task=$task;exit=$LASTEXITCODE;seconds=((Get-Date)-$start).TotalSeconds}
 $checks | ConvertTo-Json | Set-Content qa_review/iteration_17b/checks.json
 Write-Output "$task exit=$LASTEXITCODE"
}
