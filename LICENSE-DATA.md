# Licensing of data, results, and model weights

- **Source code** (scripts and tools in this repository): MIT License, see `LICENSE`.
- **Data, results, annotations, and documentation created by the authors** (training-data records, archived generations and verdicts, analysis reports, review protocol and labels): [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
- **LoRA adapter weights** (archived on Zenodo, DOI 10.5281/zenodo.25087236): CC BY 4.0. They are adapters for Qwen/Qwen2.5-Coder-7B-Instruct, which is distributed under the Apache License 2.0; use of the base model is governed by its own license.

## Third-party material

Third-party material keeps its original license:

| Material in this repository | Origin | License |
|---|---|---|
| CPT corpus records derived from Cangjie runtime, compiler, and stdx sources | Cangjie project | Apache-2.0 with Runtime Library Exception |
| CPT corpus records derived from Cangjie documentation and CangjieCorpus | Cangjie documentation, CangjieCorpus | CC BY 4.0 |
| HumanEval-Cangjie and ClassEval-Cangjie benchmark files (`results/benchmark/`) | CangjieBench | MIT |

Upstream CangjieBench generations are not redistributed; only derived statistics and task IDs are stored (see `REPRODUCE.md`).
