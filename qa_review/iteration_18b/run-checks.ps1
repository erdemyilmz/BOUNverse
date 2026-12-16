$ErrorActionPreference='Stop'
$env:PLAYWRIGHT_BROWSERS_PATH=Join-Path $PWD 'qa_review/.browser-cache'
$env:BOUNVERSE_CHROMIUM=Join-Path $PWD 'qa_review/.browser-cache/chromium-1259/chrome-win64/chrome.exe'
$env:BOUNVERSE_PHASE='after'
$checks=@()
foreach($task in @('unit','build','walking-interactive','walking-recorded','performance','geometry-proof','browser','campus','splats')){
 $started=Get-Date
 if($task -eq 'walking-recorded'){$env:BOUNVERSE_VIDEO='1';node qa_review/iteration_18b/walking.mjs *> qa_review/iteration_18b/walking-recorded.log;Remove-Item Env:BOUNVERSE_VIDEO -ErrorAction SilentlyContinue}
 elseif($task -eq 'walking-interactive'){node qa_review/iteration_18b/walking.mjs *> qa_review/iteration_18b/walking-interactive.log}
 elseif($task -eq 'unit'){npm test --prefix frontend *> qa_review/iteration_18b/unit.log}
 elseif($task -eq 'build'){npm run build --prefix frontend *> qa_review/iteration_18b/build.log}
 elseif($task -in @('browser','campus','splats')){npm run "test:$task" --prefix frontend *> "qa_review/iteration_18b/regression-$task.log"}
 else{node "qa_review/iteration_18b/$task.mjs" *> "qa_review/iteration_18b/$task.log"}
 $code=$LASTEXITCODE
 $checks+=@{task=$task;exit=$code;seconds=((Get-Date)-$started).TotalSeconds}
 $checks|ConvertTo-Json|Set-Content qa_review/iteration_18b/checks.json
 Write-Output "$task exit=$code"
 if($code -ne 0){exit $code}
}
