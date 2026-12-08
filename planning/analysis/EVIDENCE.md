# Frozen stress evidence bundle

The local archive `outputs/evidence/cs329z-stress-v2-v3.tar.gz` contains the 2,880 v2 and 1,984 v3 traces, manifests, progress totals, frozen score tables, and v3 audit. It has 4,906 evidence files and a `SHA256SUMS` manifest. The archive SHA-256 is `e9b22c63a22d5563637fb6f1eb944469f9b3319d9f6cab5c82b29f2a9025b24d`. All member digests were verified after packaging. The archive is a separate local release asset. The repo contains the analysis and build script. The archive builder uses an explicit file list that excludes credentials, budget databases, and runner logs.

```sh
bundle=outputs/evidence/cs329z-stress-v2-v3.tar.gz
shasum -a 256 "$bundle"
scratch=$(mktemp -d)
tar -xzf "$bundle" -C "$scratch"
(cd "$scratch" && shasum -a 256 -c SHA256SUMS)
MPLCONFIGDIR=/tmp/cs329z-matplotlib python3 -m scripts.analyze_stress_batch \
  --runs "$scratch/outputs/stress_batch_v2" --out "$scratch/rebuilt-v2"
MPLCONFIGDIR=/tmp/cs329z-matplotlib python3 -m scripts.analyze_stress_batch \
  --runs "$scratch/outputs/stress_batch_v3" --out "$scratch/rebuilt-v3"
```

Check that the scorer and analysis scripts match `b37d93f`. The retail and ToolSandbox revisions are in the packaged manifests. The original reviewer labels and frozen outcomes are preserved. The v3 F1 sensitivity analysis is separately labeled. The keyless package self-test uses six bundled examples and does not require this archive. [The scoring code](../../scripts/stress_scoring.py) · [Archive builder](../../scripts/bundle_stress_evidence.py) · [Install and self-test](../../README.md#install-and-run-the-no-key-self-test)
