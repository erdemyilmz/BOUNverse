if(Test-Path qa_review/iteration_18b/PAUSE_QA){Write-Output 'Paused before gameplay checks for shader cache optimization';exit 0}
$ErrorActionPreference='Stop'
$env:PLAYWRIGHT_BROWSERS_PATH=Join-Path $PWD 'qa_review/.browser-cache'
$env:BOUNVERSE_CHROMIUM=Join-Path $PWD 'qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'
$env:BOUNVERSE_PHASE='after'
$checks=@(@{task='unit';exit=0},@{task='build';exit=0})
foreach($task in @('walking-interactive','walking-recorded','performance','wind-shadow','wind-controls','geometry-proof','browser','campus','splats','encode')){
 $started=Get-Date
 if($task -eq 'walking-recorded'){$env:BOUNVERSE_VIDEO='1';node qa_review/iteration_18b/walking-offline.mjs *> qa_review/iteration_18b/walking-recorded.log;Remove-Item Env:BOUNVERSE_VIDEO -ErrorAction SilentlyContinue}
 elseif($task -eq 'walking-interactive'){node qa_review/iteration_18b/walking.mjs *> qa_review/iteration_18b/walking-interactive.log}
 elseif($task -in @('browser','campus','splats')){npm run "test:$task" --prefix frontend *> "qa_review/iteration_18b/regression-$task.log"}
 elseif($task -eq 'encode'){node qa_review/iteration_18b/encode-recording.mjs *> qa_review/iteration_18b/encode.log}
 else{node "qa_review/iteration_18b/$task.mjs" *> "qa_review/iteration_18b/$task.log"}
 $code=$LASTEXITCODE
 $checks+=@{task=$task;exit=$code;seconds=((Get-Date)-$started).TotalSeconds}
 $checks|ConvertTo-Json|Set-Content qa_review/iteration_18b/checks18.json
 Write-Output "$task exit=$code"
 if($code -ne 0){exit $code}
}
