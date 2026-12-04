# Server Machine Dataset (SMD)

The SMD data are not redistributed in this repository. Obtain them from the official [NetManAIOps/OmniAnomaly repository](https://github.com/NetManAIOps/OmniAnomaly), pinned to commit `7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4`, and use its `ServerMachineDataset` directory. The source includes train, test, point-label, and interpretation-label folders; this study uses only train/test/test-label files and does not use interpretation labels.

The source subdirectory contains an MIT license; see the adjacent `LICENSE`. The evaluation script verifies the repository revision, protocol hash, file hashes, dimensions, and aggregate row counts. It does not reproduce the OmniAnomaly paper's test-set best-F1 threshold selection.

To reproduce the fixed-baseline experiment after obtaining the dataset:

```powershell
python reproduction/smd_multivariate_external_eval.py --data-root <OmniAnomaly-repo>/ServerMachineDataset
```

See `reproduction/smd_multivariate_external_eval_PROTOCOL.md` for the frozen fitting, threshold, and metric rules.
