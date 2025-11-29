# Audite TODO List

## High Priority
- [ ] Create CLI modules:
  - [ ] `src/audite/cli/listen.py` - Basic transcription CLI
  - [ ] `src/audite/cli/realtime.py` - Real-time transcription 
  - [ ] `src/audite/cli/streaming.py` - Streaming transcription
  - [ ] Update `src/audite/cli/__init__.py` to import them
- [ ] Test CLI functionality with `uv run python -m audite.cli.listen`
- [ ] Update README.md installation instructions to use uv commands
- [ ] Update pyproject.toml scripts section to match actual CLI modules

## Medium Priority
- [ ] Add proper error handling and logging to CLI modules
- [ ] Create web interface modules (`src/audite/web/`)
- [ ] Add output formatters (`src/audite/output/`)
- [ ] Create test suite in `tests/`

## Low Priority
- [ ] Add performance monitoring and optimization
- [ ] Create documentation in `docs/`
- [ ] Add configuration validation schemas
- [ ] Implement model caching and warmup

## Notes
- Use existing core modules: `audio_processor`, `whisperx_transcriber`, `live_transcription`
- Follow patterns in AGENTS.md for code style
- Use argparse for CLI interfaces
- Integrate with config system for parameters