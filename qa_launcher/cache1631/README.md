# Imperial retirement comparison

Load the read-only comparator in a compatible Studio supervisor with
`from qa_launcher.cache1631.retirement import bind`. Supply trusted release constants
`attempt`, `report_sha`, `parent_expected` and existing supervisor modules
`cache1505`, `cache825` and the canonical board `fingerprint` function as keywords.
Obtain these independently of the submitted evidence. The returned callable takes
the authenticated retired v50 row, separate authenticated W7 v44 row as
`parent44`, the original base result as `identity44`, unchanged `report_bytes`,
authenticated actor ledger as `actors` and `original_root`. The result is a history
digest only. This comparison cannot admit a successor or establish a live session.
