# Sidecar artifact comparison

Part of [Mlogent #56](https://github.com/IliaryLS/Mlogent/issues/56). MAI baseline is `e5434758ffe05a4cf316370705697f08886a43b7`. Candidate runtime source is Mlogent `28e85027b639d4ec5f689521d6389bce012ebbe3`. The candidate was built in the audit worktree, whose changes from the pin were documentation only. MAI package inputs for that candidate came from the extracted local mod copy. For installer and release validation, use the existing pinned MAI installer.

Run `python -X utf8 tools/package.py` in each checkout with Python 3.11 and PyInstaller 6.22.3 on Windows. The Mlogent legacy packager needs the unpacked mod as an explicit fixture adjacent to its worktree. Produce the rule comparison with `python -X utf8 <mlogent>/tools/rules_export.py --out <candidate-rules.js>`.

```text
python -X utf8 tests/sidecar_contract/compare.py <mai-logicd.exe> <mlogent-logicd.exe> MlogAuxiliary/scripts/rules.generated.js <candidate-rules.js>
```

| Check | Windows observation |
| --- | --- |
| Existing and candidate package build | Both produced full and import ZIPs. Baseline EXE SHA-256 a43e7e03e7142655a30881dae05f6e9aa98bc0125e84492c93cd928cf3f638e2. Candidate EXE SHA-256 72f5f5cd4c5803c98ff609c52a4b70ec5907cfbfd572d58ea54c644afcf638e2. |
| Frozen runtime HTTP | Protocol 1, version 0.24.1, sampled health/capabilities/analyze keys and invalid-jump finding IDs matched. Frozen analysis, template-queue paths and startup exercised their runtime imports. Full dynamic import and endpoint coverage remains open. |
| Restart and rollback | Completed jobs created by each runtime were read by the other in a single disposable state directory. Both read the same pre-existing chat fixture. Chat writes, interrupted jobs, migrations and in-game launcher behavior remain open. Processes exited normally under the idle-exit option. |
| Rules | Same generated text after LF normalization. Byte hashes differ. |
| CLI plan | **Mismatch**, comparison exits 1. The Mlogent signature format changes `code`, `sig` and `bytes_len`. Validate reader/editor/writeback compatibility before replacement. |

Keep MAI's existing sidecar and installer. A future proposal should consume a locally verified, platform-specific sidecar bundle pinned by Mlogent revision, archive SHA-256 and rule-table SHA-256. Include HTTP protocol, sidecar version, supported mod versions and state format in machine-readable metadata. Check MAI's equality-based health handshake and previous-signature compatibility before switching. Preserve a paired previous artifact and disposable upgrade/rollback fixture. No download endpoint or release publication is required for this comparison.
