# Contributing

Corrections, counterexamples, and lessons from your own work are all welcome. "We tried this and it failed because..." is as useful as code.

## What fits

- Fixes to anything wrong, unclear, or overstated
- Failure cases for the example, with a test or an evaluation case
- Improvements to a template that you have used on real work
- Design trade-offs we missed, with the cost of each option

## What does not fit

- Tutorials for one product
- New dependencies in the example. It runs on the Python standard library on purpose
- Claims without a source or an example
- Anything from inside a company: names, data, prompts, screenshots, configuration

For anything larger than a small fix, open an issue first.

## Set up and check

You need Python 3.11 or later. There is nothing to install.

```bash
cd examples/p101
python -m unittest discover -s tests
python evaluate.py
cd ../..
python scripts/check_docs.py
```

## Conventions

- **Honesty first.** Do not describe something as implemented unless it runs here. Mark the rest as a reference design or a proposal.
- **English is the source.** Korean documents (`*.ko.md`, `templates/ko/`) follow its structure and meaning, and some examples are adapted. If you do not write Korean, update the English file and say so in the pull request.
- **One term per idea.** Use the layer names in [docs/architecture.md](docs/architecture.md) and the status values in the [tool result contract](templates/tool-result.md).
- **Code:** type hints, a docstring on public functions and classes, and a test for each behavior. A security control needs a test showing that it *refuses*.
- **Data is fictional.** Dates in the example are set in 2031 so nobody mistakes them for real records.

## Security

The example is for learning, not production. If you find a way around one of its controls, open an issue: it exposes no real system. Never post a vulnerability in a real company's system here.
