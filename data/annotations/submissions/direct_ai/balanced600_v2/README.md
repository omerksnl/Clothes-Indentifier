# V2 direct visual decision records

Current labels: `data/annotations/current/balanced600_v2/`.
The superseded API run is archived under `submissions/openai/balanced600_batch_v2/`.

top_labels.txt records 400 upper-garment observations; bottom_labels.txt records
200 lower-garment observations, including exclusions. Indices refer to the
original 600 task_snapshot.json. Code dictionaries are defined in build.py.
Each line records feature codes, feature/garment rectangles, and color points.
Optional NK/SL/HD/PT/DC boxes are feature-specific; GT overrides the candidate
type. EXCLUDE records ambiguous targets. Fit/composition remain source-derived.

build.py exports these decisions and samples RGB locally. No model API is called.
Budget targets: 30 seconds first pass plus at most 20 seconds extra. Per-photo
elapsed times were not measured. Unverified derived regions are proposals only,
omitted from annotations. Do not automatically apply them to training labels.
All exported labels remain AI-origin needs_review, not human-verified gold data.
