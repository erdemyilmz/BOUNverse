$ErrorActionPreference='Stop'
$env:PLAYWRIGHT_BROWSERS_PATH=Join-Path $PWD 'qa_review/.browser-cache'
$env:BOUNVERSE_CHROMIUM=Join-Path $PWD 'qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'
$env:BOUNVERSE_PHASE='after'
$checks=@(Get-Content qa_review/iteration_18b/checks.json -Raw|ConvertFrom-Json);$refresh=@()
foreach($task in @('capture','walking-interactive','walking-recorded','performance','wind-shadow','geometry-proof','browser')){
 $started=Get-Date
 if($task -eq 'walking-recorded'){$env:BOUNVERSE_VIDEO='1';node qa_review/iteration_18b/walking.mjs *> qa_review/iteration_18b/walking-recorded.log;Remove-Item Env:BOUNVERSE_VIDEO -ErrorAction SilentlyContinue}
 elseif($task -eq 'walking-interactive'){node qa_review/iteration_18b/walking.mjs *> qa_review/iteration_18b/walking-interactive.log}
 elseif($task -eq 'browser'){npm run test:browser --prefix frontend *> qa_review/iteration_18b/regression-browser-final.log}
 else{node "qa_review/iteration_18b/$task.mjs" *> "qa_review/iteration_18b/$task.log"}
 $code=$LASTEXITCODE;$result=@{task=$task;exit=$code;seconds=((Get-Date)-$started).TotalSeconds;reason='Final static street/furniture category guard'}
 $refresh+= $result;$refresh|ConvertTo-Json|Set-Content qa_review/iteration_18b/final-refresh.json
 if($task -notin @('capture','wind-shadow')){$checks=@($checks|Where-Object task -ne $task)+$result;$checks|ConvertTo-Json|Set-Content qa_review/iteration_18b/checks.json}
 Write-Output "$task exit=$code"
 if($code -ne 0){exit $code}
}
