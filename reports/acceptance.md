# FixProof · Live CLI acceptance

2026-12-12T12:09:45+00:00

Four real queries using public APIs and uv. The third deliberately shortens the resolver deadline.

## 1 · PR to first stable release

### FixProof · requests==2.34.0

Commit `ef439eb779c1` · Release `v2.34.0`  
Requires-Python `>=3.10`  
[PyPI](https://pypi.org/pypi/requests/2.34.0/json) · [PR](https://github.com/psf/requests/pull/7328) · [Releases](https://github.com/psf/requests/releases) · [Ancestry](https://github.com/psf/requests/compare/ef439eb779c1eba7cbdeeeb302b11e1e061b4b7d...v2.34.0) · [Tag](https://github.com/psf/requests/releases/tag/v2.34.0)

| Python 3.9 | Python 3.11 |
| --- | --- |
| **PYTHON_INCOMPATIBLE** | **SOLVED** |
| Requires-Python >=3.10 excludes 3.9. | uv resolved the pinned target and constraints. |
| Use a supported interpreter (>=3.10) and repeat the check. | Keep these constraints. Test the project before shipping. |
| — | `certifi==2026.11.20`, `charset-normalizer==3.5.3`, `idna==3.22`, `requests==2.34.0`, `urllib3==2.8.0` |

Windows AMD64 · 4110 ms · Resolution only. No installation or runtime test.

Stable GitHub releases by publication time. Ancestry cannot rule out a cherry-pick, backport or later revert.
Tag and PyPI version matched. Artifact provenance has not been independently audited.

**Recheck · PowerShell**
```powershell
@('requests==2.34.0') | uv pip compile --no-config --no-python-downloads --no-build --no-sources --index-url https://pypi.org/simple --no-header --no-annotate --python-version 3.9 -
@('requests==2.34.0') | uv pip compile --no-config --no-python-downloads --no-build --no-sources --index-url https://pypi.org/simple --no-header --no-annotate --python-version 3.11 -
```


## 2 · Same session · add urllib3<1.20

### FixProof · requests==2.34.0

Commit `ef439eb779c1` · Release `v2.34.0`  
Requires-Python `>=3.10`  
Constraints `urllib3<1.20`  
[PyPI](https://pypi.org/pypi/requests/2.34.0/json) · [PR](https://github.com/psf/requests/pull/7328) · [Releases](https://github.com/psf/requests/releases) · [Ancestry](https://github.com/psf/requests/compare/ef439eb779c1eba7cbdeeeb302b11e1e061b4b7d...v2.34.0) · [Tag](https://github.com/psf/requests/releases/tag/v2.34.0)

| Python 3.9 | Python 3.11 |
| --- | --- |
| **PYTHON_INCOMPATIBLE** | **CONFLICT** |
| Requires-Python >=3.10 excludes 3.9. | urllib3<1.20 conflicts with urllib3<3,>=1.26. |
| Use a supported interpreter (>=3.10) and repeat the check. | Replace urllib3<1.20 with urllib3<1.27. Recheck passed for this change only. |

Windows AMD64 · 156 ms · Resolution only. No installation or runtime test.

Stable GitHub releases by publication time. Ancestry cannot rule out a cherry-pick, backport or later revert.
Tag and PyPI version matched. Artifact provenance has not been independently audited.
Public metadata reused for at most 120 seconds. Resolver rerun.

**Recheck · PowerShell**
```powershell
@('requests==2.34.0', 'urllib3<1.20') | uv pip compile --no-config --no-python-downloads --no-build --no-sources --index-url https://pypi.org/simple --no-header --no-annotate --python-version 3.9 -
@('requests==2.34.0', 'urllib3<1.20') | uv pip compile --no-config --no-python-downloads --no-build --no-sources --index-url https://pypi.org/simple --no-header --no-annotate --python-version 3.11 -
# Alternative verified separately
@('requests==2.34.0', 'urllib3<1.27') | uv pip compile --no-config --no-python-downloads --no-build --no-sources --index-url https://pypi.org/simple --no-header --no-annotate --python-version 3.11 -
```


## 3 · Forced 2 ms solver deadline · real PyPI metadata

### FixProof · requests==2.34.0

Requires-Python `>=3.10`  
[PyPI](https://pypi.org/pypi/requests/2.34.0/json)

| Python 3.11 |
| --- |
| **VERSION_ONLY_NOT_SOLVED** |
| Resolver deadline reached. |
| Retry the command locally. No result inferred. |

Windows AMD64 · 7546 ms · Resolution only. No installation or runtime test.

Target = newest non-yanked stable version within the requested range. No automatic downgrade.

**Recheck · PowerShell**
```powershell
@('requests==2.34.0') | uv pip compile --no-config --no-python-downloads --no-build --no-sources --index-url https://pypi.org/simple --no-header --no-annotate --python-version 3.11 -
```


## 4 · Direct requirements · urllib3<2

### FixProof · requests==2.34.0

Requires-Python `>=3.10`  
Constraints `urllib3<2`  
[PyPI](https://pypi.org/pypi/requests/2.34.0/json)

| Python 3.11 |
| --- |
| **SOLVED** |
| uv resolved the pinned target and constraints. |
| Keep these constraints. Test the project before shipping. |
| `certifi==2026.11.20`, `charset-normalizer==3.5.3`, `idna==3.22`, `requests==2.34.0`, `urllib3==1.26.20` |

Windows AMD64 · 6469 ms · Resolution only. No installation or runtime test.

Target = newest non-yanked stable version within the requested range. No automatic downgrade.

**Recheck · PowerShell**
```powershell
@('requests==2.34.0', 'urllib3<2') | uv pip compile --no-config --no-python-downloads --no-build --no-sources --index-url https://pypi.org/simple --no-header --no-annotate --python-version 3.11 -
```
