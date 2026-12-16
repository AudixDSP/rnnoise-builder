# rnnoise-builder

Automated CI/CD build pipeline that compiles the [RNNoise](https://github.com/xiph/rnnoise) recurrent neural network audio noise suppression engine into a clean, standalone, zero-dependency Windows 64-bit shared library (`rnnoise.dll`), generates MSVC import libraries (`rnnoise.lib`), exports standard C headers (`rnnoise.h`), and publishes versioned release bundles.

---

## What This Builds

| Artifact | Format | Description |
|---|---|---|
| `rnnoise.dll` | Windows x64 DLL | Standalone dynamic library with compiled-in neural network model (zero external runtime dependencies) |
| `rnnoise.lib` | MSVC Import Lib | Import library for MSVC / C / C++ linkers |
| `rnnoise.h` | C Header | Official C-API function declarations and type definitions |
| `rnnoise-windows-x64.zip` | Release Bundle | Standard zip format archive with clean directory structure |
| `SHA256SUMS.txt` | Checksums | SHA-256 checksum for verifying `rnnoise-windows-x64.zip` |

---

## Release Package Layout

Each release bundle contains a clean, non-redundant hierarchy:

```
rnnoise-windows-x64/
├── lib/
│   ├── rnnoise.dll
│   └── rnnoise.lib
├── include/
│   └── rnnoise.h
└── README.md
```

---

## Core Audio Engine Features

- **Hybrid DSP & Deep Learning:**
  Combines classical digital signal processing (Bark scale filterbank, pitch analysis, spectral gains) with recurrent neural networks (GRU - Gated Recurrent Units) for superior voice clarity and noise attenuation.
- **Ultra-Low Latency:**
  Operates on 10 ms audio frames (480 samples at 48 kHz). Minimal algorithmic delay suitable for real-time communications and live streaming.
- **Integrated Voice Activity Detection (VAD):**
  Every processed frame returns a voice activity confidence score in the range `[0.0, 1.0]`.
- **Embedded Neural Network Weights:**
  Includes the official Xiph.org pretrained model directly compiled into the DLL's read-only data segment (`rnnoise_data.c`), requiring zero external model files at runtime.
- **Pure C, Zero Dependencies:**
  Written in portable ANSI C / C99, linking only against standard C runtime (`ucrt` / `msvcrt`), with no Python, PyTorch, or ONNX runtime overhead.

---

## C-API Reference (`rnnoise.h`)

### Core Types

```c
typedef struct DenoiseState DenoiseState;
typedef struct RNNModel RNNModel;
```

### Exported Functions

| Function Signature | Description |
|---|---|
| `int rnnoise_get_frame_size(void);` | Returns required frame length in samples (always `480`) |
| `int rnnoise_get_size(void);` | Returns internal `DenoiseState` memory footprint in bytes |
| `DenoiseState *rnnoise_create(RNNModel *model);` | Allocates and initializes state (`model = NULL` uses embedded weights) |
| `int rnnoise_init(DenoiseState *st, RNNModel *model);` | Initializes a pre-allocated state struct in-place |
| `void rnnoise_destroy(DenoiseState *st);` | Deallocates state and releases all internal buffers |
| `float rnnoise_process_frame(DenoiseState *st, float *out, const float *in);` | Denoises 480 samples; returns speech probability `[0.0, 1.0]` |
| `RNNModel *rnnoise_model_from_buffer(const void *ptr, int len);` | Loads custom model from memory buffer |
| `RNNModel *rnnoise_model_from_file(FILE *f);` | Loads custom model from open file stream |
| `RNNModel *rnnoise_model_from_filename(const char *filename);` | Loads custom model from filesystem path |
| `void rnnoise_model_free(RNNModel *model);` | Releases custom model allocations |

---

## Usage Example (C / C++)

```c
#include <stdio.h>
#include "rnnoise.h"

#define FRAME_SIZE 480

int main() {
    // 1. Create denoise state with embedded model weights
    DenoiseState *st = rnnoise_create(NULL);

    float in_frame[FRAME_SIZE] = {0};
    float out_frame[FRAME_SIZE] = {0};

    // 2. Process frame (input scaled to 16-bit PCM range [-32768, 32767])
    float vad_prob = rnnoise_process_frame(st, out_frame, in_frame);
    printf("Voice activity confidence: %.4f\n", vad_prob);

    // 3. Cleanup
    rnnoise_destroy(st);
    return 0;
}
```

---

## Triggering a Release

### Via GitHub Actions UI

1. Go to **Actions → Release RNNoise Bundle → Run workflow**
2. Enter a version tag (e.g. `v1.0.0`)
3. Click **Run workflow**

### Via Git Tag Push

```bash
git tag v1.0.0
git push origin v1.0.0
```

---

## Upstream & Releases

- **Releases:** [AudixDSP/rnnoise-builder Releases](https://github.com/AudixDSP/rnnoise-builder/releases)
- **Upstream Repository:** [xiph/rnnoise](https://github.com/xiph/rnnoise)
- **Author:** Jean-Marc Valin / Xiph.Org Foundation
- **Upstream License:** 3-Clause BSD License

## License

Build scripts and CI workflows in this repository are licensed under the [MIT License](./LICENSE).  
Upstream RNNoise retains its original **3-Clause BSD License**.
