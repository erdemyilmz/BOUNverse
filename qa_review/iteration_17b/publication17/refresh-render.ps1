$env:PLAYWRIGHT_BROWSERS_PATH=Join-Path $PWD 'qa_review/.browser-cache'
$env:BOUNVERSE_CHROMIUM=Join-Path $PWD 'qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'
$checks=@(Get-Content qa_review/iteration_17b/publication17/checks.json -Raw | ConvertFrom-Json)
$checks | ConvertTo-Json | Set-Content qa_review/iteration_17b/publication17/checks-before-vegetation.json
foreach($task in @('comparison','walking-recorded','geometry-proof','loading','performance','browser')) {
 $started=Get-Date
 if($task -eq 'walking-recorded') { $env:BOUNVERSE_VIDEO='1'; node qa_review/iteration_17b/publication17/walking.mjs *> qa_review/iteration_17b/publication17/walking-recorded.log; Remove-Item Env:BOUNVERSE_VIDEO -ErrorAction SilentlyContinue }
 elseif($task -eq 'browser') { npm run test:browser --prefix frontend *> qa_review/iteration_17b/publication17/regression-browser.log }
 else { node "qa_review/iteration_17b/publication17/$task.mjs" *> "qa_review/iteration_17b/publication17/$task.log" }
 $result=@{task=$task;exit=$LASTEXITCODE;seconds=((Get-Date)-$started).TotalSeconds;reason='Final full-column plant clipping and conifer proxy coverage'}
 $checks=@($checks | Where-Object {$_.task -ne $task})+$result
 $checks | ConvertTo-Json | Set-Content qa_review/iteration_17b/publication17/checks.json
 Write-Output "$task exit=$LASTEXITCODE"
}
