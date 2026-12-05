name: build
on: [push, workflow_dispatch]
jobs:
  build:
    strategy:
      matrix:
        os: [windows-latest, macos-latest, ubuntu-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install -r requirements-dev.txt
      - run: python -m unittest discover -s tests
      - run: python build.py
      - uses: actions/upload-artifact@v4
        with: { name: "Cairn-${{ matrix.os }}", path: dist/ }
