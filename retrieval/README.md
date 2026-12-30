# retrieval

Search over the project's own docs, so an agent can look up what a field or a rule means instead of guessing. 33 passages from 7 files, no embeddings service, no vector database.

`search.py` has BM25, latent vectors from an SVD and a fusion of both. When less than 30% of the question (weighted by how rare its words are) shows up in the best passages, it returns nothing and says so.

## Grading

46 questions in `questions.json`: 34 with the passages that answer them, 12 the docs can't answer. The cutoff was picked on half of them, the numbers below come from the other half (17 answerable, 6 not).

| method | right passage first | in the top 3 |
| --- | ---: | ---: |
| BM25 | 76% | 100% |
| latent vectors | 82% | 94% |
| fused | 76% | 100% |

| BM25, top 3 | answerable | no answer in the docs |
| --- | ---: | ---: |
| always returns something | 17/17 | 0/6 |
| with the cutoff | 17/17 | 5/6 |

Without a cutoff, search hands over three passages for any question, even about mortgage rates. The one that still slips through asks about fine-tuning a language model: the words appear in the docs, the answer doesn't.

The sample is small, and the questions were written by someone who knows the docs. On a larger or messier collection the simple method won't look this good.

```bash
python chunks.py       # rebuild passages.json from the repos next to this one
python evaluate.py
python -m unittest discover -s tests
```
