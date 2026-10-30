# ADR-0007: Video policy

## Status

Proposed

## Decision

Video processing uses ffprobe/ffmpeg (invoked via argument arrays, not shell-concatenated input) with bounded frame extraction: uniform sampling plus optional scene-change sampling, max duration/frames/resolution configurable, original timestamps preserved. Sparse sampling is never represented as continuous video perception (ADR-008). ffmpeg/ffprobe are optional system dependencies; document install if used.

## Rationale

Component spec §7 (video processing) and FR-009/FR-010/FR-011 require bounded frame extraction, timestamp preservation and explicit sampling limitations. The dev machine has ffmpeg/ffprobe available, but they are optional and not required for baseline image functionality.

## Consequences

- VideoProcessor port abstracts ffprobe/ffmpeg; domain never calls ffmpeg directly.
- Max video duration (300s), max frames (48), sampling FPS (1) are configurable.
- Timeline results declare frame coverage and sampling limitations.
- Real-video tests require a local test clip; not part of the default unit suite.
