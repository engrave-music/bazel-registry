# engrave-music/bazel-registry

Bazel Central Registry (BCR)-compatible module registry for `engrave` and `engrave-mcp`.

## Usage

Add the registry before the official BCR in `.bazelrc` so pinned modules take precedence while core Bazel modules (`rules_cc`, `platforms`, `bazel_skylib`, `apple_support`) continue to resolve from `bcr.bazel.build`:

```text
common --registry=https://raw.githubusercontent.com/engrave-music/bazel-registry/main
common --registry=https://bcr.bazel.build/
```

For local testing against a checkout:

```text
common --registry=file:///path/to/bazel-registry
common --registry=https://bcr.bazel.build/
```

## Modules

| Module | Version | Notes |
| --- | --- | --- |
| `xclang` | `23.1.6.1` | Hermetic LLVM/Clang C++23 toolchains & SDKs |
| `loia` | `0.20.0` | Zero-STL C++23 foundation library — Let's Overengineer It Again / LOIA Obviously Isn't Abseil (`engrave-music/loia`) |
| `dyn` | `0.1.1` | Lean C++23 fat-pointer trait objects (`engrave-music/dyn`) |
| `fluidsynth` | `2.3.3.engrave.2` | Minimal embedded SoundFont synth fork (`engrave-music/fluidsynth`; `NO_GLIB`, `NO_THREADS`, `EXTERN_VORBIS_SUPPORT`, runtime hooks) |
| `amc` | `2.8.1` | Header-only C++ containers/utilities |
| `asio` | `1.36.0.bcr.1` | Standalone Asio (`ASIO_STANDALONE`, `ASIO_HAS_THREADS=1` on Windows) |
| `cairo` | `1.18.6.engrave.1` | Static hermetic 2D graphics (`image`, `png`, `pdf`, `svg`, `ft`; depends on `pixman`, `freetype`, `libpng`, `zlib`) |
| `freetype` | `2.14.3` | Static hermetic font engine (`FT_CONFIG_OPTION_SYSTEM_ZLIB`, `FT_CONFIG_OPTION_USE_PNG`; depends on `libpng`, `zlib`) |
| `glaze` | `9.1.0` | Header-only JSON/binary serialization |
| `gtest` | `1.17.0` | Zero-dep single-TU GoogleTest + GoogleMock |
| `gtl` | `1.3.1` | Header-only B-tree & flat hash containers |
| `harfbuzz` | `12.3.0.engrave.1` | Trimmed OpenType + AAT text shaping (5 balanced unity TUs + `hb-ft.cc`, `loia.alloc` custom allocator, `export module harfbuzz;` RAII facade; optional `--@harfbuzz//:freetype` flag) |
| `lame` | `3.100` | MP3 encoder (`-fno-exceptions`, `x86_64`-gated `-msse2`) |
| `libflac` | `1.4.3` | FLAC codec (pure-C targets `-fno-exceptions`, `x86_64`-gated SIMD) |
| `libopus` | `1.5.2` | Opus codec (`-fno-exceptions`, `x86_64`-gated RTCD/SIMD) |
| `libopusenc` | `0.2.1` | Opus file encoder (`-fno-exceptions`, depends on `libopus`) |
| `libpng` | `1.6.59` | Static hermetic PNG codec (prebuilt `pnglibconf.h`, x86_64 SSE2 + aarch64 NEON; depends on `zlib`) |
| `pixman` | `0.46.4.engrave.1` | Static hermetic pixel manipulation (x86_64 SSE2/SSSE3) |
| `pugixml` | `1.15.bcr.1` | XML parser/DOM (exceptions enabled for unwind-safe custom writers) |
| `stb_vorbis` | `1.22` | Ogg Vorbis decoder (compiled `:stb_vorbis` and textual `:stb_vorbis_textual` / `:headers`) |
| `unordered_dense` | `5.3.3` | Header-only fast hash map/set |
| `utfcpp` | `4.1.1` | Header-only UTF-8/16/32 utilities |
| `zlib` | `1.3.2` | Static hermetic compression library (`:zlib`, alias `:z`) |

## Validation & Local Workflow

Run the schema and overlay SRI integrity check:

```bash
python scripts/validate_registry.py
```

Run the full smoke build locally (uses persistent `.smoke/` workspace, auto-discovers shared `../engrave-mcp/build/.bazel_*_cache`, and defaults to `@xclang//platforms:x86_64-w64-mingw32` on Windows to match CI):

```bash
python scripts/smoke_test.py
# Test an unreleased local checkout before tagging:
python scripts/smoke_test.py --target //:smoke_loia --override loia=../loia
```

Publish a tagged module release (downloads the archive, computes SRI hash, updates `MODULE.bazel`/`source.json`/`metadata.json`/`README.md`, validates, and runs the smoke test):

```bash
python scripts/publish_module.py loia <version> --from-checkout ../loia
```
