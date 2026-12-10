# OR 7310 overnight run, Saturday 5 -> Sunday 6 December 2026.
# Every job writes its own log and the script continues after any failure.
# One heavy job at a time: jobs run strictly in sequence.
# Finishes by writing OVERNIGHT_DONE.txt.

$ErrorActionPreference = "Continue"
Set-Location -Path $PSScriptRoot
$py = "python"
$status = Join-Path $PSScriptRoot "results\run_status.csv"
if (-not (Test-Path $status)) {
  "job,region,what,seed,time_limit,outcome,log" | Out-File -Encoding utf8 $status
}

function Write-Status($job, $region, $what, $seed, $tl, $outcome, $log) {
  "$job,$region,$what,$seed,$tl,$outcome,$log" | Out-File -Append -Encoding utf8 $status
}

function Invoke-Job($job, $region, $what, $seed, $tl, $logfile, $argList) {
  $stamp = Get-Date -Format "HH:mm:ss"
  "[$stamp] START $job : $py $($argList -join ' ')" | Out-File -Append -Encoding utf8 $logfile
  & $py @argList *>> $logfile
  $code = $LASTEXITCODE
  $stamp = Get-Date -Format "HH:mm:ss"
  if ($code -eq 0) {
    "[$stamp] OK $job" | Out-File -Append -Encoding utf8 $logfile
    Write-Status $job $region $what $seed $tl "OK" (Split-Path $logfile -Leaf)
  } else {
    "[$stamp] FAILED $job (exit $code)" | Out-File -Append -Encoding utf8 $logfile
    Write-Status $job $region $what $seed $tl "CRASH" (Split-Path $logfile -Leaf)
  }
  return $code
}

"=== overnight started $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" |
  Out-File -Encoding utf8 (Join-Path $PSScriptRoot "overnight_master_log.txt")

# ---------------------------------------------------------------- a) benchmark
Invoke-Job "a_bench" "both" "suite overnight" "" "" "bench_log.txt" `
  @("-X","utf8","-u","benchmark.py","--suite","overnight")

# ---------------------------------------------------------------- b) Part B heuristic
Invoke-Job "b_partb" "regionA" "all alphas" "1,2,3" "60" "partb_log.txt" `
  @("-X","utf8","-u","partb.py","--region","regionA","--seconds","60","--seeds","1,2,3")
Invoke-Job "b_partb" "regionB" "all alphas" "1,2,3" "300" "partb_log.txt" `
  @("-X","utf8","-u","partb.py","--region","regionB","--seconds","300","--seeds","1,2,3")

# ---------------------------------------------------------------- c) Part B AMPL on regionA
Invoke-Job "c_partb_ampl" "regionA" "5 alphas" "" "300" "partb_ampl_log.txt" `
  @("-X","utf8","-u","run_partb_ampl.py","--case","regionA","--alphas","0,0.25,0.5,0.75,1","--time","300")

# ---------------------------------------------------------------- d) cable polish
foreach ($r in @("regionA","regionB")) {
  $tag = & $py "pick_best.py" "bench" $r 2>$null
  if ($LASTEXITCODE -eq 0 -and $tag) {
    Invoke-Job "d_cable_polish" $r $tag "" "600" "cable_polish_log.txt" `
      @("-X","utf8","-u","cable_polish.py","--tag",$tag,"--time","600")
  } else {
    "no passing benchmark plan for $r" | Out-File -Append -Encoding utf8 "cable_polish_log.txt"
    Write-Status "d_cable_polish" $r "no plan" "" "600" "SKIPPED" "cable_polish_log.txt"
  }
}

# ---------------------------------------------------------------- e) Part B AMPL polish on regionB
foreach ($al in @("0","0.25","0.5","0.75","1")) {
  $tag = & $py "pick_best.py" "partb" "regionB" $al 2>$null
  if ($LASTEXITCODE -eq 0 -and $tag) {
    Invoke-Job "e_partb_polish" "regionB" "alpha=$al $tag" "" "300" "partb_polish_log.txt" `
      @("-X","utf8","-u","partb_polish.py","--tag",$tag,"--alpha",$al,"--time","300")
  } else {
    "no passing Part B plan for regionB alpha=$al" | Out-File -Append -Encoding utf8 "partb_polish_log.txt"
    Write-Status "e_partb_polish" "regionB" "alpha=$al no plan" "" "300" "SKIPPED" "partb_polish_log.txt"
  }
}

# ---------------------------------------------------------------- f) long regionA baseline
Invoke-Job "f_baseline3600" "regionA" "proof attempt" "" "3600" "regionA_3600_log.txt" `
  @("-X","utf8","-u","run_baseline.py","--case","regionA","--time","3600")

# ---------------------------------------------------------------- g) retry queue
# Retries only happen here, after every main job, and stop at 08:00.
$deadline = (Get-Date).Date.AddDays(1).AddHours(8)
"=== retry queue, deadline $deadline ===" | Out-File -Encoding utf8 "retry_log.txt"

$rows = @()
if (Test-Path $status) { $rows = Import-Csv $status }

foreach ($row in $rows) {
  if ((Get-Date) -ge $deadline) { "stopped: 08:00 reached" | Out-File -Append -Encoding utf8 "retry_log.txt"; break }
  if ($row.outcome -ne "CRASH") { continue }
  "retry (CRASH, one attempt): $($row.job) $($row.region) $($row.what)" |
    Out-File -Append -Encoding utf8 "retry_log.txt"
  switch -Wildcard ($row.job) {
    "b_partb" {
      Invoke-Job "g_retry_b" $row.region "retry" "1,2,3" $row.time_limit "retry_log.txt" `
        @("-X","utf8","-u","partb.py","--region",$row.region,"--seconds",$row.time_limit,"--seeds","1,2,3")
    }
    "c_partb_ampl" {
      Invoke-Job "g_retry_c" "regionA" "retry" "" "300" "retry_log.txt" `
        @("-X","utf8","-u","run_partb_ampl.py","--case","regionA","--alphas","0,0.25,0.5,0.75,1","--time","300")
    }
    "f_baseline3600" {
      Invoke-Job "g_retry_f" "regionA" "retry" "" "3600" "retry_log.txt" `
        @("-X","utf8","-u","run_baseline.py","--case","regionA","--time","3600")
    }
    default { "no retry recipe for $($row.job)" | Out-File -Append -Encoding utf8 "retry_log.txt" }
  }
}

# CHECK FAIL rows from benchmark.py: rerun once with seed + 10.
$bench = Join-Path $PSScriptRoot "results\bench_results.csv"
if (Test-Path $bench) {
  foreach ($r in (Import-Csv $bench | Where-Object { $_.check -eq "FAIL" })) {
    if ((Get-Date) -ge $deadline) { break }
    if (-not $r.seed) { continue }
    $ns = [int]$r.seed + 10
    "retry (CHECK FAIL, seed+10): $($r.tag) -> seed $ns" | Out-File -Append -Encoding utf8 "retry_log.txt"
    Invoke-Job "g_retry_checkfail" $r.region $r.method $ns $r.budget_s "retry_log.txt" `
      @("-X","utf8","-u","benchmark.py","--region",$r.region,"--method",$r.method,"--seconds",$r.budget_s,"--seed",$ns)
  }
}

# SEEDED RUN > 1% WORSE than the best of the same method/region: rerun with seed + 10.
if (Test-Path $bench) {
  $all = Import-Csv $bench | Where-Object { $_.check -eq "PASS" -and $_.seed }
  foreach ($grp in ($all | Group-Object region, method)) {
    $best = ($grp.Group | Measure-Object -Property final_cost -Minimum).Minimum
    foreach ($r in $grp.Group) {
      if ((Get-Date) -ge $deadline) { break }
      if ([double]$r.final_cost -gt $best * 1.01) {
        $ns = [int]$r.seed + 10
        "retry (>1% worse than $best): $($r.tag) -> seed $ns" | Out-File -Append -Encoding utf8 "retry_log.txt"
        Invoke-Job "g_retry_worse" $r.region $r.method $ns $r.budget_s "retry_log.txt" `
          @("-X","utf8","-u","benchmark.py","--region",$r.region,"--method",$r.method,"--seconds",$r.budget_s,"--seed",$ns)
      }
    }
  }
}

"=== overnight finished $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===" |
  Out-File -Append -Encoding utf8 (Join-Path $PSScriptRoot "overnight_master_log.txt")
"finished $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" |
  Out-File -Encoding utf8 (Join-Path $PSScriptRoot "OVERNIGHT_DONE.txt")
