# Runs the sensitivity queue, skipping whatever is already finished.
#
# Safe to run as often as you like. A job that has an OK row in
# results/run_status.csv is skipped. The S3 scans are invoked with --resume, so
# a scan that was interrupted part way restarts at the next k rather than at
# the first one. Use pause_sensitivity.ps1 to stop.
#
# The "what" field is quoted on write because it contains commas. An earlier
# version wrote it bare, which shifted every later column and made Import-Csv
# read "outcome" as part of the description, so no job was ever recognised as
# done. The done-test below reads the raw text instead, so it holds whether or
# not a row was written by that earlier version.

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

function Test-JobDone($job) {
  $raw = Get-Content $status -Raw -ErrorAction SilentlyContinue
  if (-not $raw) { return $false }
  # a finished row is: <job>,<description, possibly quoted>,OK,<times>,<log>
  return ($raw -match ("(?m)^" + [regex]::Escape($job) + ',.*?,"?OK"?,'))
}

function Invoke-Job($job, $what, $logfile, $argList) {
  if (Test-JobDone $job) { "skipping $job (already OK)"; return 0 }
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

"=== sensitivity queue started $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" |
  Out-File -Append -Encoding utf8 (Join-Path $logs "master.txt")

Invoke-Job "s2_base" "fragility - base plans" "s2.txt" `
  @("-X","utf8","-u","s2_fragility.py")

Invoke-Job "s1_regionA" "quota sweep - 3 seeds x 60s" "s1_regionA.txt" `
  @("-X","utf8","-u","s1_quota.py","--region","regionA","--seeds","1,2,3","--seconds","60")

Invoke-Job "s1_regionB" "quota sweep - 1 seed x 120s + nn_ls" "s1_regionB.txt" `
  @("-X","utf8","-u","s1_quota.py","--region","regionB","--seeds","1","--seconds","120","--nnls")

Invoke-Job "s3_regionA" "visibility weight - budget 57.147174" "s3_regionA.txt" `
  @("-X","utf8","-u","s3_visibility.py","--region","regionA","--budget","57.147174","--seconds","20","--resume")

# Re-run S2 now that the buffer plans exist, and add the Monte Carlo.
Invoke-Job "s2_full" "fragility - base + buffer plans - random yields" "s2.txt" `
  @("-X","utf8","-u","s2_fragility.py","--full","--mc")

# Optional, last: the same visibility scan on region B.
Invoke-Job "s3_regionB" "visibility weight - budget 270.414921" "s3_regionB.txt" `
  @("-X","utf8","-u","s3_visibility.py","--region","regionB","--budget","270.414921","--seconds","60","--alphas","0,0.2,0.4,0.6,0.8,1","--resume")

Invoke-Job "figures" "all sensitivity figures" "figures.txt" `
  @("-X","utf8","-u","figures_sens.py")

"=== sensitivity queue finished $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" |
  Out-File -Append -Encoding utf8 (Join-Path $logs "master.txt")
"finished $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" |
  Out-File -Encoding utf8 (Join-Path $sens "SENSITIVITY_DONE.txt")
