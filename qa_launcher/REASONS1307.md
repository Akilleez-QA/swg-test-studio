Apply reasons1307.patch to isolated future staging with an operator/ copy
of the P13 Studio source and a draft1040/ sibling containing the Smuggler
exchange. Preserve the existing signed operation, consumption and time checks.
The additional setup_stop projection is for a consumed and matched hold
only. The Medic receipt does not identify its internal server phase, so
that field stays unknown. Smuggler reports only the allowlisted setup
reason on the authenticated setup response. Neither result licenses a hit.
Run test_reasons1307 and test_smuggler_operator1041 with the two staged
modules and original synthetic fixtures on the Python module path.
