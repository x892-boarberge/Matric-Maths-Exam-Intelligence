# Ten-variant release selection (owner decision)
Owner confirmed: exactly ten best variants per question; original generation of thirty was not authorization to release thirty.

## Selection method
Candidates must have exact source/item identity, successful full standard and alternative methods, correct final response, documented misconception positive examples, and zero audit failures. Linked question families share exact variant_set_id selections. Across eligible candidates, maximize distinct misconception evidence and max-min normalized numerical parameter separation, using stable IDs for deterministic ties. This is a reproducible diversity proxy; not a claim that learning difficulty has been independently validated.
The original 30-item source bytes remain unchanged until signed activation. Excluded IDs will not be present in the staged ten-item payload. This avoids invalidating existing authorized content and provides Git recovery.
 
## Evidence
- 98 staged pools, 980 distinct item slots, 6,040 behavioural scenarios, 0 failures.
- 1,140 positive misconception scenarios all detected, registered and linked to instructional objectives.
- 980 full standard methods and 980 full alternative methods, 980 correct final responses, 1,960 unsupported inputs with no false diagnosis.
- All eight former hash mismatches included. Q7.2 has ten items already and preserves its exact bytes where selection order matches; legitimate official routes are unchanged.
- Q2.2.1/2.2.2 content blocks remain; Q7.3.2 source memo intermediate interpretation still requires approval. Other 65 candidate pools have insufficient evidence and cannot be activated.
- 96 staged pool hashes differ from their current snapshots; activating a staged replacement requires fresh content authorization. No existing signature or release ledger is altered.
- Manifest and per-pool exact re-audit summary are committed adjacent to this note. To regenerate the staged files from audited source:
  ```
  python -m scripts.audit_delivery_readiness --output inventory.json
  python -m scripts.audit_variant_misconceptions --inventory inventory.json --scope all --output audit.json
  python -m scripts.stage_ten_variant_selections --audit audit.json --manifest selection.json --staging release-candidates
  ```
- Existing trusted reviewer and owner-approver identities, public keys, protected official source hashes, and signed evidence have not been supplied. Do not fabricate or bypass those controls. No pool activation or master merge is performed by this work.

To materialize the already audited exact ten-item files without rerunning the ranking (verifies each source and candidate hash):
```
python -m scripts.stage_ten_variant_selections --from-manifest reports/critical-remediation/ten_variant_selection_manifest.json --staging release-candidates
```
All 98 candidate files were recreated locally with exact expected SHA-256. The command refuses to write to the operational pool directory.
