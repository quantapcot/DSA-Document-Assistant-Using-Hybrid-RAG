# Raw Training Corpus (Archived Externally)

To keep the active Git working tree slim (~76.6 MB saved) while preserving full research reproducibility, the 54 raw PDF/DOCX source files originally stored here have been archived with SHA-256 verification (`0` mismatches).

- **Immutable Git Source Commit:** `c804e0376ee8c0e57ed613f861439b25955344fd`
- **Local Verified Archive:** `D:\Intelligent-Document-Workspace\archive\dataset_raw\dataset_raw\`
- **Runtime / Offline Regression Impact:** None (`data/corpus/dataset_clean/chunks_all.jsonl` and `data/corpus/system_dsa_v1/` remain tracked in-repo).

## Restore Instructions

```powershell
# Option 1: Restore directly from immutable Git history
git checkout c804e0376ee8c0e57ed613f861439b25955344fd -- data/corpus/dataset_raw

# Option 2: Copy from local verified archive
Copy-Item -Recurse "D:\Intelligent-Document-Workspace\archive\dataset_raw\dataset_raw\*" "data\corpus\dataset_raw\"
```
