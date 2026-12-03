const data = require('fs').readFileSync('D:\\MOHIT\\lpu-projects\\capstone\\paper\\narrowed_detector_study\\reproduction\\shared_cohort_162_181_results.json', 'utf8');
const parsed = JSON.parse(data);

const seeds = parsed.per_seed;
const policies = ['static', 'uncalibrated_hybrid', 'calibrated_hybrid', 'ewma', 'cusum', 'standalone_iforest'];

const seedData = {};
for (const p of policies) {
  seedData[p] = [];
}

// For each seed, extract TP, FP, FN, TN and compute metrics
for (const entry of seeds) {
  const seed = entry.seed;
  for (const p of policies) {
    const m = entry.metrics[p];
    const tp = m.tp;
    const fp = m.fp;
    const fn = m.fn;
    const tn = m.tn;
    const total = tp + fp + fn + tn;
    const accuracy = total > 0 ? (tp + tn) / total * 100 : 0;
    const precision = tp + fp > 0 ? tp / (tp + fp) * 100 : 0;
    const recall = tp + fn > 0 ? tp / (tp + fn) * 100 : 0;
    const f1 = (precision + recall > 0) ? 2 * precision * recall / (precision + recall) : 0;
    
    seedData[p].push({
      seed,
      tp, fp, fn, tn,
      accuracy, precision, recall, f1
    });
  }
}

// Compute means and SDs across 20 seeds for each policy
const results = {};
for (const p of policies) {
  const values = seedData[p].map(d => d.accuracy);
  const mean = values.reduce((a, b) => a + b, 0) / values.length;
  const sqDiffs = values.map(v => (v - mean) ** 2);
  const sampleSd = Math.sqrt(sqDiffs.reduce((a, b) => a + b, 0) / (values.length - 1));
  results[p] = {
    mean, sample_sd: sampleSd,
    min: Math.min(...values), max: Math.max(...values)
  };
}

// Also compute for precision, recall, f1
const metricResults = {};
for (const metric of ['precision', 'recall', 'f1']) {
  metricResults[metric] = {};
  for (const p of policies) {
    const values = seedData[p].map(d => d[metric]);
    const mean = values.reduce((a, b) => a + b, 0) / values.length;
    const sqDiffs = values.map(v => (v - mean) ** 2);
    const sampleSd = Math.sqrt(sqDiffs.reduce((a, b) => a + b, 0) / (values.length - 1));
    metricResults[metric][p] = {
      mean, sample_sd: sampleSd,
      min: Math.min(...values), max: Math.max(...values)
    };
  }
}

console.log('=== Accuracy means/SDs across 20 seeds ===');
console.log(JSON.stringify(results, null, 2));
console.log('');
console.log('=== Precision means/SDs across 20 seeds ===');
console.log(JSON.stringify(metricResults.precision, null, 2));
console.log('');
console.log('=== Recall means/SDs across 20 seeds ===');
console.log(JSON.stringify(metricResults.recall, null, 2));
console.log('');
console.log('=== F1 means/SDs across 20 seeds ===');
console.log(JSON.stringify(metricResults.f1, null, 2));

// Also print per-seed summary for verification
console.log('');
console.log('=== Per-seed accuracy for static ===');
for (const d of seedData.static) {
  console.log(`Seed ${d.seed}: accuracy=${d.accuracy.to(4)}%`);
}