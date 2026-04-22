# Publishing (PyPI)

## 1) Preflight

```bash
uv run pytest
uv build
```

Verify artifacts:

```bash
ls dist/
# zolks-0.3.0.tar.gz
# zolks-0.3.0-py3-none-any.whl
```

## 2) TestPyPI (recommended)

```bash
read -s ZOLKS_TESTPYPI_TOKEN
uv publish \
  --publish-url https://test.pypi.org/legacy/ \
  --check-url https://test.pypi.org/simple/ \
  --token "$ZOLKS_TESTPYPI_TOKEN"
```

Smoke install:

```bash
python -m venv /tmp/zolks-test
source /tmp/zolks-test/bin/activate
pip install -i https://test.pypi.org/simple/ "zolks[proxy]==0.3.0"
python -c "import zolks; print(zolks.__version__)"
```

## 3) Publish to PyPI

```bash
read -s ZOLKS_PYPI_TOKEN
uv publish --token "$ZOLKS_PYPI_TOKEN"
```

## 4) Verify public install

```bash
pip install -U "zolks[proxy]==0.3.0" anthropic
python -c "import zolks; print(zolks.__version__)"
```

## 5) Post-publish

- Tag release in Git (`v0.3.0`)
- Create GitHub release notes from milestone commits.
