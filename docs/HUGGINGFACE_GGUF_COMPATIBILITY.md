## GGUF Compatibility — One-Click Fix

Ideogram 4.6 GGUFs load using the standard **Unet Loader (GGUF)** from [ComfyUI-GGUF](https://github.com/city96/ComfyUI-GGUF). Older versions may display:

```text
ValueError: Unexpected architecture type in GGUF file: 'ideogram'
```

**You do not have to edit `loader.py` yourself.** Rebel AI provides an automatic compatibility patch:

**[Download Rebels-Ideogram46 (GitHub ZIP)](https://github.com/RealRebelAI/Rebels-Ideogram46_GGUF/archive/refs/heads/main.zip)**

1. Extract the downloaded repo to `ComfyUI/custom_nodes/Rebels-Ideogram46/`, next to the existing `ComfyUI-GGUF` folder.
2. Completely close ComfyUI.
3. Double-click **`Fix-Ideogram-GGUF.bat`** inside `Rebels-Ideogram46`.
4. Restart ComfyUI, and load the Ideogram GGUF using **Unet Loader (GGUF)**.

**What the patch does:** It adds the missing `ideogram` and `ideogram4` identifiers to the GGUF loader's architecture allowlist, preserving existing support. It automatically backs up the original `loader.py`, checks the update before saving, and safely detects if the fix is already installed. It does not reinstall Python packages, modify ComfyUI core, or alter model weights.

**Already have Rebels-Ideogram46 installed?** Just update the repo and run `Fix-Ideogram-GGUF.bat`. [View the patch source](https://github.com/RealRebelAI/Rebels-Ideogram46_GGUF/blob/main/patch_ideogram_gguf.py).

**Important:** This resolves the architecture-identifier error only. It does not guarantee compatibility with all other GGUF loader versions or inference configurations.
