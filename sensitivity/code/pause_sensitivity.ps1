# Stops the sensitivity queue wherever it is.
#
# Finished jobs keep their OK row in results/run_status.csv and every finished
# k of an S3 scan keeps its checkpoint file, so run_sensitivity_queue.ps1 picks
# up from here rather than from the beginning.

$runners = Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
  Where-Object { $_.CommandLine -like '*run_sensitivity*' }
$workers = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -like '*s1_quota*' -or
                 $_.CommandLine -like '*s2_fragility*' -or
                 $_.CommandLine -like '*s3_visibility*' -or
                 $_.CommandLine -like '*figures_sens*' }

if (-not $runners -and -not $workers) { "nothing to stop"; exit 0 }

foreach ($p in $runners) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
foreach ($p in $workers) {
  "stopping: " + ($p.CommandLine -replace '.*python\.exe"?\s*', '')
  Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Milliseconds 800

$left = @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -like '*s1_quota*' -or
                 $_.CommandLine -like '*s2_fragility*' -or
                 $_.CommandLine -like '*s3_visibility*' -or
                 $_.CommandLine -like '*figures_sens*' })
if ($left.Count) { "WARNING: still running: " + $left.Count } else { "sensitivity queue paused" }
