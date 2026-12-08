# Contributing

- Run the tests before pushing: `python3 -m unittest discover -s tests`.
- Keep the adapter contract stable: local and API models return the same shape.
- Never commit audio, patient data, provider keys or results containing either.
  API keys are referenced by environment variable name only.
- New datasets must be deidentified or openly licensed; update
  `dataset/manifest.yaml` and state the license in the pull request.
- Metrics changes need a test with a hand-computed expected value.
