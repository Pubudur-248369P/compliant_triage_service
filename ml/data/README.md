# Data

`raw/train.csv` and `raw/test.csv` are the unmodified **Banking77** files from
[PolyAI-LDN/task-specific-datasets](https://github.com/PolyAI-LDN/task-specific-datasets/tree/master/banking_data),
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Citation: Casanueva et al. (2020), *Efficient Intent Detection with Dual Sentence Encoders*, arXiv:2003.04807.

Change made in this project: `ml/src/prepare.py` maps the 77 original intents to six bank teams.
That mapping is a project assumption, not part of the original dataset.

These are short online-banking queries, not full complaint letters. All personal details used in
tests and demos (`events/`, `tests/`) are fabricated and are not in this dataset.
