# gis_mcp.store

The **store** package is the persistence layer of gisMcp — a pluggable storage abstraction exposing one file interface over local disk or Google Cloud Storage, plus HTTP endpoints for serving files in server mode.

## Introduction

`gis_mcp.store` removes the question *"where does this file go?"* from every other module. Tool outputs, downloaded datasets, uploaded blobs, and map HTML all flow through a single `StorageAdapter` that is chosen once at startup. The rest of the codebase never constructs backends or branches on provider; it calls generic methods (`write_bytes`, `read_bytes`, `list_dir`, `resolve_local_path`) and works identically against a local folder or a GCS bucket. The package also owns storage **configuration** (env vars, CLI flags, JSON), the **factory** that builds adapters, and the **HTTP routes** (`/storage/upload`, `/storage/download`, `/storage/list`) that expose the store over the network in HTTP/SSE transport mode.

## Installation / Dependencies

The core `store` needs nothing beyond the core install; GCS adds one optional package:

```bash
uv pip install "gismcp[gcp]"
```

| File | Classes / functions | Extra needed |
| --- | --- | --- |
| `base.py` | `StorageAdapter`, `StorageEntry` | — |
| `local.py` | `LocalStorageAdapter` | — |
| `gcp.py` | `GCPStorageAdapter` | `gcp` (`google-cloud-storage`) |
| `factory.py` | `create_storage_adapter` | — |
| `config.py` | `initialize_storage`, `get_storage_adapter`, `get_storage_path`, `resolve_path`, `parse_storage_config_arg`, `get_default_storage_path` | — |
| `endpoints.py` | `upload_file`, `download_file`, `list_files` | — (starlette via fastmcp) |

`google-cloud-storage` is imported lazily inside `GCPStorageAdapter.__init__`, so the server can ship without the cloud SDK installed.

## Core Classes & Functions

### `base.py`

- **`class StorageEntry`** — dataclass; `name: str`, `path: str`, `type: str` (`"file"`/`"directory"`), `size: Optional[int]`, `modified: Optional[float]`. Returned by `list_dir`.
- **`class StorageAdapter(ABC)`** — abstract contract with `provider: str = "base"` and these methods:
  - `write_bytes(path: str, data: bytes) -> str` — write bytes, return the logical stored path.
  - `read_bytes(path: str) -> bytes` — read; raises `FileNotFoundError` when missing.
  - `exists(path: str = "") -> bool`, `is_file(path: str) -> bool`, `is_dir(path: str = "") -> bool` — path predicates.
  - `list_dir(path: str = "") -> List[StorageEntry]` — immediate children, directories first.
  - `ensure_dir(path: str) -> None` — create directory (and parents).
  - `get_local_root() -> Path` — local filesystem root for GIS libraries that need real paths.
  - `describe() -> str` — `"{provider}:{root}"` summary.

### `local.py`

- **`class LocalStorageAdapter(root: Optional[Path] = None)`** — `provider = "local"`. Default root `~/.gis_mcp/data`, created on first use. All paths are resolved against the root with `_resolve()` (strips leading `/`, normalizes `\` → `/`).

### `gcp.py`

- **`class GCPStorageAdapter(bucket: str, prefix: str = "", credentials: Optional[Union[str, Path]] = None, project: Optional[str] = None, local_cache: Optional[Path] = None, client=None)`** — `provider = "gcp"`.
  - `bucket` (`str`, required): GCS bucket name.
  - `prefix` (`str`, default `""`): namespacing prefix for all blobs.
  - `credentials` (`str | Path`, default `None`): service-account key file; falls back to `GOOGLE_APPLICATION_CREDENTIALS`, then ADC.
  - `project`: GCP project id.
  - `local_cache` (`Path`, default `~/.gis_mcp/gcp_cache/<bucket>/`): mirror directory so GIS libraries can read real paths.
  - `client`: injectable pre-built client (testing).
  - Writes upload to the bucket *and* mirror to the local cache; `list_dir` simulates directories via `delimiter="/"`.

### `factory.py`

- **`create_storage_adapter(config: Union[str, Dict[str, Any], Path, None] = None) -> StorageAdapter`** — normalize config and dispatch:
  - `None` → default local.
  - `"/some/path"` → local at that path (backward-compatible).
  - `{"provider": "local", "path": "..."}` → local.
  - `{"provider": "gcp", "bucket": "...", "prefix": "...", "credentials": "...", "project": "..."}` → GCP.
  - Anything else raises `ValueError` (`Unsupported storage provider: ...`) or `TypeError` (non-dict config).

### `config.py` — module-level global state (adapter + path)

- **`get_default_storage_path() -> Path`** — `~/.gis_mcp/data`.
- **`initialize_storage(storage_config: Optional[Union[str, Dict[str, Any]]] = None) -> Path`** — resolves config (argument → env → defaults), builds the adapter via the factory, caches globals, returns the local root.
- **`get_storage_adapter() -> StorageAdapter`** — lazily initializes default local storage on first call.
- **`get_storage_path() -> Path`** — the local root (or cloud cache root).
- **`resolve_path(file_path: str, relative_to_storage: bool = True) -> Path`** — absolute paths pass through; relative paths join the storage root (used by `ops`, `maps`, `data`, `saver`).
- **`parse_storage_config_arg(value: Optional[str])`** — CLI helper; accepts a JSON object string or a path to a JSON file.

### `endpoints.py` — HTTP routes (`@gis_mcp.custom_route`, server mode only)

- **`upload_file(request)`** — `POST /storage/upload`; multipart form with `file` (+ optional `path` field). Returns `{"remote_path", "size", "message"}`.
- **`download_file(request)`** — `GET /storage/download?path=...`; streams file bytes with `Content-Disposition` attachment. 404 when missing, 400 when path is a directory.
- **`list_files(request)`** — `GET /storage/list?path=...`; returns `{"files": [...], "path": "..."}` with 404/403 handling.

## Usage Examples

### 1. Write and read bytes through the default local backend

```python
from gis_mcp.store.factory import create_storage_adapter
from gis_mcp.store.config import initialize_storage, get_storage_adapter

initialize_storage()                        # default ~/.gis_mcp/data
adapter = get_storage_adapter()

adapter.ensure_dir("outputs")
stored = adapter.write_bytes("outputs/hello.txt", b"hello")
print(stored)                               # outputs/hello.txt
print(adapter.read_bytes("outputs/hello.txt"))   # b"hello"
print(adapter.describe())                   # local:/Users/.../.gis_mcp/data
```

### 2. Point storage at a custom local folder

```python
from gis_mcp.store.factory import create_storage_adapter

adapter = create_storage_adapter("/tmp/project_data")
adapter.write_bytes("a/b.txt", b"x")
assert adapter.exists("a/b.txt")
print(adapter.get_local_root())             # /tmp/project_data
```

### 3. JSON configuration for local storage

```python
import json
from gis_mcp.store.factory import create_storage_adapter

cfg = json.dumps({"provider": "local", "path": "/tmp/project_data"})
adapter = create_storage_adapter(cfg)
assert adapter.provider == "local"
```

### 4. GCS backend with a cache mirror

```python
from gis_mcp.store.factory import create_storage_adapter

adapter = create_storage_adapter({
    "provider": "gcp",
    "bucket": "my-geo-bucket",
    "prefix": "gis-data/",
    "credentials": "/path/to/service-account.json",
    "project": "my-project",
})
adapter.write_bytes("outputs/layer.tif", open("layer.tif", "rb").read())
# blob stored at gs://my-geo-bucket/gis-data/outputs/layer.tif AND mirrored locally
```

### 5. Resolve a tool-like output path

```python
from gis_mcp.store.config import initialize_storage, resolve_path

initialize_storage("/tmp/project_data")
p = resolve_path("analysis/clipped.tif", relative_to_storage=True)
print(p)                                    # /tmp/project_data/analysis/clipped.tif
p_abs = resolve_path("/data/original.tif")   # absolute paths pass through
print(p_abs)                                # /data/original.tif
```

### 6. Enumerate everything under a folder

```python
from gis_mcp.store.config import initialize_storage, get_storage_adapter

initialize_storage("/tmp/project_data")
adapter = get_storage_adapter()
for entry in adapter.list_dir("analysis"):
    print(entry.name, entry.type, entry.size, entry.modified)
```

### 7. HTTP endpoints (server mode)

```bash
GIS_MCP_TRANSPORT=http gismcp --storage-path /tmp/project_data
```

```bash
# upload
curl -F "file=@layer.tif" -F "path=inputs/layer.tif" http://localhost:8080/storage/upload
# download
curl "http://localhost:8080/storage/download?path=inputs/layer.tif" -o layer_copy.tif
# list
curl "http://localhost:8080/storage/list?path=inputs"
```

### 8. Switch provider via environment only (no code change)

```bash
export GIS_MCP_STORAGE_PROVIDER=gcp
export GIS_MCP_GCS_BUCKET=my-geo-bucket
export GIS_MCP_GCS_PREFIX=gis-data/
export GIS_MCP_GCS_CREDENTIALS=/path/to/service-account.json
gismcp
```

(Same code paths, different backend — none of `ops`, `data`, `maps`, or `saver` need to change.)

## Advanced Use Cases

### Toggling a single module's output into a nested namespace

Because `write_bytes` treats any path as root-relative and creates parents, you can namespace outputs per tool without touching storage config:

```python
adapter = get_storage_adapter()
for tool, name in [("rasterio", "raster"), ("geopandas", "vector")]:
    adapter.ensure_dir(f"{tool}")
    adapter.write_bytes(f"{tool}/{name}.ext", b"...")
```

### Local-path bridging for libraries that need real files

GIS libraries (rasterio, geopandas, fiona) cannot open `gs://` URLs. The GCS adapter's mirror guarantees every logical path also exists under `get_local_root()`:

```python
from gis_mcp.store.config import get_storage_adapter, resolve_path
adapter = get_storage_adapter()     # gcp adapter
local = adapter.get_local_root()    # ~/.gis_mcp/gcp_cache/<bucket>/
# any read_bytes/write_bytes also materializes the file at resolve_path(...) locally
```

### Custom adapter in tests

`client` injection plus a subclassing seam keeps tests hermetic:

```python
from gis_mcp.store.base import StorageAdapter
from gis_mcp.store.gcp import GCPStorageAdapter

class FakeGCS(GCPStorageAdapter):
    """In-memory GCS for tests."""
    def write_bytes(self, path, data):
        self._mem[path] = data
        return path

adapter = FakeGCS(bucket="test", client=MagicMock())
```

## Configuration

Resolution precedence (highest first), identical across `main.py` startup and direct calls:

1. Explicit `storage_config` argument (dict, JSON string, or path string).
2. `GIS_MCP_STORAGE_CONFIG` — JSON, e.g. `{"provider":"gcp","bucket":"..."}`.
3. Discrete GCP env vars: `GIS_MCP_STORAGE_PROVIDER=gcp` plus `GIS_MCP_GCS_BUCKET`, `GIS_MCP_GCS_PREFIX`, `GIS_MCP_GCS_CREDENTIALS`, `GIS_MCP_GCS_PROJECT`.
4. `GIS_MCP_STORAGE_PATH` (plain local path string).
5. `--storage-path` CLI flag (main.py default `~/.gis_mcp/data/`).

GCP credentials fall back GCS client → `GOOGLE_APPLICATION_CREDENTIALS` env → Application Default Credentials.

## Error Handling & Edge Cases

- **Missing files**: `read_bytes`, `list_dir` raise `FileNotFoundError`; the endpoints map this to HTTP 404.
- **Providers**: `create_storage_adapter` raises `ValueError` for unknown provider strings and `TypeError` for unsupported config types; GCP raises `ValueError` when `bucket` is missing and `ImportError` (with an install hint) when the SDK is absent.
- **Empty paths**: `exists("")`/`is_dir("")` refer to the storage root itself.
- **Windows path separators**: adapters normalize `\` → `/` and strip leading slashes so logical paths stay consistent across platforms.
- **GCS directories**: emulated with `delimiter="/"`; `list_dir` returns the directory placeholder plus immediate children only.
- **JSON config validation**: `parse_storage_config_arg` rejects non-object JSON.

## Related Modules

`store` is consumed by the three other packages — [`../ops/README.md`](../ops/README.md) and [`../data/README.md`](../data/README.md) resolve every output path through `resolve_path`, and [`../maps/README.md`](../maps/README.md) writes rendered files into the storage root.

## Contributing

Add a backend by subclassing `StorageAdapter`, implementing its abstract methods, and registering a branch in `create_storage_adapter`. Keep the lazy-import convention so optional SDKs stay optional. Tests in `tests/test_storage.py` cover the local backend, configuration precedence, and path resolution — run with `pytest tests/`.