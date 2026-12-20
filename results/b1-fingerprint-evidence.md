# B1 fingerprint evidence — pre-acceptance
Diagnostic run 50606299690, job 156152262100, commit c37155b0ae54e27a2b57311aed05ff660440be65: memory quality gate 1 passed in 3.97s. Legacy in-memory stores still lack learner_events.
2024_P1_Q2.1.1 ledger exact_pool_file: 2024_2.1.1_pool.json.
| Representation | SHA256 |
|---|---|
| Ledger | b1039c464d54b3340d1717d86bdf451ea0eee4d21e184f4c351517434e16fd2d |
| LF | c9b9eb95e3af41e13a5c8daab282b420014b340419015cbc9b3f4904f370a88f |
| CRLF | b1039c464d54b3340d1717d86bdf451ea0eee4d21e184f4c351517434e16fd2d |
CRLF matches ledger exactly; diagnostic pool count zero under LF. Historical inconsistency; approval machine unknown. Uniform LF reapproval requires separate governance.
Verified .gitattributes at 57a537569d40bb01e8c4f4afdc7e891a95795c3d:
```gitattributes
* text=auto
**/*_pool.json text eol=lf
# Preserve the existing CRLF-bound approved fingerprint.
data/processed/tutor/variant_pools/2024_2.1.1_pool.json text eol=crlf
```
No approved hash changed. Focused run 50606585963 completed success. Full acceptance requires original suite 1097 pass, 4 fail (06/07/09/10), 26 xfail, zero new failures, plus one new passing initialization test (1098 total passes), 1166 identical protected outputs. Exceeds earlier partial criterion by one original failure. Audit pending; no merge or acceptance.
