# Synthetic skill evaluation v1.0.0

All 36 records are artificial, manually labeled canonical skill ID sets.
No real CVs or dataset rows are included.

Development: 20 examples used for regression and rule design.
Held-out: 16 frozen stress examples evaluated separately after the implementation
tests passed. The same implementer authored both sets; this is not blind,
independent or real-world generalization evidence.

Frozen suite SHA-256:
007d981ebc54d914f264cf04f16ce22f28700d4ac17b61212f9c02c1a7e1de4f

Do not change labels to match predictions. Version new or independently reviewed
examples separately. The CLI exports only aggregate metrics, case IDs and
canonical skill IDs, never record text.
