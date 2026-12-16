$env:PLAYWRIGHT_BROWSERS_PATH=Join-Path $PWD 'qa_review/.browser-cache'
$env:BOUNVERSE_CHROMIUM=Join-Path $PWD 'qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'
$checks=@()
foreach($task in @('comparison','walking-recorded','geometry-proof','loading','fallback','performance','campus','browser','splats')) {
 $started=Get-Date
 if($task -eq 'walking-recorded') { $env:BOUNVERSE_VIDEO='1'; node qa_review/iteration_17b/publication17/walking.mjs *> qa_review/iteration_17b/publication17/walking-recorded.log; Remove-Item Env:BOUNVERSE_VIDEO -ErrorAction SilentlyContinue }
 elseif($task -in @('campus','browser','splats')) { npm run "test:$task" --prefix frontend *> "qa_review/iteration_17b/publication17/regression-$task.log" }
 else { node "qa_review/iteration_17b/publication17/$task.mjs" *> "qa_review/iteration_17b/publication17/$task.log" }
 $checks+=@{task=$task;exit=$LASTEXITCODE;seconds=((Get-Date)-$started).TotalSeconds}
 $checks | ConvertTo-Json | Set-Content qa_review/iteration_17b/publication17/checks.json
 Write-Output "$task exit=$LASTEXITCODE"
}
