# VLM Validation Report (Phase 15.1)

## Model
- Provider: Ollama
- Model: qwen2.5vl:3b (Qwen2.5-VL 3B, Q4_K_M)
- Capabilities: completion, vision
- Context length: 128000

## Test
- Input: `C:\UVIE\workspace\phase15.1\page1_small.png` (382×630, 0.25× of page 1)
- Prompt: "Describe the header and layout of this page."
- Timeout configured: 180s

## Result
- Status: **success**
- Duration: 102,668 ms (~102.7 s)
- RSS before: 57.33 MB, after: 40.86 MB
- Response: coherent description of header ("CHENNAI SAHODAYA SCHOOLS COMPLEX"), logo, and content sections.

## Observations
- Model works on this workstation (CPU inference, ~102s for 0.25× page).
- Full-resolution (1530×2520) would time out at 180s; adaptive tiling/resolution is required.
- Response is semantic prose, not deterministic geometry (as designed).

## Verdict
VLM: **VERIFIED** (small image, controlled test). Full-resolution and batch VLM testing not performed (resource constraints).