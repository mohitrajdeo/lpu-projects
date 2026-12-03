$data = Get-Content -Path "D:\MOHIT\lpu-projects\capstone\paper\narrowed_detector_study\reproduction\shared_cohort_162_181_results.json" -Raw | ConvertFrom-Json

$policies = @('static','uncalibrated_hybrid','calibrated_hybrid','ewma','cusum','standalone_iforest')

Write-Host "Per-seed metrics summary:"
Write-Host "=" * 80

foreach ($seedEntry in $data.per_seed) {
  $seed = $seedEntry.seed
  Write-Host "Seed $seed:"
  foreach ($p in $policies) {
    $m = $seedEntry.metrics[$p]
    $tp = $m.tp; $fp = $m.fp; $fn = $m.fn; $tn = $m.tn
    $total = $tp + $fp + $fn + $tn
    $accuracy = if ($total -gt 0) { ($tp + $tn) / $total * 100 } else { 0 }
    $precision = if ($tp + $fp -gt 0) { $tp / ($tp + $fp) * 100 } else { 0 }
    $recall = if ($tp + $fn -gt 0) { $tp / ($tp + $fn) * 100 } else { 0 }
    $f1 = if ($precision + $recall -gt 0) { 2 * $precision * $recall / ($precision + $recall) } else { 0 }
    $accStr = $accuracy.ToString('0.00')
    $precStr = $precision.ToString('0.00')
    $recStr = $recall.ToString('0.00')
    $f1Str = $f1.ToString('0.00')
    Write-Host "  $p: tp=$tp fp=$fp fn=$fn tn=$tn acc=$accStr% prec=$precStr% rec=$recStr% F1=$f1Str%"
  }
}