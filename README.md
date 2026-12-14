# Rebels-Ideogram46_GGUF

**Ideogram 4.6 Dev compatibility tools by Rebel AI.**

> Ideogram 4.6 now has native ComfyUI support for generation and editing. This custom node pack is no longer required for the official workflows.

## Getting started

- Update ComfyUI to a release with native Ideogram 4.6 support.
- Download [Rebel AI quantizations](https://huggingface.co/realrebelai/Ideogram-4.6-Dev_GGUFs).
- Get the matching encoder, VAE and optional Magic Prompt LoRA from the [official Ideogram ComfyUI repository](https://huggingface.co/ideogram-ai/Ideogram-4.6-dev-Comfy).
- Use the official [text-to-image workflow](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_ideogram_4_6_text_to_image.json) or [image-edit workflow](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/image_ideogram_4_6_image_edit.json).

Native safetensors use Load Diffusion Model. GGUF weights use Unet Loader (GGUF) with an Ideogram-compatible GGUF loader.

## GGUF compatibility (only if needed)

If your GGUF loader already accepts the `ideogram` architecture, skip this section.

If it reports an unexpected architecture error for Ideogram, close ComfyUI and use [Fix-Ideogram-GGUF.bat](Fix-Ideogram-GGUF.bat) on Windows, or run `python patch_ideogram_gguf.py` from this repository placed alongside your GGUF loader in custom_nodes. Restart ComfyUI afterward.

This opt-in patch adds the missing architecture identifiers to the GGUF loader, backs up its original loader.py and does not modify ComfyUI core or install dependencies. It does not guarantee inference compatibility. Restore with `python patch_ideogram_gguf.py --restore`.

## Existing custom-node workflows

The original Image Edit and Snapback nodes remain available for existing workflows. If you already use them, update with `git pull` in the installed node directory and restart ComfyUI. New users should use the official native workflows instead.

[Previous documentation and legacy setup instructions](https://github.com/RealRebelAI/Rebels-Ideogram46_GGUF/blob/main/LEGACY.md).

## Credits

Thank you to the Ideogram team for early access and technical guidance.

Independent community integration by [Rebel AI](https://github.com/RealRebelAI) · [YouTube](https://www.youtube.com/@realrebelai) · [X](https://x.com/realrebelai).

Model weights remain subject to the [original Ideogram license](https://huggingface.co/ideogram-ai/Ideogram-4.6-dev). This repository does not distribute model weights or grant additional rights.
