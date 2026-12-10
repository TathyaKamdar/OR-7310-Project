# Superseded by run_sensitivity_queue.ps1, which skips finished jobs and
# resumes an interrupted S3 scan at the next k. Kept for the record.
# Resumes the sensitivity queue after s2_base and s1_regionA.
#
# Those two jobs completed under run_sensitivity.ps1. s1_regionB was then
# stopped and s1_quota.py corrected (it had been taking the best GRASP run as
# the plan for each quota level, which on region B discards the better nn_ls
# plan). This script runs what is left, in the same order and with the same
# logging as run_sensitivity.ps1.

$ErrorActionPreference = "Continue"
$scripts = $PSScriptRoot
$sens = Split-Path $scripts -Parent
Set-Location -Path $scripts
$py = "python"
$logs = Join-Path $sens "logs"
$status = Join-Path $sens "results\run_status.csv"

if (-not (Test-Path $status)) {
  "job,what,outcome,started,finished,log" | Out-File -Encoding utf8 $status
}

function Invoke-Job($job, $what, $logfile, $argList) {
  $log = Join-Path $logs $logfile
  $start = Get-Date -Format "HH:mm:ss"
  "[$start] START $job : $py $($argList -join ' ')" | Out-File -Append -Encoding utf8 $log
  & $py @argList 2>&1 | Out-File -Append -Encoding utf8 $log
  $code = $LASTEXITCODE
  if ($code -ne 0) {
    "[$(Get-Date -Format 'HH:mm:ss')] FAILED $job (exit $code) - retrying once" |
      Out-File -Append -Encoding utf8 $log
    & $py @argList 2>&1 | Out-File -Append -Encoding utf8 $log
    $code = $LASTEXITCODE
  }
  $end = Get-Date -Format "HH:mm:ss"
  $outcome = if ($code -eq 0) { "OK" } else { "FAILED" }
  "[$end] $outcome $job" | Out-File -Append -Encoding utf8 $log
  "$job,`"$what`",$outcome,$start,$end,$logfile" | Out-File -Append -Encoding utf8 $status
  return $code
}

"=== sensitivity resumed $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" |
  Out-File -Append -Encoding utf8 (Join-Path $logs "master.txt")

Invoke-Job "s1_regionB" "quota sweep - 1 seed x 120s + nn_ls" "s1_regionB.txt" `
  @("-X","utf8","-u","s1_quota.py","--region","regionB","--seeds","1","--seconds","120","--nnls")

Invoke-Job "s3_regionA" "visibility weight - budget 57.147174" "s3_regionA.txt" `
  @("-X","utf8","-u","s3_visibility.py","--region","regionA","--budget","57.147174","--seconds","20")

# Re-run S2 now that the buffer plans exist, and add the Monte Carlo.
Invoke-Job "s2_full" "fragility - base + buffer plans - random yields" "s2.txt" `
  @("-X","utf8","-u","s2_fragility.py","--full","--mc")

# Optional, last: the same visibility scan on region B.
Invoke-Job "s3_regionB" "visibility weight - budget 270.414921" "s3_regionB.txt" `
  @("-X","utf8","-u","s3_visibility.py","--region","regionB","--budget","270.414921","--seconds","60","--alphas","0,0.2,0.4,0.6,0.8,1")

Invoke-Job "figures" "all sensitivity figures" "figures.txt" `
  @("-X","utf8","-u","figures_sens.py")

"=== sensitivity finished $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" |
  Out-File -Append -Encoding utf8 (Join-Path $logs "master.txt")
"finished $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" |
  Out-File -Encoding utf8 (Join-Path $sens "SENSITIVITY_DONE.txt")
