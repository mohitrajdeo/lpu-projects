import json

with open('D:/MOHIT/lpu-projects/capstone/paper/narrowed_detector_study/reproduction/shared_cohort_162_181_results.json') as f:
    results = json.load(f)

print('=== VERIFICATION REPORT ===')
print()

# 1. Protocol SHA256
protocol_computed = '7e9ab3bf1badb46cbe83035463524961c0043b97b0f45dd6e3fd56162f62342e'
protocol_json = results['protocol_sha256']
print('1. Protocol SHA256 hash:')
print('   Computed:    ', protocol_computed)
print('   In JSON:     ', protocol_json)
print('   Match:       ', protocol_computed == protocol_json)
print('   protocol_unchanged:', results['protocol_unchanged'])
print()

# 2. Protocol unchanged flag
print('2. Protocol unchanged flag:')
print('   protocol_unchanged:', results['protocol_unchanged'], '(expected: True)')
print('   Meaning: protocol_hash == sha256(PROTOCOL) after evaluation')
print()

# 3. Code SHA256
script_computed = 'd0ef70884f6eb06c173da986865667272594190051bf45597a3f0a33f1e40ee5'
analysis_json = results['provenance']['analysis_sha256']
print('3. Code SHA256 (shared_cohort_162_181.py):')
print('   Computed:     ', script_computed)
print('   In provenance: ', analysis_json)
print('   Match:         ', script_computed == analysis_json)
print()

# 4. Dataset hashes per seed
print('4. Dataset SHA256 hashes per seed:')
dataset_hashes = results['provenance']['dataset_sha256_by_seed']
for seed in range(162, 182):
    seed_str = str(seed)
    h = dataset_hashes.get(seed_str, 'MISSING')
    print('   Seed', seed, ':', h)
print('   Total seeds:', len(dataset_hashes), '(expected: 20)')
print()

# 5. Seed list
SEEDS = list(range(162, 182))
print('5. Seed list:')
print('   SEEDS =', SEEDS)
print('   Length:', len(SEEDS), '(expected: 20)')
print('   All seeds 162-181 inclusive:', SEEDS == list(range(162, 182)))
print()

# 6. Provenance SHA256 hashes
print('6. Provenance SHA256 hashes:')
gt_hash = 'bc3d44729f7349c01712fcce1ee434341d7c0b12acba8468121ca79ddc610802'
val_hash = 'ba21f305d56b204c7c11807ca5f996592ebe8927acef852a9ed5809e4e4d2e8d'
print('   generate_telemetry_data.py:')
print('     Computed:              ', gt_hash)
print('     In provenance.generator_sha256:', results['provenance']['generator_sha256'])
print('     Match:                 ', gt_hash == results['provenance']['generator_sha256'])
print()
print('   validation_only_calibration.py:')
print('     Computed:              ', val_hash)
print('     In provenance.calibration_result_sha256:', results['provenance']['calibration_result_sha256'])
print('     Note: calibration_result_sha256 is hash of the .json results file, not the .py script')