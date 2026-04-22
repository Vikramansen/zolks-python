# Publishing (PyPI)

## 1) Preflight

```bash
uv run pytest
uv build
```

Verify artifacts:

```bash
ls dist/
# zolks-0.1.0.tar.gz
# zolks-0.1.0-py3-none-any.whl
```

## 2) TestPyPI (recommended)

```bash
uv publish --index testpypi --token pypi-TESTPYPI_TOKEN
```

Smoke install:

```bash
python -m venv /tmp/zolks-test
source /tmp/zolks-test/bin/activate
pip install -i https://test.pypi.org/simple/ zolks
python -c "import zolks; print(zolks.__version__)"
```

## 3) Publish to PyPI

```bash
uv publish --token pypi-YOUR_TOKEN
```

## 4) Verify public install

```bash
pip install -U zolks anthropic
python -c "import zolks; print(zolks.__version__)"
```

## 5) Post-publish

- Tag release in Git (`v0.1.0`)
- Create GitHub release notes from milestone commits.
