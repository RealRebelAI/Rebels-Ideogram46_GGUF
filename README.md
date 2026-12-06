# Rebels-Ideogram46_GGUF

**ComfyUI image-editing support for Ideogram 4.6 Dev**, by [Rebel AI](https://github.com/RealRebelAI).

This repository contains the experimental **Rebels-Ideogram46** custom-node pack. It extends ComfyUI's existing Ideogram model path to accept native Ideogram 4.6 reference-image conditioning while keeping the usual model loading, guiding, sampling and VAE nodes. It works with the user's existing ComfyUI-GGUF loader once that loader recognizes the GGUF architecture.

> **Status:** Single-reference editing has been confirmed working by the original tester. Four-image reference support is included in this revision but has **not yet been validated end to end**. This is an experimental integration, not an official Ideogram project.

## Nodes

Only two nodes are added under **Rebels / Ideogram46**:

| Node | Purpose |
| --- | --- |
| **Ideogram 4.6 Image Edit** | Accepts a CLIP object, VAE, edit instruction and 1–4 image inputs; generates reference-aware `CONDITIONING` for the normal ComfyUI sampler. |
| **Ideogram 4.6 Snapback** | Optional post-process blend that restores image regions judged unchanged relative to the first reference. Requires matching image sizes and an existing OpenCV (`cv2`) installation. |

The image-edit node has a required `image` input and optional `image_2`, `image_3` and `image_4` inputs. Each must be a single image (batch size 1). Images can have different sizes. References are encoded individually and packed into the transformer stream with separate positional offsets, with a combined maximum of **20,480 reference tokens**.

The node IDs `RebelsIdeogram46ImageEdit` and `RebelsIdeogram46Snapback` are retained across the single-reference and multi-reference releases.

## Installation

From your ComfyUI installation:

```text
ComfyUI/
└── custom_nodes/
    ├── Rebels-Ideogram46/
    │   └── __init__.py
    └── ComfyUI-GGUF/                # only required when loading GGUF weights
```

Clone this repository into the custom-nodes directory:

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/RealRebelAI/Rebels-Ideogram46_GGUF.git Rebels-Ideogram46
```

Restart ComfyUI after installing or updating the pack. No changes to ComfyUI core files or dependency installations are performed by this repository. The implementation uses runtime model-class and conditioning hooks, so a full restart is required when adding or removing it.

**Prerequisites:** A ComfyUI version with native Ideogram 4 model support, a compatible Ideogram 4.6 Dev transformer (native safetensors or GGUF), the matching **Qwen3-VL-8B** text encoder through ComfyUI's `ideogram4` CLIP type, and a compatible **Flux2/Ideogram VAE** with packed 128-channel latents. For GGUF loading, install a compatible ComfyUI-GGUF fork and make sure its image-architecture allowlist accepts the architecture recorded in your file (commonly `ideogram`).

**This repo does not contain model weights, text-encoder weights, a VAE, or the private official Ideogram 4.6 pipeline.** Access and distribution of the early-access materials are governed by their own terms.

## GGUF quick compatibility fix

If the normal **Unet Loader (GGUF)** reports `Unexpected architecture type in GGUF file: 'ideogram'`, use the included **one-click compatibility fix**. **No hand-editing of `loader.py` is required.**

1. Install this repository in `ComfyUI/custom_nodes/Rebels-Ideogram46/` alongside your existing `ComfyUI-GGUF` node.
2. **Close ComfyUI.**
3. On Windows, double-click [**Fix-Ideogram-GGUF.bat**](Fix-Ideogram-GGUF.bat). Portable ComfyUI's Python is detected automatically; normal Python is used as a fallback. Alternatively run `python patch_ideogram_gguf.py` in this node folder.
4. Restart ComfyUI and load the Ideogram GGUF with your existing GGUF loader.

The patch adds only the missing `ideogram` / `ideogram4` entries to the loader's **`IMG_ARCH_LIST`**, preserving all existing architectures. It is **idempotent** (safe to re-run), backs up the original as `loader.py.pre-ideogram.bak` and validates Python syntax before writing. If the installed loader has an unrecognized structure, the patch stops without editing it.

To undo the change, run `python patch_ideogram_gguf.py --restore` (or double-click the batch file with `--restore` from a command prompt).

> This addresses **only architecture recognition**, not missing 4.6 reference-conditioning code, GGUF kernel compatibility or other inference errors. No ComfyUI core files or Python dependencies are modified. This fix is an **explicit opt-in action**, not a silent startup patch.

## Build an image-edit workflow

Use standard ComfyUI loaders and sampling nodes. The new node is used for the **conditioning**, not as a replacement for your loader, sampler, or VAE decoder.

```text
CLIP Loader (type: ideogram4) ───────┐
VAE Loader ──────────────────────────┤
Load Image #1 ───────────────────────┤
Load Image #2 (optional) ────────────┤
Load Image #3 (optional) ────────────┤
Load Image #4 (optional) ────────────┤
                                     ▼
                       Ideogram 4.6 Image Edit
                              │ CONDITIONING
                              ▼
Model Loader ────────────► BasicGuider ───────┐
RandomNoise ──────────────────────────────────┤
EmptyFlux2LatentImage ────────────────────────┤
Ideogram 4.6 sigma scheduler ────────────────┤
                                             ▼
                                        SamplerCustom
                                             │
                                             ▼
                                       VAE Decode
                                             │
                              ┌──────────────┴──────────┐
                              ▼                         ▼
                           Save Image          Snapback (optional)
                                                       │
                                                       ▼
                                                   Save Image
```

Connect the `CONDITIONING` output of **Ideogram 4.6 Image Edit** to **BasicGuider**. Keep the output latent empty: this is the model's native text-and-reference-to-new-image path, **not** ordinary low-denoise img2img. Use **Euler** and a guidance-free setup; do not add CFG or a negative-conditioning pass.

Example instruction:

```text
Use image 1 as the person, image 2 as the outfit, and image 3 as
the environment. Change the person's outfit to match image 2
while preserving their face and pose. Use the location and lighting
from image 3. Avoid adding any text.
```

The code uses the reference inputs in the order connected and ignores absent optional inputs. For the optional Snapback node, connect the generated image and the **first** reference image; they must share identical dimensions. Leave Snapback disconnected when first validating reference-guided generation.

## Official 4.6 Turbo inference settings

| Setting | Value |
| --- | --- |
| Scheduler preset | `V4_6_TURBO_12` |
| Steps | **12** |
| Sampler | **Euler** |
| Guider | **BasicGuider** (no CFG) |
| Base `mu` at 512×512 | **1.25** |
| Logit-normal `std` | **2.25** |
| Resolution `alpha` | **0.25** |
| Recommended initial output | **1024×1024**, batch 1 |
| Text encoder | **Qwen3-VL-8B**, `ideogram4` |
| Output latent | **EmptyFlux2LatentImage**, 128 channels |
| Snapback | **Off** for first tests |

**Scheduling warning:** Ideogram 4.6's resolution-adjusted mean is `mu_effective = 1.25 + 0.25 * ln((width * height) / (512 * 512))`. For 1024×1024, `mu_effective ≈ 1.59657359`. If your scheduler already applies the resolution adjustment, enter the **base mu** instead; do not apply the adjustment twice. The older Ideogram 4.0 scheduler may use different defaults. Use an official 4.6-compatible sigma implementation.

## GGUF and quantized weights

The node pack operates on the model object produced by ComfyUI's loaders. It does **not** perform quantization and does **not** change the GGUF binary format. GGUF support additionally depends on the installed loader recognizing the file's architecture identifier. The intended formats include:

- GGUF Q-series models loaded through a compatible GGUF loader;
- native INT8 ConvRot;
- native W4A8 and W6A8 safetensors.

Only formats that you have actually tested with your ComfyUI environment should be considered validated. Importing this node does not by itself guarantee inference compatibility for every quantization.

## Technical notes and limitations

- Uses ComfyUI's native optimized Ideogram transformer implementation and patches model construction/conditioning at runtime to load the 4.6-specific `ref_latent_proj` and `reference_latent_indicator` weights.
- Assumes the VAE returns **normalized, packed** 128-channel latents in the expected native channel order. Incompatible VAEs or latent-normalization behavior can produce incorrect editing.
- Images are bicubically resized to dimensions divisible by 32 during reference encoding; the output resolution is controlled separately by the empty latent.
- Multi-reference positioning and token packing are implemented but **remain to be independently inference-tested**.
- Only one sample per reference socket is supported.
- This project deliberately avoids adding extra model-loader, CLIP-loader or sampler nodes.
- Snapback uses OpenCV if already available; it omits the original pipeline's optional shade-matching mode.
- This integration is an independent community project and is **not affiliated with or endorsed by Ideogram**.

## Acknowledgments

A huge thank-you to the **Ideogram team** for providing early access to Ideogram 4.6 Dev and the technical reference materials that made this integration possible.

Created by **Rebel AI** — [GitHub](https://github.com/RealRebelAI) · [YouTube](https://www.youtube.com/@realrebelai) · [X](https://x.com/realrebelai).

## Rights and distribution

Code in this repository is an independent experimental integration. The repository does not provide or grant rights to Ideogram model weights, proprietary pipeline code, or other early-access assets. Review the applicable license terms before distributing derived models or commercializing any workflow.
